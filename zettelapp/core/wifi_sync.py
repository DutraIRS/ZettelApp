"""Syncing a vault across devices over the local network (Wi-Fi).

The synced folder moves the same append-only logs (``core.sync``) through a folder
the user keeps synchronised; here the devices move them themselves. An open vault
announces a sync service on the local network over mDNS/DNS-SD, under a hash of
its vault id (the network learns no names), and finds the devices announcing the
same hash. Devices pair once: with a short code shown on one and typed on the
other they agree on the key both keep (core.pairing), and every connection is TLS
with that key as its pre-shared secret — so only paired devices are answered, and
what travels is encrypted. The pairing code is never sent.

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
import os
import re
import socket
import ssl
import threading
from pathlib import Path
from typing import NamedTuple

from zettelapp import settings
from zettelapp.core.pairing import KeyAgreement, PairingCode, PairKeys
from zettelapp.core.security import is_valid_device_id
from zettelapp.core.sync import LOG_SUFFIX, SYNC_DIR, _log_name
from zettelapp.i18n import _

SERVICE_TYPE = "_zettelapp-sync._tcp.local."
PROTOCOL = 1  # the wire protocol's version; a peer speaking another is refused
PAIRING_PROTOCOL = 2  # the pairing's own version; 1 drew the keys from the code alone
PAIRING_IDENTITY = "pairing"  # the TLS identity used while pairing, before a key is kept
LINE_CAP = 16_000_000  # a message line bigger than this is a broken peer
BATCH_BYTES = 1_000_000  # entries travel in batches up to this size
PSK_AVAILABLE = hasattr(ssl.SSLContext, "set_psk_client_callback")  # Python 3.13+
DEFAULT_PORT = 48713  # tried first, so a known device's address stays right between runs
NAME_CAP = 60  # a device name longer than this is cut
KINDS = ("computer", "phone")  # what a pairing says each device is
MAX_CONNECTIONS = 8  # answered at once; more wait their turn outside
STRANGER_SECONDS = 15  # how long a connection may take to show it comes from a paired device
MAX_REACH = 100  # devices listed at once: a network can announce any number
_LOG_NAME_RE = re.compile(rf"[0-9A-Za-z]{{1,64}}-[\w-]{{1,8}}{re.escape(LOG_SUFFIX)}", re.ASCII)


class Reach(NamedTuple):
    """A device announcing itself on the network: where to reach it, its name, and
    whether it keeps this vault (*joined*) or only has its pairing dialog open."""

    address: str
    port: int
    name: str = ""
    joined: bool = True


class Peer(NamedTuple):
    """A paired device: the pair's key, and what this device last knew of it. *guessable*: a
    version up to 1.7.0 paired them, with a key drawn from the code (see core.pairing)."""

    key: bytes
    name: str = ""
    address: str = ""
    port: int = 0
    guessable: bool = False


class PairResult(NamedTuple):
    """What a pairing tells a device: the other one, the key the pair keeps, the other's
    name, the vault it keeps, and its kind ("" from a version that does not say)."""

    peer: str
    key: bytes
    name: str
    vault_id: str
    kind: str = ""


def asks_to_join(mine: str, theirs: str, typed: bool) -> bool:
    """Of two paired devices that keep different vaults, only one is asked to join the
    other's: the phone of a phone and a computer, else the one that typed the code (*typed*
    says whether this one did). With a device that says no kind, a phone asks either way."""
    return typed if mine == theirs else mine == "phone"


def _clean_kind(value) -> str:
    return value if value in KINDS else ""


class WifiSyncError(Exception):
    """A round or a pairing that could not finish (the reason is the message)."""


# --- the paired devices, in this machine's settings ---------------------------------


def paired_peers() -> dict[str, Peer]:
    """The devices this machine has paired with, by device id."""
    raw = settings.get(settings.WIFI_PEERS, "")
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    peers = {}
    for device, entry in data.items():
        fields = entry if isinstance(entry, dict) else {"key": entry}  # once the key alone
        try:
            key = bytes.fromhex(str(fields.get("key", "")))
        except ValueError:
            continue
        port = fields.get("port", 0)
        peers[str(device)] = Peer(
            key,
            str(fields.get("name", ""))[:NAME_CAP],
            str(fields.get("address", ""))[:64],
            port if isinstance(port, int) and 0 < port < 65536 else 0,
            fields.get("guessable", True) is not False,  # older versions didn't say
        )
    return peers


def _store_peers(peers: dict[str, Peer]) -> None:
    data = {device: {**peer._asdict(), "key": peer.key.hex()} for device, peer in peers.items()}
    settings.put(settings.WIFI_PEERS, json.dumps(data))


def remember_peer(
    device: str, key: bytes | None = None, *, name: str = "", address: str = "", port: int = 0
) -> None:
    """Keep a paired device (*key* given) or update what is known of one: its name and
    the address it was last reached at. A device never paired is not remembered."""
    peers = paired_peers()
    old = peers.get(device)
    if old is None and key is None:
        return
    old = old or Peer(key)
    peers[device] = Peer(
        key if key is not None else old.key,
        (name or old.name)[:NAME_CAP],
        address or old.address,
        port or old.port,
        old.guessable if key is None else False,
    )
    _store_peers(peers)


def forget_peer(device: str) -> None:
    peers = paired_peers()
    if peers.pop(device, None) is not None:
        _store_peers(peers)


def device_name() -> str:
    """This computer's name, as other devices list it."""
    return (socket.gethostname() or "ZettelApp")[:NAME_CAP]


