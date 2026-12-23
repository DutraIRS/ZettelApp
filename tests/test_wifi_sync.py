"""Sync over Wi-Fi: pairing by code, exchange of only what each side lacks, and the
folder sync's own merge afterwards. Every connection runs on loopback; the vaults
are temporary, the machine is never touched."""

import contextlib
import json
import socket
import time

import pytest

from zettelapp.core.pairing import PRIME, TRIES, KeyAgreement, PairingCode
from zettelapp.core.storage import Vault
from zettelapp.core.sync import LOG_SUFFIX, SYNC_DIR, sync_folder
from zettelapp.core.wifi_sync import (
    Reach,
    SyncServer,
    WifiSyncError,
    asks_to_join,
    pair_with,
    round_with,
    vault_ref,
)

pytest.importorskip("ssl", reason="TLS-PSK needs Python 3.13+")
from zettelapp.core.wifi_sync import PSK_AVAILABLE  # noqa: E402

pytestmark = pytest.mark.skipif(not PSK_AVAILABLE, reason="TLS-PSK needs Python 3.13+")


KEY = b"k" * 32  # the key a pairing left on both sides


def _server(mirror, vault_id, device, peers: dict[str, bytes], **options) -> SyncServer:
    return SyncServer(mirror, vault_id, device, peers.get, **options)


@pytest.fixture
def twin_vaults(tmp_path):
    """Two devices holding the same vault: a wholesale copy of one."""
    import shutil

    a = Vault.open(tmp_path / "vault")
    a.create_note("Seed", "start", tags=["idea"])
    a.close()
    shutil.copytree(tmp_path / "vault", tmp_path / "copy")
    a = Vault.open(tmp_path / "vault")
    b = Vault.open(tmp_path / "copy")
    yield a, b, tmp_path / "mirror-a", tmp_path / "mirror-b"
    a.close()
    b.close()


def _round(vault, folder, device):
    time.sleep(0.002)  # rounds on real machines are milliseconds apart; so are these
    return sync_folder(vault, folder, device=device)


def _agreed(typed: str, shown: str, ids=("b-dev", "a-dev"), told=("a-dev", "b-dev")):
    """Both sides' keys, when *typed* and *shown* are their codes."""
    phone, desk = KeyAgreement(typed, typed=True), KeyAgreement(shown, typed=False)
    return phone.keys(desk.share, *ids), desk.keys(phone.share, *told)


def test_the_same_code_gives_both_devices_the_same_keys():
    ours, theirs = _agreed("123456789", "123456789")
    assert ours == theirs and ours.connection != ours.lasting
    assert _agreed("123456789", "123456789")[0] != ours  # new keys each time
    ours, theirs = _agreed("123456789", "123456788")
    assert ours.connection != theirs.connection
    ours, theirs = _agreed("123456789", "123456789", told=("a-dev", "c-dev"))
    assert ours.connection != theirs.connection  # passed on by someone in between


def test_the_group_of_the_exchange_is_a_safe_one():
    half = (PRIME - 1) // 2
    assert PRIME.bit_length() == 3072
    assert all(pow(base, PRIME - 1, PRIME) == 1 for base in (2, 3, 5))
    assert all(pow(base, half - 1, half) == 1 for base in (2, 3, 5))


@pytest.mark.parametrize("number", [0, 1, PRIME - 1, PRIME, PRIME + 1])
def test_a_number_that_gives_the_keys_away_is_refused(number):
    agreement = KeyAgreement("123456789", typed=False)
    with pytest.raises(ValueError):
        agreement.keys(number.to_bytes(384, "big").hex(), "a-dev", "b-dev")


@pytest.mark.parametrize("share", [None, 7, "", "zz", "00", "ab" * 385])
def test_what_is_no_number_of_the_exchange_is_refused(share):
    with pytest.raises(ValueError):
        KeyAgreement("123456789", typed=False).keys(share, "a-dev", "b-dev")
    mine = KeyAgreement("123456789", typed=False)
    with pytest.raises(ValueError):
        mine.keys(mine.share, "a-dev", "b-dev")  # sent back as it came


