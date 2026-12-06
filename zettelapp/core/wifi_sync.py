"""Syncing a vault across devices over the local network (Wi-Fi).

The synced folder moves the same append-only logs (``core.sync``) through a folder
the user keeps synchronised; here the devices move them themselves. An open vault
announces a sync service on the local network over mDNS/DNS-SD, under a hash of
its vault id (the network learns no names), and finds the devices announcing the
same hash. Devices pair once: a short code shown on one and typed on the other
stretches (PBKDF2) into the key both keep, and the connection is TLS with that
key as its pre-shared secret — so only paired devices are answered, and what
travels is encrypted. Keys outlive the round; the pairing code is never sent.

One round exchanges log entries and merges through the folder sync's own merge
(``sync_folder`` pointed at the device's log folder), so both ways can be used
together, even for the same vault. Each side says how far it has read every
device's log (a version vector of byte offsets) and receives only the entries it
lacks; what arrives is appended to the device's own copy of the peer's log, so it
can serve that log on to the next device. The folder-sync rules hold unchanged:
a round exports what changed here before it weighs what came in, entries are
append-only, and a last line still being written is left for the next round.

The module never touches the vault's database: workers exchange and mirror logs
in a thread, and the vault import runs afterwards on the caller's thread, the
same way the synced folder's dialog does.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import secrets
import socket
import ssl
import threading
from pathlib import Path

from zettelapp.core.sync import LOG_SUFFIX, SYNC_DIR, _log_name

SERVICE_TYPE = "_zettelapp-sync._tcp.local."
PROTOCOL = 1  # the wire protocol's version; a peer speaking another is refused
PAIRING_IDENTITY = "pairing"  # the TLS identity used while pairing, before a key exists
LINE_CAP = 16_000_000  # a message line bigger than this is a broken peer
BATCH_BYTES = 1_000_000  # entries travel in batches up to this size
PSK_AVAILABLE = hasattr(ssl.SSLContext, "set_psk_client_callback")  # Python 3.13+


class WifiSyncError(Exception):
    """A round or a pairing that could not finish (the reason is the message)."""


# --- naming and pairing -------------------------------------------------------------


def vault_ref(vault_id: str) -> str:
    """The vault's public name on the network: a hash of its id, so the network
    learns no names. Service instances are ``<ref>-<device[:8]>.<SERVICE_TYPE>``."""
    return hashlib.sha256(vault_id.encode("utf-8")).hexdigest()[:16]


def new_pairing_code() -> str:
    """A nine-digit code, shown on one device and typed on the other."""
    return f"{secrets.randbelow(10**9):09d}"


def pairing_key(code: str) -> bytes:
    """The temporary key of a pairing connection, stretched from the code."""
    return hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), b"zettelapp-pairing-v1", 100_000)


def peer_key(code: str, device_a: str, device_b: str) -> bytes:
    """The lasting key of a paired pair, stretched from the code and both device
    ids — the same on both sides, and useless to a device that only heard the
    code but cannot take part in the pair."""
    salt = hashlib.sha256("|".join(sorted((device_a, device_b))).encode("utf-8")).digest()
    return hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), salt, 100_000)


def _client_context(identity: str, key: bytes) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False  # a LAN peer holds no certificate: the PSK is the trust
    ctx.verify_mode = ssl.CERT_NONE
    ctx.set_ciphers("PSK")
    ctx.set_psk_client_callback(lambda _hint: (identity.encode("utf-8"), key))
    return ctx


def _server_context(key_for) -> ssl.SSLContext:
    """A server that answers only identities *key_for* has a key for."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.set_ciphers("PSK")
    ctx.set_psk_server_callback(
        lambda identity: key_for(
            identity.decode("utf-8", "replace") if isinstance(identity, bytes) else str(identity)
        )
    )
    return ctx


# --- the wire -----------------------------------------------------------------------