def local_address() -> str:
    """This machine's address on the local network, to type on a device that cannot
    discover it. A UDP socket "connected" to a private address picks the route; no
    packet is sent."""
    with contextlib.suppress(OSError), socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.connect(("10.254.254.254", 1))
        return probe.getsockname()[0]
    return ""


def _clean_vault_id(value) -> str:
    """A vault id a peer sent: hex-like and short, or nothing."""
    text = str(value or "")
    return text if text.isalnum() and len(text) <= 64 else ""


# --- naming and connecting ----------------------------------------------------------


def vault_ref(vault_id: str) -> str:
    """The vault's public name on the network: a hash of its id, so the network
    learns no names. Service instances are ``<ref>-<device[:8]>.<SERVICE_TYPE>``."""
    return hashlib.sha256(vault_id.encode("utf-8")).hexdigest()[:16]


def _client_context(identity: str, key: bytes) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False  # a LAN peer holds no certificate: the PSK is the trust
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3  # each connection gets keys of its own
    ctx.set_ciphers("PSK")
    ctx.set_psk_client_callback(lambda _hint: (identity.encode("utf-8"), key))
    return ctx


def _server_context(key_for) -> ssl.SSLContext:
    """A server that answers only identities *key_for* has a key for."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.set_ciphers("PSK")
    # An empty key refuses the handshake; None would raise inside OpenSSL's callback.
    ctx.set_psk_server_callback(
        lambda identity: (
            key_for(
                identity.decode("utf-8", "replace")
                if isinstance(identity, bytes)
                else str(identity)
            )
            or b""
        )
    )
    return ctx


# --- the wire -----------------------------------------------------------------------


def _json_line(wf, message: dict) -> None:
    wf.write((json.dumps(message, ensure_ascii=False) + "\n").encode("utf-8"))
    wf.flush()


def _message(line: bytes) -> dict:
    """The message *line* holds; WifiSyncError when it isn't one."""
    if not line:
        raise WifiSyncError("the peer closed the connection")
    if not line.endswith(b"\n"):
        raise WifiSyncError("the peer sent an oversized message")
    try:
        message = json.loads(line.decode("utf-8"))
    except (ValueError, RecursionError) as error:
        raise WifiSyncError(f"the peer sent something that is not a message: {error}") from error
    if not isinstance(message, dict):
        raise WifiSyncError("the peer sent a message that is not an object")
    return message


def _read_line(rf) -> dict:
    return _message(rf.readline(LINE_CAP))


