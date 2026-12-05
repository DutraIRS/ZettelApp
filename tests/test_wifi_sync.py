"""Sync over Wi-Fi: pairing by code, exchange of only what each side lacks, and the
folder sync's own merge afterwards. Every connection runs on loopback; the vaults
are temporary, the machine is never touched."""

import json
import time

import pytest

from zettelapp.core.storage import Vault
from zettelapp.core.sync import sync_folder
from zettelapp.core.wifi_sync import (
    PAIRING_IDENTITY,
    SyncServer,
    WifiSyncError,
    load_offsets,
    new_pairing_code,
    pair_with,
    pairing_key,
    peer_key,
    round_with,
    store_offsets,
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
    server = _server(mirror_a, a.vault_id, "a-dev", peers)
    port = server.start()
    try:
        peer, key_hex = pair_with("127.0.0.1", port, code, "b-dev")
        assert peer == "a-dev"
        assert bytes.fromhex(key_hex) == peer_key(code, "a-dev", "b-dev")
    finally:
        server.stop()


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


def test_offsets_track_what_was_read(twin_vaults):
    a, b, mirror_a, mirror_b = twin_vaults
    assert load_offsets(mirror_b) == {}
    store_offsets(mirror_b, {"a-dev-deadbeef.zsync": 42})
    assert load_offsets(mirror_b) == {"a-dev-deadbeef.zsync": 42}
    store_offsets(mirror_b, {})  # a corrupt file reads as nothing
    (mirror_b / "wifi-offsets.json").write_text("not json", encoding="utf-8")
    assert load_offsets(mirror_b) == {}


def test_malformed_log_names_are_refused(twin_vaults):
    """A batch for a name outside the log shape never lands on the disk."""
    from zettelapp.core.wifi_sync import _receive_batches

    mirror = twin_vaults[2]
    mirror.mkdir(parents=True, exist_ok=True)

    class FakeRf:
        def __init__(self, messages):
            self.messages = iter(messages)

        def readline(self, cap):
            try:
                message = next(self.messages)
            except StopIteration:
                return b""
            return (json.dumps(message) + "\n").encode("utf-8")

    offsets: dict[str, int] = {}
    with pytest.raises(WifiSyncError):
        _receive_batches(
            FakeRf([{"log": "../escape.zsync", "to": 10, "lines": ['{"x": 1}']}, {"done": True}]),
            mirror,
            offsets,
        )
    assert not (mirror.parent / "escape.zsync").exists()  # nothing landed outside the logs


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
            self.properties = {b"device": device.encode("utf-8")}
            infos[name] = self

        def parsed_addresses(self):
            return ["192.168.1.7"]

    class FakeZeroconf:
        def get_service_info(self, type_, name):
            return infos.get(name)

    zeroconf = FakeZeroconf()
    same_vault = FakeInfo(f"{ref}-b-dev-uu.{SERVICE_TYPE}", "b-dev-uuid")
    listener.add_service(zeroconf, SERVICE_TYPE, same_vault.name)
    assert announcer.in_reach() == {"b-dev-uuid": ("192.168.1.7", 47331)}

    other_vault = FakeInfo(f"{'0' * 16}-c-dev-u.{SERVICE_TYPE}", "c-dev-uuid")
    listener.add_service(zeroconf, SERVICE_TYPE, other_vault.name)
    assert announcer.in_reach() == {"b-dev-uuid": ("192.168.1.7", 47331)}  # another vault: ignored

    own = FakeInfo(f"{ref}-a-dev-1.{SERVICE_TYPE}", "a-dev-1234")
    listener.add_service(zeroconf, SERVICE_TYPE, own.name)
    assert announcer.in_reach() == {"b-dev-uuid": ("192.168.1.7", 47331)}  # ourselves: ignored

    listener.remove_service(zeroconf, SERVICE_TYPE, same_vault.name)
    assert announcer.in_reach() == {}  # the device is gone
