"""Sync over Wi-Fi: pairing by code, exchange of only what each side lacks, and the
folder sync's own merge afterwards. Every connection runs on loopback; the vaults
are temporary, the machine is never touched."""

import json
import time

import pytest

from zettelapp.core.storage import Vault
from zettelapp.core.sync import LOG_SUFFIX, SYNC_DIR, sync_folder
from zettelapp.core.wifi_sync import (
    PAIRING_IDENTITY,
    Reach,
    SyncServer,
    WifiSyncError,
    asks_to_join,
    new_pairing_code,
    pair_with,
    pairing_key,
    peer_key,
    round_with,
    vault_ref,
)

pytest.importorskip("ssl", reason="TLS-PSK needs Python 3.13+")
from zettelapp.core.wifi_sync import PSK_AVAILABLE  # noqa: E402

pytestmark = pytest.mark.skipif(not PSK_AVAILABLE, reason="TLS-PSK needs Python 3.13+")


class FakePeers:
    """The peers and the active pairing code, as the UI would hold them."""

    def __init__(self):
        self.peers: dict[str, bytes] = {}
        self.code: str | None = None

    def key_for(self, identity: str, own_device: str = "") -> bytes | None:
        if identity == PAIRING_IDENTITY:
            return pairing_key(self.code) if self.code else None
        return self.peers.get(identity)


def _server(mirror, vault_id, device, peers: FakePeers) -> SyncServer:
    return SyncServer(
        mirror,
        vault_id,
        device,
        lambda identity: peers.key_for(identity, device),
    )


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


def test_pairing_code_shape_and_key_symmetry():
    code = new_pairing_code()
    assert len(code) == 9 and code.isdigit()
    assert peer_key(code, "a-dev", "b-dev") == peer_key(code, "b-dev", "a-dev")
    assert peer_key(code, "a-dev", "b-dev") != pairing_key(code)


def test_vault_ref_learns_no_names():
    ref = vault_ref("some-vault-id")
    assert ref != "some-vault-id" and len(ref) == 16
    assert vault_ref("some-vault-id") == vault_ref("some-vault-id")


def test_pairing_exchanges_identity_and_both_derive_the_same_key(twin_vaults):
    a, b, mirror_a, _ = twin_vaults
    code = new_pairing_code()
    peers = FakePeers()
    peers.code = code
    peers.code_device = "a-dev"
    heard = []
    server = SyncServer(
        mirror_a,
        a.vault_id,
        "a-dev",
        lambda identity: peers.key_for(identity, "a-dev"),
        on_pair=lambda *told: heard.append(told),
        name="Desk",
    )
    port = server.start()
    try:
        done = pair_with("127.0.0.1", port, code, "b-dev", "Phone", "beef01", serves_on=4567)
        assert done.peer == "a-dev" and done.name == "Desk" and done.vault_id == a.vault_id
        assert bytes.fromhex(done.key_hex) == peer_key(code, "a-dev", "b-dev")
        # names and vaults go both ways; the showing side learns where the other serves
        assert heard == [("b-dev", "Phone", "beef01", "127.0.0.1", 4567, "")]
    finally:
        server.stop()


def test_a_pairing_says_what_each_device_is(twin_vaults):
    a, _, mirror_a, _ = twin_vaults
    code = new_pairing_code()
    peers = FakePeers()
    peers.code = code
    heard = []
    server = SyncServer(
        mirror_a,
        a.vault_id,
        "a-dev",
        peers.key_for,
        on_pair=lambda *told: heard.append(told),
        kind="computer",
    )
    port = server.start()
    try:
        done = pair_with("127.0.0.1", port, code, "b-dev", kind="phone")
        assert done.kind == "computer" and heard[0][-1] == "phone"
        assert pair_with("127.0.0.1", port, code, "c-dev", kind="toaster").kind == "computer"
        assert heard[1][-1] == ""  # nothing but the kinds there are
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
    key = peer_key("555555555", "a-dev", "b-dev")
    peers = FakePeers()
    peers.peers["b-dev"] = key
    server = _server(mirror_a, theirs.vault_id, "a-dev", peers)
    port = server.start()
    try:
        done = round_with("127.0.0.1", port, mirror_b, theirs.vault_id, "b-dev", "a-dev", key)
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
    peers = FakePeers()  # no pairing code is on the screen
    server = _server(mirror_a, a.vault_id, "a-dev", peers)
    port = server.start()
    try:
        with pytest.raises(WifiSyncError):
            pair_with("127.0.0.1", port, new_pairing_code(), "b-dev")
    finally:
        server.stop()


def test_entries_travel_and_merge(twin_vaults):
    a, b, mirror_a, mirror_b = twin_vaults
    key = peer_key("555555555", "a-dev", "b-dev")
    peers = FakePeers()
    peers.peers["b-dev"] = key
    server = _server(mirror_a, a.vault_id, "a-dev", peers)
    port = server.start()

    def wifi_round(mirror, device, peer, vault):
        result = round_with("127.0.0.1", port, mirror, vault.vault_id, device, peer, key)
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
    key_ab = peer_key("123123123", "a-dev", "b-dev")
    key_bc = peer_key("456456456", "b-dev", "c-dev")

    peers_b = FakePeers()
    peers_b.peers.update({"a-dev": key_ab, "c-dev": key_bc})
    server = _server(mirror_b, b.vault_id, "b-dev", peers_b)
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
    server = _server(mirror_a, a.vault_id, "a-dev", FakePeers())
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
                peer_key("000000000", "b-dev", "a-dev"),  # a key no device holds
            )
    finally:
        server.stop()


def test_another_vault_is_refused(twin_vaults):
    a, b, mirror_a, mirror_b = twin_vaults
    key = peer_key("777777777", "a-dev", "b-dev")
    peers = FakePeers()
    peers.peers["b-dev"] = key
    server = _server(mirror_a, a.vault_id, "a-dev", peers)
    port = server.start()
    try:
        with pytest.raises(WifiSyncError):  # the server refuses before replying
            round_with("127.0.0.1", port, mirror_b, "other-vault", "b-dev", "a-dev", key)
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


def test_malformed_log_names_are_refused(twin_vaults):
    """A batch for a name outside the log shape never lands on the disk."""
    from zettelapp.core.wifi_sync import _receive_batches

    mirror = twin_vaults[2]
    mirror.mkdir(parents=True, exist_ok=True)
    with pytest.raises(WifiSyncError):
        _receive_batches(
            FakeRf([{"log": "../escape.zsync", "to": 10, "lines": ['{"x": 1}']}, {"done": True}]),
            mirror,
        )
    assert not (mirror.parent / "escape.zsync").exists()  # nothing landed outside the logs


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
    assert paired_peers() == {"old-dev": Peer(bytes.fromhex("ab" * 32))}
    remember_peer("never-paired", name="Stranger")
    assert "never-paired" not in paired_peers()  # only a paired device is kept
    remember_peer("old-dev", name="Desk", address="192.168.1.7", port=48713)
    remember_peer("old-dev", address="192.168.1.9")  # a later round: the name stays
    assert paired_peers()["old-dev"] == Peer(bytes.fromhex("ab" * 32), "Desk", "192.168.1.9", 48713)
    forget_peer("old-dev")
    assert paired_peers() == {}