def _send_plain(sock: socket.socket, message: dict) -> None:
    sock.sendall((json.dumps(message) + "\n").encode("utf-8"))


def _read_plain(sock: socket.socket) -> dict:
    """A message sent before TLS starts on *sock*, and not a byte beyond it."""
    line = bytearray()
    while not line.endswith(b"\n") and len(line) < 4096 and (byte := sock.recv(1)):
        line += byte
    return _message(bytes(line))


@contextlib.contextmanager
def _deadline(sock: socket.socket, seconds: float):
    """Hang up on *sock* when what is inside takes longer: its own timeout starts again with
    every byte, so a peer sending one now and then would keep its place for good."""

    def hang_up() -> None:
        with contextlib.suppress(OSError):
            socket.socket.shutdown(sock, socket.SHUT_RDWR)  # as is, without TLS's goodbye

    timer = threading.Timer(seconds, hang_up)
    timer.daemon = True
    timer.start()
    try:
        yield
    finally:
        timer.cancel()


def _log_sizes(mirror: Path) -> dict[str, int]:
    """Every log in the device's sync folder, by name, with its size in bytes."""
    return {p.name: p.stat().st_size for p in sorted((mirror / SYNC_DIR).glob(f"*{LOG_SUFFIX}"))}


def _valid_log_name(name: str) -> bool:
    """A log file name a peer may write to: ``<vault>-<device>.zsync`` and nothing else."""
    return bool(_LOG_NAME_RE.fullmatch(name))


# Every append to a log copy, from the server's connections and this device's own rounds.
_FILES_LOCK = threading.Lock()


def _complete_size(path: Path) -> int:
    """How many bytes of *path* end in a whole line: a copy cut short mid-line (the app
    stopped while writing it) counts up to its last newline."""
    try:
        size = path.stat().st_size
    except OSError:
        return 0
    with open(path, "rb") as fh:
        end = size
        while end > 0:
            start = max(0, end - 65536)
            fh.seek(start)
            cut = fh.read(end - start).rfind(b"\n")
            if cut >= 0:
                return start + cut + 1
            end = start
    return 0


def held_offsets(mirror: Path) -> dict[str, int]:
    """How far this device holds every log: the size of its copy, in whole lines. A copy
    is byte for byte the start of the log it copies, so its size is an offset into it;
    nothing else is kept that two rounds at once could leave out of step."""
    return {name: _complete_size(mirror / SYNC_DIR / name) for name in _log_sizes(mirror)}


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


def _of_vault(name: str, ref: str) -> bool:
    """Whether the log *name* (``<vault id>-<device>``) is of the vault named *ref*."""
    return vault_ref(name.partition("-")[0]) == ref


def _lacking(mirror: Path, wanted: dict[str, int], ref: str):
    """What the peer lacks of the round's vault: (log, offset it reaches, lines). Logs of
    other vaults stay here: a device asking to join one has not handed over its own yet."""
    for name, size in _log_sizes(mirror).items():
        start = wanted.get(name, 0)
        if start < size and _of_vault(name, ref):
            for end, lines in _batches(mirror / SYNC_DIR / name, start):
                yield name, end, lines