def test_a_code_changes_after_a_few_wrong_tries():
    changes = []
    code = PairingCode(on_change=lambda: changes.append(code.value))
    assert code.attempt() == ""  # none on screen
    first = code.show()
    assert len(first) == 9 and first.isdigit()
    for _ in range(TRIES):
        assert code.attempt() == first
    assert code.attempt() == ""  # another one at the same time, before those have failed
    code.failed()
    assert changes == [code.value] and code.value not in ("", first)
    for _ in range(TRIES * 2):  # a right one starts the count again
        assert code.attempt()
        code.worked()
    assert len(changes) == 1
    code.hide()
    assert code.attempt() == ""


def test_vault_ref_learns_no_names():
    ref = vault_ref("some-vault-id")
    assert ref != "some-vault-id" and len(ref) == 16
    assert vault_ref("some-vault-id") == vault_ref("some-vault-id")


@pytest.fixture
def showing(tmp_path):
    """A server whose device shows a code; the pairings it hears of."""
    heard: list = []
    code = PairingCode()
    code.show()
    server = SyncServer(
        tmp_path / "mirror-a",
        "abc123",
        "a-dev",
        lambda identity: None,
        on_pair=lambda *told: heard.append(told),
        name="Desk",
        kind="computer",
        code=code,
    )
    port = server.start()
    yield port, code, heard
    server.stop()


def test_pairing_exchanges_identity_and_both_keep_the_same_key(showing):
    port, code, heard = showing
    here = ("127.0.0.1", port, code.value)
    done = pair_with(*here, "b-dev", "Phone", "beef01", serves_on=4567, kind="phone")
    assert done[0] == "a-dev" and done[2:] == ("Desk", "abc123", "computer")
    # names and vaults go both ways; the showing side learns where the other serves
    assert heard == [(("b-dev", done.key, "Phone", "beef01", "phone"), "127.0.0.1", 4567)]
    assert len(done.key) == 32
    other = pair_with(*here, "c-dev", kind="toaster")
    assert other.key != done.key and heard[1][0].kind == ""  # nothing but the kinds there are


def test_a_wrong_code_pairs_nothing_and_a_few_bring_a_new_one(showing):
    port, code, heard = showing
    first = code.value
    wrong = f"{(int(first) + 1) % 10**9:09d}"
    for _ in range(TRIES):
        assert code.value == first
        with pytest.raises(WifiSyncError, match="not the code"):
            pair_with("127.0.0.1", port, wrong, "b-dev")
    for _ in range(100):
        if code.value != first:
            break
        time.sleep(0.02)  # the server hears of the last one a moment later
    assert code.value != first and not heard
    with pytest.raises(WifiSyncError, match="not the code"):
        pair_with("127.0.0.1", port, first, "b-dev")
    assert pair_with("127.0.0.1", port, code.value, "b-dev").peer == "a-dev"


def test_an_older_version_is_told_apart(showing):
    """Versions up to 1.7.0 answer only TLS: they hang up on the exchange's first line."""
    import threading

    old = socket.create_server(("127.0.0.1", 0))

    def hang_up():
        conn, _ = old.accept()
        conn.recv(100)
        conn.sendall(b"\x15\x03\x03\x00\x02\x02F")  # TLS's alert: not a version it speaks
        conn.close()

    threading.Thread(target=hang_up, daemon=True).start()
    with old, pytest.raises(WifiSyncError, match="older ZettelApp"):
        pair_with("127.0.0.1", old.getsockname()[1], "123456789", "b-dev")
    # and the other way round: a pairing of another version is told so
    with socket.create_connection(("127.0.0.1", showing[0]), timeout=5) as sock:
        sock.sendall(b'{"pair": "start", "protocol": 99}\n')
        assert json.loads(sock.makefile().readline())["pair"] == "version"


def test_a_stranger_cannot_hold_the_server(tmp_path, monkeypatch):
    """Connections that say nothing, or a byte now and then, give their places back."""
    from zettelapp.core import wifi_sync

    monkeypatch.setattr(wifi_sync, "STRANGER_SECONDS", 1.5)
    server = _server(tmp_path / "a", "abc123", "a-dev", {"b-dev": KEY})
    port = server.start()
    there = ("127.0.0.1", port, tmp_path / "b", "abc123", "b-dev", "a-dev", KEY)
    held = [socket.create_connection(("127.0.0.1", port)) for _ in range(wifi_sync.MAX_CONNECTIONS)]
    try:
        with pytest.raises(WifiSyncError):  # every place is taken
            round_with(*there)
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            for sock in held[:4]:
                with contextlib.suppress(OSError):
                    sock.send(b"{")
            time.sleep(0.2)
            if server._places._value == wifi_sync.MAX_CONNECTIONS:
                break
        assert round_with(*there)["received"] == 0
    finally:
        for sock in held:
            sock.close()
        server.stop()