def _json_line(wf, message: dict) -> None:
    wf.write((json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8"))
    wf.flush()


def _read_line(rf) -> dict:
    line = rf.readline(LINE_CAP)
    if not line:
        raise WifiSyncError("the peer closed the connection")
    if not line.endswith(b"\n"):
        raise WifiSyncError("the peer sent an oversized message")
    try:
        message = json.loads(line.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as error:
        raise WifiSyncError(f"the peer sent something that is not a message: {error}") from error
    if not isinstance(message, dict):
        raise WifiSyncError("the peer sent a message that is not an object")
    return message


def _log_sizes(mirror: Path) -> dict[str, int]:
    """Every log in the device's sync folder, by name, with its size in bytes."""
    return {p.name: p.stat().st_size for p in sorted((mirror / SYNC_DIR).glob(f"*{LOG_SUFFIX}"))}


def _valid_log_name(name: str) -> bool:
    """A log file name a peer may ask for: never a path, never outside the logs folder."""
    if not name.endswith(LOG_SUFFIX) or len(name) > 200:
        return False
    stem = name[: -len(LOG_SUFFIX)]
    return bool(stem) and not any(bad in stem for bad in ("/", "\\", ".."))


def _offsets_path(mirror: Path) -> Path:
    return mirror / SYNC_DIR / "wifi-offsets.json"


def load_offsets(mirror: Path) -> dict[str, int]:
    """How far this device has read every peer log over the wire. Kept beside the
    logs (not in the vault) so workers touch no database."""
    try:
        raw = json.loads(_offsets_path(mirror).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(k): int(v) for k, v in raw.items() if isinstance(v, int) and v >= 0}


def store_offsets(mirror: Path, offsets: dict[str, int]) -> None:
    folder = _offsets_path(mirror).parent
    folder.mkdir(parents=True, exist_ok=True)
    _offsets_path(mirror).write_text(
        json.dumps(offsets, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def _batches(path: Path, start: int):
    """Raw complete log lines after *start* bytes, in batches of (offset, lines).
    A last line without its newline is still being written: left for the next round."""
    batch: list[str] = []
    batch_bytes = 0
    offset = start
    with open(path, "rb") as fh:
        fh.seek(start)
        for raw in fh:
            if not raw.endswith(b"\n"):
                break  # the writer has not finished this line yet
            batch.append(raw[:-1].decode("utf-8"))  # the newline is re-added on write
            batch_bytes += len(raw)
            offset += len(raw)
            if batch_bytes >= BATCH_BYTES:
                yield offset, batch
                batch, batch_bytes = [], 0
    if batch:
        yield offset, batch


def _run_exchange(
    rf,
    wf,
    mirror: Path,
    ref: str,
    device: str,
    first: bool,
    files_lock: threading.Lock | None = None,
    theirs: dict | None = None,
    own_log: str | None = None,
) -> dict:
    """One exchange on an open TLS socket: both sides say how far they have read
    every log, then, taking turns, each receives only what it lacks. Returns the
    round's counts. The caller owns *rf*/*wf* and the handshake; the side that
    moves second has its hello read for it (*theirs*, the dispatch line). A
    device has read its own log by writing it (*own_log*), so it is never served
    it and never accepts it back."""
    held = load_offsets(mirror)
    if own_log is not None:
        path = mirror / SYNC_DIR / own_log
        held[own_log] = path.stat().st_size if path.exists() else 0
    hello = {"device": device, "vault": ref, "protocol": PROTOCOL, "logs": held}
    if first:
        _json_line(wf, hello)
        theirs = _read_line(rf)
    else:
        if theirs is None:
            theirs = _read_line(rf)
        _json_line(wf, hello)
    _check_hello(theirs, ref, device)
    peer = str(theirs.get("device", ""))[:128]
    wanted = {
        name: int(off)
        for name, off in theirs.get("logs", {}).items()
        if isinstance(off, int) and off >= 0
    }
    offsets = dict(held)
    batches: list[tuple[str, int, list[str]]] = []
    for name, size in _log_sizes(mirror).items():
        start = wanted.get(name, 0)
        if start >= size:
            continue
        for end, lines in _batches(mirror / SYNC_DIR / name, start):
            batches.append((name, end, lines))
    # Both directions run side by side: each side streams what the peer lacks and
    # says done, then reads the peer's batches until the peer says done.
    sent = _send_batches(wf, batches)
    _json_line(wf, {"done": True})
    received = _receive_batches(rf, mirror, offsets, files_lock)
    store_offsets(mirror, offsets)
    return {"peer": peer, "sent": sent, "received": received}


def _check_hello(theirs: dict, ref: str, device: str) -> str:
    """Validate a peer's hello; return the peer's device id."""
    if theirs.get("protocol") != PROTOCOL:
        raise WifiSyncError("the peer speaks another protocol version")
    if theirs.get("vault") != ref:
        raise WifiSyncError("the peer announces another vault")
    peer = str(theirs.get("device", ""))[:128]
    if not peer or peer == device:
        raise WifiSyncError("the peer gave no device id")
    return peer


def _send_batches(wf, batches) -> int:
    count = 0
    for name, end, lines in batches:
        _json_line(wf, {"log": name, "to": end, "lines": lines})
        count += len(lines)
    return count


def _receive_batches(
    rf, mirror: Path, offsets: dict[str, int], files_lock=None, own_log=None
) -> int:
    """Read log batches until the peer says done, appending them to this device's
    copy of each peer log. *files_lock* guards the mirror appends when several
    connections write at once; a batch for this device's own log is refused —
    the device wrote it, and a copy of it back would only duplicate it."""
    count = 0
    while True:
        message = _read_line(rf)
        if message.get("done"):
            return count
        name = str(message.get("log", ""))
        lines = message.get("lines")
        end = message.get("to")
        if not _valid_log_name(name) or end is None or not isinstance(lines, list):
            raise WifiSyncError("the peer sent a malformed log batch")
        if name == own_log or end <= offsets.get(name, 0):
            continue  # our own log, or one we have already read to this offset
        for line in lines:
            if not isinstance(line, str) or "\n" in line:
                raise WifiSyncError("the peer sent a malformed log line")
            try:
                parsed = json.loads(line)
            except ValueError as error:
                raise WifiSyncError(
                    f"the peer sent a line that is not an entry: {error}"
                ) from error
            if not isinstance(parsed, dict):
                raise WifiSyncError("the peer sent a line that is not an entry")
        target = mirror / SYNC_DIR / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with contextlib.ExitStack() as stack:
            if files_lock is not None:
                stack.enter_context(files_lock)
            with open(target, "a", encoding="utf-8", newline="\n") as fh:
                fh.write("".join(line + "\n" for line in lines))
        offsets[name] = int(end)
        count += len(lines)


# --- the server ---------------------------------------------------------------------


class SyncServer:
    """Serves this device's sync logs to paired devices on the local network.

    *key_for* turns a TLS identity into that peer's key (or None, which refuses
    the handshake); the UI keeps the peers and the active pairing code and hands
    this class a snapshot, so no settings store is read from the server thread.
    """

    def __init__(self, mirror: Path, vault_id: str, device: str, key_for, on_pair=None):
        self.mirror = mirror
        self.ref = vault_ref(vault_id)
        self.device = device
        self.own_log = _log_name(vault_id, device)
        self._key_for = key_for
        self._on_pair = on_pair  # a pairing handshake finished: the UI records the peer
        self._stop = threading.Event()
        self._socket: socket.socket | None = None
        self.port = 0
        self._threads: list[threading.Thread] = []
        self._files_lock = threading.Lock()  # mirror writes from several connections

    def start(self) -> int:
        if not PSK_AVAILABLE:
            raise WifiSyncError("this Python has no TLS-PSK support (needs 3.13+)")
        server = socket.socket()
        server.bind(("", 0))
        self.port = server.getsockname()[1]
        server.listen(4)
        server.settimeout(0.5)
        self._socket = server
        threading.Thread(target=self._accept_loop, name="zettelapp-wifi-sync", daemon=True).start()
        return self.port

    def stop(self) -> None:
        self._stop.set()
        if self._socket is not None:
            self._socket.close()

    def _accept_loop(self) -> None:
        while not self._stop.is_set():
            try:
                conn, addr = self._socket.accept()
            except TimeoutError:
                continue
            except OSError:
                break  # the listening socket was closed
            thread = threading.Thread(
                target=self._serve, args=(conn, addr), name="zettelapp-wifi-peer", daemon=True
            )
            self._threads.append(thread)
            thread.start()

    def _key_for(self, identity: str) -> bytes | None:
        try:
            key = self._key_for(identity)
        except Exception:  # a broken lookup must not kill the handshake thread
            return None
        return key if isinstance(key, bytes) and len(key) >= 16 else None

    def _serve(self, conn, addr) -> None:
        try:
            tls = _server_context(self._key_for).wrap_socket(conn, server_side=True)
        except (OSError, ssl.SSLError):
            conn.close()
            return
        tls.settimeout(30)
        try:
            with tls, tls.makefile("rb") as rf, tls.makefile("wb") as wf:
                first = _read_line(rf)  # the handshake already named the peer's identity
                if first.get("pair") == "hello":  # a pairing attempt through the shown code
                    if first.get("protocol") != PROTOCOL:
                        raise WifiSyncError("the peer speaks another protocol version")
                    peer = str(first.get("device", ""))[:128]
                    if not peer or peer == self.device:
                        raise WifiSyncError("the pairing device gave no device id")
                    _json_line(wf, {"pair": "ok", "device": self.device})
                    if self._on_pair is not None:
                        try:
                            self._on_pair(peer)
                        except Exception:  # noqa: BLE001 - the UI records it; never crash here
                            pass
                    return
                _run_exchange(
                    rf,
                    wf,
                    self.mirror,
                    self.ref,
                    self.device,
                    first=False,
                    files_lock=self._files_lock,
                    theirs=first,
                    own_log=self.own_log,
                )
        except (OSError, WifiSyncError, ValueError):
            pass  # a failed round never takes the server down


# --- the client ---------------------------------------------------------------------


def _connect(host: str, port: int, identity: str, key: bytes, timeout: float = 10.0):
    raw = socket.create_connection((host, port), timeout=timeout)
    tls = _client_context(identity, key).wrap_socket(raw, server_hostname="zettelapp-sync.local")
    tls.settimeout(timeout)
    return tls


def pair_with(host: str, port: int, code: str, device: str) -> tuple[str, str]:
    """Pair with the device at *host*:*port* through its code. Returns the peer's
    device id and the pair's lasting key (hex) for both sides to keep."""
    if not PSK_AVAILABLE:
        raise WifiSyncError("this Python has no TLS-PSK support (needs 3.13+)")
    try:
        tls = _connect(host, port, PAIRING_IDENTITY, pairing_key(code))
    except (OSError, ssl.SSLError) as error:
        raise WifiSyncError(f"could not reach the device: {error}") from error
    try:
        with tls, tls.makefile("rb") as rf, tls.makefile("wb") as wf:
            _json_line(wf, {"pair": "hello", "device": device, "protocol": PROTOCOL})
            reply = _read_line(rf)
            if reply.get("pair") != "ok":
                raise WifiSyncError("the device refused the code")
            peer = str(reply.get("device", ""))[:128]
            if not peer or peer == device:
                raise WifiSyncError("the device gave no device id")
    except WifiSyncError:
        raise
    except (OSError, ValueError) as error:
        raise WifiSyncError(f"the pairing broke off: {error}") from error
    return peer, peer_key(code, device, peer).hex()


def round_with(
    host: str, port: int, mirror: Path, vault_id: str, device: str, peer: str, key: bytes
) -> dict:
    """One exchange with a paired device: entries each side lacks travel, the
    peer's log copies here, and the merge runs afterwards through sync_folder."""
    if not PSK_AVAILABLE:
        raise WifiSyncError("this Python has no TLS-PSK support (needs 3.13+)")
    try:
        tls = _connect(host, port, device, key)
    except (OSError, ssl.SSLError) as error:
        raise WifiSyncError(f"could not reach {peer}: {error}") from error
    try:
        with tls, tls.makefile("rb") as rf, tls.makefile("wb") as wf:
            return _run_exchange(
                rf,
                wf,
                mirror,
                vault_ref(vault_id),
                device,
                first=True,
                own_log=_log_name(vault_id, device),
            )
    except WifiSyncError:
        raise
    except (OSError, ValueError) as error:
        raise WifiSyncError(f"the exchange broke off: {error}") from error


# --- discovery ----------------------------------------------------------------------


class Announcer:
    """Announces the vault's sync service on the local network (mDNS/DNS-SD) and
    finds the devices announcing the same vault. The service name carries only a
    hash of the vault id; the TXT record carries this device's id. *on_reach*
    fires from the resolver's thread whenever the set of devices in reach
    changes: ``{device_id: (address, port)}``.

    zeroconf is imported here, not at the top, so importing the core never
    requires it (the Android core runs without this module's dependencies)."""

    def __init__(self, vault_id: str, device: str, on_reach):
        if not PSK_AVAILABLE:
            raise WifiSyncError("this Python has no TLS-PSK support (needs 3.13+)")
        self.ref = vault_ref(vault_id)
        self.device = device
        self.on_reach = on_reach
        self._zeroconf = None
        self._info = None
        self._browser = None
        self._lock = threading.Lock()
        self._reach: dict[str, tuple[str, int]] = {}
        self._names: dict[str, str] = {}  # service instance name -> device id

    def register(self, port: int) -> None:
        from zeroconf import ServiceInfo, Zeroconf

        self._zeroconf = Zeroconf()
        self._info = ServiceInfo(
            SERVICE_TYPE,
            f"{self.ref}-{self.device[:8]}.{SERVICE_TYPE}",
            port=port,
            properties={"device": self.device, "v": str(PROTOCOL)},
        )
        self._zeroconf.register_service(self._info)

    def browse(self) -> None:
        from zeroconf import ServiceBrowser

        self._browser = ServiceBrowser(self._zeroconf, SERVICE_TYPE, _Listener(self))

    def close(self) -> None:
        if self._zeroconf is not None:
            if self._info is not None:
                self._zeroconf.unregister_service(self._info)
            self._zeroconf.close()
        self._zeroconf = self._info = self._browser = None
        with self._lock:
            self._reach = {}
            self._names = {}
        self.on_reach(dict(self._reach))

    def in_reach(self) -> dict[str, tuple[str, int]]:
        with self._lock:
            return dict(self._reach)

    def _set(self, name: str, device: str, address: str, port: int) -> None:
        with self._lock:
            self._names[name] = device
            self._reach[device] = (address, port)
        self.on_reach(self.in_reach())

    def _drop(self, name: str) -> None:
        with self._lock:
            device = self._names.pop(name, None)
            if device is not None:
                self._reach.pop(device, None)
        self.on_reach(self.in_reach())


class _Listener:
    """Zeroconf's callbacks: keep the same vault's devices, drop the gone ones."""

    def __init__(self, announcer: Announcer):
        self.announcer = announcer

    def _device_of(self, info) -> str | None:
        props = info.properties or {}
        device = props.get(b"device") or props.get("device")
        if isinstance(device, bytes):
            device = device.decode("utf-8", "replace")
        if not device or device == self.announcer.device:
            return None
        if not info.name.split(".", 1)[0].startswith(f"{self.announcer.ref}-"):
            return None  # another vault announces itself; the network saw no names
        return str(device)

    def add_service(self, zeroconf, type_, name) -> None:
        info = zeroconf.get_service_info(type_, name)
        if info is None:
            return
        device = self._device_of(info)
        addresses = info.parsed_addresses()
        if device and addresses:
            self.announcer._set(name, device, addresses[0], info.port)

    def update_service(self, zeroconf, type_, name) -> None:
        self.add_service(zeroconf, type_, name)

    def remove_service(self, zeroconf, type_, name) -> None:
        self.announcer._drop(name)