def _run_exchange(
    rf,
    wf,
    mirror: Path,
    ref: str,
    device: str,
    peer: str,
    theirs: dict | None = None,
    own_log: str | None = None,
    name: str = "",
) -> dict:
    """One exchange on an open TLS socket: both sides say how far they have read
    every log of the vault, then, taking turns, each receives only what it lacks. Returns the
    round's counts. The caller owns *rf*/*wf* and the handshake, which proved the other
    side to be *peer*; the side that moves second has the other's hello read for it
    (*theirs*). A device has read its own log by writing it (*own_log*), so it is never
    served it and never accepts it back."""
    held = held_offsets(mirror)
    hello = {"device": device, "vault": ref, "protocol": PROTOCOL, "name": name, "turns": True}
    hello["logs"] = {log: end for log, end in held.items() if _of_vault(log, ref)}
    answering = theirs is not None
    if answering:  # nothing is said to a peer that is refused
        logs = _check_hello(theirs, ref, peer)
        _json_line(wf, hello)
    else:
        _json_line(wf, hello)
        theirs = _read_line(rf)
        logs = _check_hello(theirs, ref, peer)
    wanted = {log: off for log, off in logs.items() if isinstance(off, int) and off >= 0}
    # Each side sends what the other lacks and says done. The one that answers reads first:
    # when both send first (as versions up to 1.7.0 do, which say no "turns"), each waits for
    # the other to read as soon as more is on its way than the network holds.
    if answering or not theirs.get("turns"):
        received = _receive_batches(rf, mirror, own_log=own_log, ref=ref)
        sent = _send_batches(wf, _lacking(mirror, wanted, ref))
    else:
        sent = _send_batches(wf, _lacking(mirror, wanted, ref))
        received = _receive_batches(rf, mirror, own_log=own_log, ref=ref)
    # Each side says it has stored what it received, and waits to hear the same: a
    # round is over when both mirrors hold it, so a merge right after never misses it.
    _json_line(wf, {"stored": True})
    if not _read_line(rf).get("stored"):
        raise WifiSyncError("the peer broke off before storing the round")
    peer_name = str(theirs.get("name", ""))[:NAME_CAP]
    return {"peer": peer, "name": peer_name, "sent": sent, "received": received}


def _check_hello(theirs: dict, ref: str, peer: str) -> dict:
    """Validate the hello of *peer*; return how far it has read each log."""
    if theirs.get("protocol") != PROTOCOL:
        raise WifiSyncError("the peer speaks another protocol version")
    if theirs.get("vault") != ref:
        raise WifiSyncError("the peer announces another vault")
    if theirs.get("device") != peer:
        raise WifiSyncError("the peer says it is another device")
    logs = theirs.get("logs")
    if not isinstance(logs, dict):
        raise WifiSyncError("the peer did not say what it holds")
    return logs


def _peer_id(message: dict, own: str) -> str:
    """The device id a pairing message gives, which is not this device's."""
    device = message.get("device")
    if not is_valid_device_id(device) or device == own:
        raise WifiSyncError("the peer gave no device id")
    return device


def _send_batches(wf, batches) -> int:
    count = 0
    for name, end, lines in batches:
        _json_line(wf, {"log": name, "to": end, "lines": lines})
        count += len(lines)
    _json_line(wf, {"done": True})
    return count


def _tail_from(lines: list[str], start: int, size: int) -> list[str] | None:
    """The *lines* (written from byte *start* of their log) that a copy *size* bytes long
    lacks, or None when they do not line up with it: they start past its end, or its end
    cuts one of them."""
    pos, i = start, 0
    while pos < size and i < len(lines):
        pos += len(lines[i].encode("utf-8")) + 1
        i += 1
    return lines[i:] if pos == size else None


def _append_batch(target: Path, lines: list[str], end: int) -> int:
    """Append to the copy *target* what it lacks of *lines*, which reach byte *end* of
    their log; return how many lines it took. Another round may have appended some of them
    meanwhile, so the copy's size decides, under the lock every append takes."""
    start = end - sum(len(line.encode("utf-8")) + 1 for line in lines)
    if start < 0:
        raise WifiSyncError("the peer sent a log batch that does not add up")
    with _FILES_LOCK:
        size = _complete_size(target)
        new = _tail_from(lines, start, size)
        if not new:
            return 0
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "ab") as fh:
            if fh.tell() != size:
                fh.truncate(size)  # a line cut short when the app last stopped mid-write
            fh.write("".join(line + "\n" for line in new).encode("utf-8"))
    return len(new)