def test_a_device_is_who_its_key_says(tmp_path):
    """A paired device can't speak for another one, and only the pairing's own key pairs."""
    from zettelapp.core import wifi_sync

    heard: list = []
    server = _server(tmp_path / "a", "abc123", "a-dev", {"b-dev": KEY}, on_pair=heard.append)
    port = server.start()
    hello = {"device": "c-dev", "vault": vault_ref("abc123"), "protocol": 1, "logs": {}}
    try:
        for message in (hello, {"pair": "hello", "device": "b-dev", "protocol": 1}):
            sock = socket.create_connection(("127.0.0.1", port), timeout=5)
            with wifi_sync._start_tls(sock, "b-dev", KEY) as tls, tls.makefile("rwb") as wire:
                wifi_sync._json_line(wire, message)
                assert wire.readline() == b""  # it hangs up
        assert not heard
    finally:
        server.stop()


def test_much_to_send_both_ways_goes_through(tmp_path):
    """More than the network holds on its way, from each side: they take turns."""
    line = json.dumps({"stamp": [1, 0, "x"], "note": {"body": "y" * 5000}}) + "\n"
    for side in ("a", "b"):
        log = tmp_path / side / SYNC_DIR / f"abc123-{side}-dev{LOG_SUFFIX}"
        log.parent.mkdir(parents=True)
        log.write_text(line * 1000, encoding="utf-8", newline="\n")
    server = _server(tmp_path / "a", "abc123", "a-dev", {"b-dev": KEY})
    port = server.start()
    try:
        done = round_with("127.0.0.1", port, tmp_path / "b", "abc123", "b-dev", "a-dev", KEY)
        assert done["sent"] == done["received"] == 1000
    finally:
        server.stop()


@pytest.mark.parametrize(
    ("mine", "theirs", "typed", "asked"),
    [
        ("phone", "computer", True, True),  # the phone joins the computer, whoever typed
        ("phone", "computer", False, True),
        ("computer", "phone", True, False),
        ("computer", "phone", False, False),
        ("computer", "computer", True, True),  # between equals, the one that typed
        ("computer", "computer", False, False),
        ("phone", "phone", True, True),
        ("phone", "phone", False, False),
        ("phone", "", False, True),  # an older version says nothing: as before
        ("computer", "", True, False),
    ],
)
def test_only_one_of_two_paired_devices_is_asked_to_join(mine, theirs, typed, asked):
    assert asks_to_join(mine, theirs, typed) is asked


def test_a_round_carries_only_the_logs_of_its_vault(tmp_path):
    """Asking to join a vault must not leave this device's own notes there."""
    theirs, mine = Vault.open(tmp_path / "theirs"), Vault.open(tmp_path / "mine")
    theirs.create_note("Theirs", "on the other computer", note_id="20260101000001")
    mine.create_note("Mine", "not handed over", note_id="20260101000002")
    mirror_a, mirror_b = tmp_path / "mirror-a", tmp_path / "mirror-b"
    sync_folder(theirs, mirror_a, device="a-dev", state="sync-wifi")
    sync_folder(mine, mirror_b, device="b-dev", state="sync-wifi")
    server = _server(mirror_a, theirs.vault_id, "a-dev", {"b-dev": KEY})
    port = server.start()
    try:
        done = round_with("127.0.0.1", port, mirror_b, theirs.vault_id, "b-dev", "a-dev", KEY)
        assert done["sent"] == 0 and done["received"] == 1
        assert [p.name.partition("-")[0] for p in (mirror_a / SYNC_DIR).glob("*" + LOG_SUFFIX)] == [
            theirs.vault_id
        ]
    finally:
        server.stop()
        theirs.close()
        mine.close()


def test_pairing_refused_without_the_code(twin_vaults):
    a, b, mirror_a, _ = twin_vaults
    server = _server(mirror_a, a.vault_id, "a-dev", {})  # no pairing code is on the screen
    port = server.start()
    try:
        with pytest.raises(WifiSyncError, match="shows no code"):
            pair_with("127.0.0.1", port, "123456789", "b-dev")
    finally:
        server.stop()