def _receive_batches(rf, mirror: Path, own_log=None, ref: str = "") -> int:
    """Read log batches until the peer says done, appending them to this device's
    copy of each peer log. A batch for this device's own log is refused — the device
    wrote it, and a copy of it back would only duplicate it — and so is one of another
    vault than *ref* (an older version sends all it holds)."""
    count = 0
    while True:
        message = _read_line(rf)
        if message.get("done"):
            return count
        name = str(message.get("log", ""))
        lines = message.get("lines")
        end = message.get("to")
        if not _valid_log_name(name) or not isinstance(end, int) or not isinstance(lines, list):
            raise WifiSyncError("the peer sent a malformed log batch")
        if (own_log and name.lower() == own_log.lower()) or (ref and not _of_vault(name, ref)):
            continue  # our own log (Windows takes another case for the same file), or another's
        for line in lines:
            if not isinstance(line, str) or "\n" in line:
                raise WifiSyncError("the peer sent a malformed log line")
            try:
                parsed = json.loads(line)
            except (ValueError, RecursionError) as error:
                raise WifiSyncError(
                    f"the peer sent a line that is not an entry: {error}"
                ) from error
            if not isinstance(parsed, dict):
                raise WifiSyncError("the peer sent a line that is not an entry")
        count += _append_batch(mirror / SYNC_DIR / name, lines, end)


# --- the server ---------------------------------------------------------------------


class SyncServer:
    """Serves this device's sync logs to paired devices on the local network, and pairs with
    a device on which *code*, the one on this device's screen, was typed.

    *key_for* turns the device id a peer connects as into the pair's key (or None, which
    refuses it): the UI keeps the peers.
    """

    def __init__(
        self,
        mirror: Path,
        vault_id: str,
        device: str,
        key_for,
        on_pair=None,
        name: str = "",
        on_round=None,
        kind: str = "",
        code: PairingCode | None = None,
    ):
        self.mirror = mirror
        self.vault_id = vault_id
        self.name = name[:NAME_CAP]
        self.kind = kind
        self.ref = vault_ref(vault_id)
        self.device = device
        self.own_log = _log_name(vault_id, device)
        self._lookup = key_for  # not self._key_for: that would hide the guard below
        self._code = code or PairingCode()
        # A pairing finished: the UI records the other device. It is called with the
        # PairResult and where that device serves: its address and port, or "" and 0.
        self._on_pair = on_pair
        # The server serves log files; only the app can open the vault. It is called on the
        # server's thread with False before a paired device reads the logs (return once this
        # device's latest edits are in them) and with True after one left entries (merge them).
        self._on_round = on_round
        self._stop = threading.Event()
        self._socket: socket.socket | None = None
        self.port = 0
        self._places = threading.BoundedSemaphore(MAX_CONNECTIONS)

    def start(self) -> int:
        if not PSK_AVAILABLE:
            raise WifiSyncError("this Python has no TLS-PSK support (needs 3.13+)")
        server = socket.socket()
        if os.name == "posix":  # or a restart finds its own port still closing, and moves
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            server.bind(("", DEFAULT_PORT))
        except OSError:  # taken (another vault, another app): any free port
            server.bind(("", 0))
        self.port = server.getsockname()[1]
        server.listen(MAX_CONNECTIONS)
        server.settimeout(0.5)
        self._socket = server
        threading.Thread(target=self._accept_loop, name="zettelapp-wifi-sync", daemon=True).start()
        return self.port

    def stop(self) -> None:
        self._stop.set()
        if self._socket is not None:
            with contextlib.suppress(OSError):  # Linux: lets go of the port now, not when
                self._socket.shutdown(socket.SHUT_RDWR)  # the waiting accept() returns
            self._socket.close()

    def _accept_loop(self) -> None:
        while not self._stop.is_set():
            try:
                conn, addr = self._socket.accept()
            except TimeoutError:
                continue
            except OSError:
                break  # the listening socket was closed
            if not self._places.acquire(blocking=False):
                conn.close()
                continue
            threading.Thread(
                target=self._serve, args=(conn, addr), name="zettelapp-wifi-peer", daemon=True
            ).start()

    def _key_for(self, identity: str) -> bytes | None:
        try:
            key = self._lookup(identity)
        except Exception:  # a broken lookup must not kill the handshake thread
            return None
        return key if isinstance(key, bytes) and len(key) >= 16 else None

    def _report_pair(self, peer: str, key: bytes, hello: dict, address: str) -> None:
        port = hello.get("port")
        if not (isinstance(port, int) and 0 < port < 65536):
            address, port = "", 0
        name, kind = str(hello.get("name", ""))[:NAME_CAP], _clean_kind(hello.get("kind"))
        done = PairResult(peer, key, name, _clean_vault_id(hello.get("vault")), kind)
        try:
            self._on_pair(done, address, port)
        except Exception:  # noqa: BLE001 - the UI records it; never crash the server here
            pass

    def _report_round(self, arrived: bool) -> None:
        if self._on_round is None:
            return
        try:
            self._on_round(arrived)
        except Exception:  # noqa: BLE001 - the round goes on with the logs as they are
            pass

    def _serve(self, conn, addr) -> None:
        """Answer one connection: a pairing starts with a line of text, a round with TLS."""
        try:
            with conn:
                conn.settimeout(STRANGER_SECONDS)
                if conn.recv(1, socket.MSG_PEEK) == b"{":
                    self._pair(conn, str(addr[0]))
                else:
                    self._answer(conn)
        except (OSError, WifiSyncError, ValueError):
            pass  # a failed round never takes the server down
        finally:
            self._places.release()

    def _pair(self, conn, address: str) -> None:
        with _deadline(conn, STRANGER_SECONDS):
            start = _read_plain(conn)
            if start.get("pair") != "start" or start.get("protocol") != PAIRING_PROTOCOL:
                _send_plain(conn, {"pair": "version", "protocol": PAIRING_PROTOCOL})
                return
            peer = _peer_id(start, self.device)
            code = self._code.attempt()
            if not code:
                _send_plain(conn, {"pair": "closed"})
                return
            try:
                mine = KeyAgreement(code, typed=False)
                keys = mine.keys(start.get("share"), self.device, peer)
                _send_plain(conn, {"pair": "go", "device": self.device, "share": mine.share})
                self._finish_pairing(conn, address, peer, keys)
            except (OSError, WifiSyncError, ValueError):
                self._code.failed()
                raise

    def _finish_pairing(self, conn, address: str, peer: str, keys: PairKeys) -> None:
        """TLS under the exchange's key shows whether the code was right; then each device
        says what it is."""
        context = _server_context({PAIRING_IDENTITY: keys.connection}.get)
        with context.wrap_socket(conn, server_side=True, do_handshake_on_connect=False) as tls:
            with _deadline(tls, STRANGER_SECONDS):
                tls.do_handshake()
                with tls.makefile("rb") as rf, tls.makefile("wb") as wf:
                    hello = _read_line(rf)
                    self._code.worked()
                    # Kept before the reply: the other may sync as soon as it hears it.
                    if self._on_pair is not None:
                        self._report_pair(peer, keys.lasting, hello, address)
                    told = {"name": self.name, "vault": self.vault_id, "kind": self.kind}
                    _json_line(wf, {"pair": "ok", "device": self.device, **told})

    def _answer(self, conn) -> None:
        """One round with a paired device."""
        identities: list[str] = []  # the last one asked for is the one whose key fitted

        def key_for(identity: str) -> bytes | None:
            identities.append(identity)
            return self._key_for(identity)

        context = _server_context(key_for)
        with context.wrap_socket(conn, server_side=True, do_handshake_on_connect=False) as tls:
            with _deadline(tls, STRANGER_SECONDS):
                tls.do_handshake()
            tls.settimeout(30)
            with tls.makefile("rb") as rf, tls.makefile("wb") as wf:
                first = _read_line(rf)
                self._report_round(arrived=False)
                done = _run_exchange(
                    rf,
                    wf,
                    self.mirror,
                    self.ref,
                    self.device,
                    identities[-1],
                    theirs=first,
                    own_log=self.own_log,
                    name=self.name,
                )
                if done["received"]:
                    self._report_round(arrived=True)


# --- the client ---------------------------------------------------------------------