def test_entries_travel_and_merge(twin_vaults):
    a, b, mirror_a, mirror_b = twin_vaults
    server = _server(mirror_a, a.vault_id, "a-dev", {"b-dev": KEY})
    port = server.start()

    def wifi_round(mirror, device, peer, vault):
        result = round_with("127.0.0.1", port, mirror, vault.vault_id, device, peer, KEY)
        sync_folder(vault, mirror, device=device, state="sync-wifi")
        return result

    try:
        a.create_note("From A", "written on device a", ["tag"])
        _round(a, mirror_a, "a-dev")  # the first round exports the seed note too
        result = wifi_round(mirror_b, "b-dev", "a-dev", b)
        assert result["received"] == 2 and result["sent"] == 0
        note = b.get_note(b.resolve_title("From A"))
        assert note is not None and "written on device a" in note.body

        b.create_note("From B", "written on device b")
        result = wifi_round(mirror_b, "b-dev", "a-dev", b)  # its merge exports From B afterwards
        assert result["sent"] == 1 and result["received"] == 0
        result = wifi_round(mirror_b, "b-dev", "a-dev", b)  # now From B travels
        assert result["sent"] == 1 and result["received"] == 0
        sync_folder(a, mirror_a, device="a-dev", state="sync-wifi")  # a's own round merges it
        assert a.resolve_title("From B") is not None

        # a's first wifi merge re-exports its vault under the wifi state; b drains it once
        draining = wifi_round(mirror_b, "b-dev", "a-dev", b)
        assert draining["sent"] == 0
        nothing = wifi_round(mirror_b, "b-dev", "a-dev", b)
        assert nothing["sent"] == 0 and nothing["received"] == 0  # then a quiet round sends nothing
    finally:
        server.stop()


def test_relay_through_a_third_device(tmp_path):
    """A's log reaches C through B: B keeps a copy of A's log and serves it on."""
    import shutil

    seed = Vault.open(tmp_path / "seed")
    seed.create_note("Seed", "start")
    seed.close()
    shutil.copytree(tmp_path / "seed", tmp_path / "b-vault")
    shutil.copytree(tmp_path / "seed", tmp_path / "c-vault")
    b = Vault.open(tmp_path / "b-vault")
    c = Vault.open(tmp_path / "c-vault")
    mirror_a = tmp_path / "mirror-a"
    mirror_b = tmp_path / "mirror-b"
    mirror_c = tmp_path / "mirror-c"
    key_ab, key_bc = b"1" * 32, b"2" * 32

    server = _server(mirror_b, b.vault_id, "b-dev", {"a-dev": key_ab, "c-dev": key_bc})
    port = server.start()
    try:
        a_log = Vault.open(tmp_path / "seed")
        # device a writes straight into its log through a round, then hands it to b
        a_folder = mirror_a
        a_log.create_note("Travels far", "from a to c through b")
        sync_folder(a_log, a_folder, device="a-dev", state="sync-wifi")
        round_with("127.0.0.1", port, a_folder, b.vault_id, "a-dev", "b-dev", key_ab)
        sync_folder(b, mirror_b, device="b-dev", state="sync-wifi")
        assert b.resolve_title("Travels far") is not None

        # c has never seen a: b serves a's mirrored log to c
        round_with("127.0.0.1", port, mirror_c, b.vault_id, "c-dev", "b-dev", key_bc)
        sync_folder(c, mirror_c, device="c-dev", state="sync-wifi")
        assert c.resolve_title("Travels far") is not None
        a_log.close()
    finally:
        server.stop()
        b.close()
        c.close()


def test_an_unpaired_device_is_answered_nothing(twin_vaults):
    a, b, mirror_a, _ = twin_vaults
    server = _server(mirror_a, a.vault_id, "a-dev", {})
    port = server.start()
    try:
        with pytest.raises(WifiSyncError):
            round_with(
                "127.0.0.1",
                port,
                mirror_a,
                a.vault_id,
                "b-dev",
                "a-dev",
                KEY,  # which no device there holds
            )
    finally:
        server.stop()


def test_another_vault_is_refused(twin_vaults):
    a, b, mirror_a, mirror_b = twin_vaults
    server = _server(mirror_a, a.vault_id, "a-dev", {"b-dev": KEY})
    port = server.start()
    try:
        with pytest.raises(WifiSyncError):  # the server refuses before replying
            round_with("127.0.0.1", port, mirror_b, "other-vault", "b-dev", "a-dev", KEY)
    finally:
        server.stop()