def pair_with(
    host: str,
    port: int,
    code: str,
    device: str,
    name: str = "",
    vault_id: str = "",
    serves_on: int = 0,
    kind: str = "",
) -> PairResult:
    """Pair with the device at *host*:*port* through its code. Both sides learn each
    other's name, vault id and kind (only a device that knows the code hears them), and
    keep the same lasting key. *serves_on* is this device's own sync port: the other
    side keeps it, so it can sync with this device later even where discovery fails."""
    if not PSK_AVAILABLE:
        raise WifiSyncError("this Python has no TLS-PSK support (needs 3.13+)")
    told = {"name": name[:NAME_CAP], "vault": vault_id, "port": serves_on, "kind": kind}
    try:
        with socket.create_connection((host, port), timeout=10.0) as sock:
            peer, keys = _agree(sock, code, device)
            with _pairing_tls(sock, keys.connection) as tls:
                with tls.makefile("rb") as rf, tls.makefile("wb") as wf:
                    _json_line(wf, {"pair": "hello", "device": device, **told})
                    reply = _read_line(rf)
    except (OSError, ValueError) as error:
        raise WifiSyncError(f"could not reach the device: {error}") from error
    return PairResult(
        peer,
        keys.lasting,
        str(reply.get("name", ""))[:NAME_CAP],
        _clean_vault_id(reply.get("vault")),
        _clean_kind(reply.get("kind")),
    )


def _agree(sock: socket.socket, code: str, device: str) -> tuple[str, PairKeys]:
    """The exchange of core.pairing with the device that shows *code*: its id, and the keys."""
    mine = KeyAgreement(code, typed=True)
    start = {"pair": "start", "protocol": PAIRING_PROTOCOL}
    _send_plain(sock, {**start, "device": device, "share": mine.share})
    try:
        answer = _read_plain(sock)
    except TimeoutError:
        raise
    except (OSError, WifiSyncError):
        answer = {}  # versions up to 1.7.0 take the line for broken TLS, and hang up
    if answer.get("pair") == "closed":
        raise WifiSyncError(_("That device shows no code now. Open pairing on it and try again."))
    if answer.get("pair") != "go":
        raise WifiSyncError(
            _("One of the two devices has an older ZettelApp. Update it, then pair again.")
        )
    peer = _peer_id(answer, device)
    return peer, mine.keys(answer.get("share"), device, peer)


def _pairing_tls(sock: socket.socket, key: bytes) -> ssl.SSLSocket:
    try:
        return _start_tls(sock, PAIRING_IDENTITY, key)
    except TimeoutError:
        raise
    except OSError as error:
        raise WifiSyncError(
            _("That is not the code on the other device's screen, or it has changed.")
        ) from error


def _start_tls(sock: socket.socket, identity: str, key: bytes) -> ssl.SSLSocket:
    context = _client_context(identity, key)
    return context.wrap_socket(sock, server_hostname="zettelapp-sync.local")


def round_with(
    host: str,
    port: int,
    mirror: Path,
    vault_id: str,
    device: str,
    peer: str,
    key: bytes,
    name: str = "",
) -> dict:
    """One exchange with a paired device: entries each side lacks travel, the
    peer's log copies here, and the merge runs afterwards through sync_folder."""
    if not PSK_AVAILABLE:
        raise WifiSyncError("this Python has no TLS-PSK support (needs 3.13+)")
    try:
        tls = _start_tls(socket.create_connection((host, port), timeout=10.0), device, key)
    except OSError as error:
        raise WifiSyncError(f"could not reach the device: {error}") from error
    try:
        with tls, tls.makefile("rb") as rf, tls.makefile("wb") as wf:
            return _run_exchange(
                rf,
                wf,
                mirror,
                vault_ref(vault_id),
                device,
                peer,
                own_log=_log_name(vault_id, device),
                name=name,
            )
    except WifiSyncError:
        raise
    except (OSError, ValueError) as error:
        raise WifiSyncError(f"the exchange broke off: {error}") from error


# --- discovery ----------------------------------------------------------------------


class Announcer:
    """Announces the vault's sync service on the local network (mDNS/DNS-SD) and
    finds the devices announcing the same vault. The service name carries only a
    hash of the vault id; the TXT record carries this device's id and name, and
    says when its pairing dialog is open — then devices that keep another vault
    see it too, so a new device can pair and join. *on_reach* fires from the
    resolver's thread whenever the set of devices in reach changes:
    ``{device_id: Reach}``.

    zeroconf is imported here, not at the top, so importing the core never
    requires it (the Android core runs without this module's dependencies)."""

    def __init__(self, vault_id: str, device: str, on_reach, name: str = ""):
        if not PSK_AVAILABLE:
            raise WifiSyncError("this Python has no TLS-PSK support (needs 3.13+)")
        self.ref = vault_ref(vault_id)
        self.device = device
        self.name = name[:NAME_CAP]
        self.on_reach = on_reach
        self.pairing = False
        self._port = 0
        self._zeroconf = None
        self._info = None
        self._browser = None
        self._lock = threading.Lock()
        self._reach: dict[str, Reach] = {}
        self._names: dict[str, str] = {}  # service instance name -> device id

    def _service_info(self, registered=None):
        """The service record, with the host and address to connect to: zeroconf fills
        in neither, and refuses an update without them, which keeps those of the
        *registered* one."""
        from zeroconf import ServiceInfo

        properties = {"device": self.device, "v": str(PROTOCOL), "name": self.name}
        if self.pairing:
            properties["pair"] = "1"
        if registered is not None:
            server, addresses = registered.server, registered.addresses
        else:
            server = f"zettelapp-{self.device[:8]}.local."
            # One address: a phone may pick any listed, and others can be virtual adapters.
            host = local_address()
            addresses = [socket.inet_aton(host)] if host else []
        return ServiceInfo(
            SERVICE_TYPE,
            f"{self.ref}-{self.device[:8]}.{SERVICE_TYPE}",
            port=self._port,
            properties=properties,
            server=server,
            addresses=addresses,
        )

    def register(self, port: int) -> None:
        from zeroconf import Zeroconf

        self._port = port
        self._zeroconf = Zeroconf()
        self._info = self._service_info()
        self._zeroconf.register_service(self._info)

    def set_pairing(self, on: bool) -> None:
        """Say on the network whether the pairing dialog is open."""
        if on == self.pairing:
            return
        self.pairing = on
        if self._zeroconf is not None and self._info is not None:
            self._info = self._service_info(self._info)
            self._zeroconf.update_service(self._info)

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

    def in_reach(self) -> dict[str, Reach]:
        with self._lock:
            return dict(self._reach)

    def _set(self, name: str, device: str, reach: Reach) -> None:
        with self._lock:
            if device not in self._reach and len(self._reach) >= MAX_REACH:
                return
            self._names[name] = device
            self._reach[device] = reach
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

    @staticmethod
    def _text(props: dict, key: str) -> str:
        value = props.get(key.encode("utf-8")) or props.get(key) or ""
        return value.decode("utf-8", "replace") if isinstance(value, bytes) else str(value)

    def add_service(self, zeroconf, type_, name) -> None:
        info = zeroconf.get_service_info(type_, name)
        if info is None:
            return
        props = info.properties or {}
        device = self._text(props, "device")
        if not is_valid_device_id(device) or device == self.announcer.device:
            return
        joined = info.name.split(".", 1)[0].startswith(f"{self.announcer.ref}-")
        if not joined and self._text(props, "pair") != "1":
            return  # another vault, its pairing dialog closed: the network saw no names
        addresses = info.parsed_addresses()
        if addresses:
            reach = Reach(addresses[0], info.port, self._text(props, "name")[:NAME_CAP], joined)
            self.announcer._set(name, device, reach)

    def update_service(self, zeroconf, type_, name) -> None:
        self.add_service(zeroconf, type_, name)

    def remove_service(self, zeroconf, type_, name) -> None:
        self.announcer._drop(name)