class FakeRf:
    """The reading end of a socket that says *messages*, one line each."""

    def __init__(self, messages):
        self.messages = iter(messages)

    def readline(self, cap):
        try:
            message = next(self.messages)
        except StopIteration:
            return b""
        return (json.dumps(message) + "\n").encode("utf-8")


def _batch(lines: list[str], start: int = 0) -> dict:
    end = start + sum(len(line.encode("utf-8")) + 1 for line in lines)
    return {"log": "vid-c-dev.zsync", "to": end, "lines": lines}


def test_a_log_copy_takes_only_what_it_lacks(tmp_path):
    """Two rounds at once may bring the same lines: the copy's own size decides what is
    new, so nothing lands twice and nothing lands past a gap."""
    from zettelapp.core.wifi_sync import _receive_batches, held_offsets

    one, two, three = '{"n": 1}', '{"n": 2, "t": "é"}', '{"n": 3}'
    copy = tmp_path / SYNC_DIR / "vid-c-dev.zsync"
    taken = _receive_batches(FakeRf([_batch([one, two]), {"done": True}]), tmp_path)
    assert taken == 2
    # Another round brings all three, then one past a gap.
    late = _batch(['{"n": 5}'], start=10_000)
    taken = _receive_batches(FakeRf([_batch([one, two, three]), late, {"done": True}]), tmp_path)
    assert taken == 1
    assert copy.read_text(encoding="utf-8").splitlines() == [one, two, three]
    assert held_offsets(tmp_path) == {"vid-c-dev.zsync": copy.stat().st_size}


def test_a_copy_cut_short_mid_line_is_mended(tmp_path):
    from zettelapp.core.wifi_sync import _receive_batches, held_offsets

    one, two = '{"n": 1}', '{"n": 2}'
    copy = tmp_path / SYNC_DIR / "vid-c-dev.zsync"
    copy.parent.mkdir(parents=True)
    copy.write_bytes((one + "\n" + '{"n": 2').encode("utf-8"))  # the app stopped mid-write
    assert held_offsets(tmp_path) == {"vid-c-dev.zsync": len(one) + 1}
    _receive_batches(FakeRf([_batch([two], start=len(one) + 1), {"done": True}]), tmp_path)
    assert copy.read_text(encoding="utf-8").splitlines() == [one, two]


@pytest.mark.parametrize(
    "name",
    ["../escape.zsync", "a-b:c.zsync", "a-b.zsync\n", "a-b.zsync.", "a-b/c.zsync", "é-b.zsync"],
)
def test_malformed_log_names_are_refused(tmp_path, name):
    """A batch for a name outside the log shape never lands on the disk."""
    from zettelapp.core.wifi_sync import _receive_batches

    with pytest.raises(WifiSyncError):
        _receive_batches(
            FakeRf([{"log": name, "to": 9, "lines": ['{"x": 1}']}, {"done": True}]), tmp_path / "in"
        )
    assert not list(tmp_path.rglob("*"))


def test_this_device_s_own_log_is_never_taken_from_another(tmp_path):
    """Nor under another case, which is the same file on Windows; nor an entry nested so
    deep that reading it fails."""
    from zettelapp.core.wifi_sync import _receive_batches

    batch = _batch(['{"n": 1}'])
    for own in ("vid-c-dev.zsync", "vid-C-DEV.zsync"):
        assert _receive_batches(FakeRf([batch, {"done": True}]), tmp_path, own_log=own) == 0
    with pytest.raises(WifiSyncError):
        _receive_batches(FakeRf([_batch(["[" * 200_000])]), tmp_path)
    assert not list(tmp_path.rglob("*.zsync"))


def test_opening_the_pairing_dialog_updates_the_announced_record():
    """The pair flag goes out in an update that keeps the registered host and addresses
    (zeroconf refuses an update without them)."""
    import socket

    from zettelapp.core.wifi_sync import Announcer

    updates = []

    class FakeZeroconf:
        def update_service(self, info):
            assert info.server, "zeroconf: ServiceInfo must have a server"
            updates.append(info)

    announcer = Announcer("my-vault-id", "a-dev-1234", lambda reach: None, name="Desk")
    announcer._port = 48713
    registered = announcer._service_info()
    registered.server = "desk.local."
    registered.addresses = [socket.inet_aton("192.168.1.7")]
    announcer._info, announcer._zeroconf = registered, FakeZeroconf()
    announcer.set_pairing(True)
    announcer.set_pairing(True)  # no change, no update
    announcer.set_pairing(False)
    assert [info.properties.get(b"pair") for info in updates] == [b"1", None]
    assert all(info.server == "desk.local." for info in updates)
    assert updates[-1].parsed_addresses() == ["192.168.1.7"]


def test_the_announced_record_says_where_to_connect(monkeypatch):
    """zeroconf fills in no address: a record without one is heard but cannot be used."""
    from zettelapp.core import wifi_sync

    monkeypatch.setattr(wifi_sync, "local_address", lambda: "192.168.1.7")
    announcer = wifi_sync.Announcer("my-vault-id", "a-dev-1234", lambda reach: None)
    announcer._port = 48713
    info = announcer._service_info()
    assert info.parsed_addresses() == ["192.168.1.7"]
    assert info.server == "zettelapp-a-dev-12.local."


def test_discovery_filters_by_vault_and_device():
    """The browser keeps only the same vault's other devices, and drops the gone ones."""
    from zettelapp.core.wifi_sync import SERVICE_TYPE, Announcer, _Listener

    announcer = Announcer("my-vault-id", "a-dev-1234", lambda reach: None)
    listener = _Listener(announcer)
    ref = vault_ref("my-vault-id")
    infos: dict = {}

    class FakeInfo:
        def __init__(self, name, device):
            self.name = name
            self.port = 47331
            self.properties = {b"device": device.encode("utf-8"), b"name": b"Desk"}
            infos[name] = self

        def parsed_addresses(self):
            return ["192.168.1.7"]

    class FakeZeroconf:
        def get_service_info(self, type_, name):
            return infos.get(name)

    zeroconf = FakeZeroconf()
    same_vault = FakeInfo(f"{ref}-b-dev-uu.{SERVICE_TYPE}", "b-dev-uuid")
    listener.add_service(zeroconf, SERVICE_TYPE, same_vault.name)
    b = Reach("192.168.1.7", 47331, "Desk", True)
    assert announcer.in_reach() == {"b-dev-uuid": b}

    other_vault = FakeInfo(f"{'0' * 16}-c-dev-u.{SERVICE_TYPE}", "c-dev-uuid")
    listener.add_service(zeroconf, SERVICE_TYPE, other_vault.name)
    assert announcer.in_reach() == {"b-dev-uuid": b}  # another vault: ignored

    own = FakeInfo(f"{ref}-a-dev-1.{SERVICE_TYPE}", "a-dev-1234")
    listener.add_service(zeroconf, SERVICE_TYPE, own.name)
    assert announcer.in_reach() == {"b-dev-uuid": b}  # ourselves: ignored

    # Another vault whose pairing dialog is open: seen, so a new device can pair and join.
    other_vault.properties[b"pair"] = b"1"
    listener.add_service(zeroconf, SERVICE_TYPE, other_vault.name)
    assert announcer.in_reach()["c-dev-uuid"] == Reach("192.168.1.7", 47331, "Desk", False)

    listener.remove_service(zeroconf, SERVICE_TYPE, same_vault.name)
    listener.remove_service(zeroconf, SERVICE_TYPE, other_vault.name)
    assert announcer.in_reach() == {}  # the devices are gone


def test_paired_devices_keep_a_name_and_their_last_address():
    from zettelapp import settings
    from zettelapp.core.wifi_sync import Peer, forget_peer, paired_peers, remember_peer

    settings.put(settings.WIFI_PEERS, json.dumps({"old-dev": "ab" * 32}))  # the key alone
    assert paired_peers() == {"old-dev": Peer(bytes.fromhex("ab" * 32), guessable=True)}
    remember_peer("never-paired", name="Stranger")
    assert "never-paired" not in paired_peers()  # only a paired device is kept
    remember_peer("old-dev", name="Desk", address="192.168.1.7", port=48713)
    remember_peer("old-dev", address="192.168.1.9")  # a later round: the name stays
    kept = Peer(bytes.fromhex("ab" * 32), "Desk", "192.168.1.9", 48713, guessable=True)
    assert paired_peers()["old-dev"] == kept
    forget_peer("old-dev")
    assert paired_peers() == {}
