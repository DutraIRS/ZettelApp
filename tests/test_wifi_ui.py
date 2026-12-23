# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""The Wi-Fi sync controller and its dialog: attach and stop, the status bar,
pairing end-to-end on loopback, and forgetting a paired device."""

import json
import os
import threading

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import pump, window  # noqa: F401,E402  (fixtures)
from zettelapp import settings  # noqa: E402
from zettelapp.core.pairing import TRIES, PairingCode  # noqa: E402
from zettelapp.core.wifi_sync import (  # noqa: E402
    PSK_AVAILABLE,
    Reach,
    SyncServer,
    WifiSyncError,
    device_name,
    pair_with,
    round_with,
)
from zettelapp.ui.wifi_sync import (  # noqa: E402
    WifiSyncDialog,
    forget_peer,
    paired_peers,
    remember_peer,
)

needs_psk = pytest.mark.skipif(not PSK_AVAILABLE, reason="TLS-PSK needs Python 3.13+")


class FakeAnnouncer:
    def __init__(self, vault_id, device, on_reach, name=""):
        self.pairing = False
        self.vault_id = vault_id
        self.device = device
        self.on_reach = on_reach

    def register(self, port):
        self.port = port

    def browse(self):
        pass

    def set_pairing(self, on):
        self.pairing = on

    def close(self):
        pass

    def in_reach(self):
        return {}


@needs_psk
def test_attach_runs_and_stop_stops(window, monkeypatch):
    import zettelapp.ui.wifi_sync as ui_wifi

    monkeypatch.setattr(ui_wifi, "Announcer", FakeAnnouncer)
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.attach(window.vault)
    assert window.wifi.server is not None and window.wifi.server.port
    window.wifi.stop()
    assert window.wifi.server is None and window.wifi.announcer is None
    settings.put(settings.WIFI_SYNC_ENABLED, False)
    window.wifi.attach(window.vault)
    assert window.wifi.server is None  # disabled: nothing announces
    window.wifi.detach()


def test_the_status_bar_counts_the_devices_in_reach(window):
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.vault = window.vault
    window.wifi.reach = {"b-dev": Reach("127.0.0.1", 1, "B")}
    window.wifi._update_status()
    assert "1 device in reach" in window.status_wifi.text()
    window.wifi.reach = {"b-dev": Reach("127.0.0.1", 1), "c-dev": Reach("127.0.0.2", 2)}
    window.wifi.reach["d-dev"] = Reach("127.0.0.3", 3, "Pairing", joined=False)  # not counted
    window.wifi._update_status()
    assert "2 devices in reach" in window.status_wifi.text()
    window.wifi.reach = {}
    window.wifi._update_status()
    assert window.status_wifi.isHidden()
    window.wifi.detach()


@needs_psk
def test_the_devices_discovery_finds_are_listed_and_counted(window, monkeypatch):
    """What the announcer reports was never kept: no device was listed, none could be paired
    with from here, and no round ran by itself."""
    import zettelapp.ui.wifi_sync as ui_wifi

    monkeypatch.setattr(ui_wifi, "Announcer", FakeAnnouncer)
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.attach(window.vault)
    dialog = WifiSyncDialog(window, window.wifi)
    dialog.show()
    try:
        found = {"b-dev": Reach("127.0.0.1", 1, "Beta"), "c-dev": Reach("127.0.0.2", 2, "Gamma")}
        window.wifi.announcer.on_reach(found)
        pump(50)
        combo = dialog.panel.reach_combo
        assert [combo.itemText(i) for i in range(combo.count())] == ["Beta", "Gamma"]
        assert dialog.panel.pair_button.isEnabled()
        assert "2 devices in reach" in window.status_wifi.text()
        combo.setCurrentIndex(1)
        window.wifi.announcer.on_reach(dict(found))  # heard again: the choice stays
        pump(50)
        assert combo.currentText() == "Gamma"
        late = window.wifi.announcer.on_reach
        window.wifi.stop()
        late(found)
        pump(50)
        assert window.wifi.reach == {}
    finally:
        dialog.close()
        dialog.deleteLater()
        window.wifi.detach()
        settings.put(settings.WIFI_SYNC_ENABLED, False)


@needs_psk
def test_pairing_through_the_dialog_records_both_sides(window, tmp_path):
    from zettelapp.core.storage import Vault

    a = Vault.open(tmp_path / "a")
    captured: list = []
    code = PairingCode()
    server = SyncServer(
        a.folder,
        a.vault_id,
        "a-dev",
        {}.get,
        on_pair=lambda *told: captured.append(told),
        name="Alpha",
        code=code,
    )
    port = server.start()
    window.wifi.device = "b-dev"
    window.wifi.vault = window.vault
    window.wifi.announcer = FakeAnnouncer(a.vault_id, "b-dev", lambda reach: None)
    window.wifi.reach = {"a-dev": Reach("127.0.0.1", port, "Alpha", joined=False)}
    try:
        window.wifi.pair_with_reachable("a-dev", code.show())
        for _ in range(100):
            pump(50)
            if paired_peers():
                break
        assert "a-dev" in paired_peers()
        peer = paired_peers()["a-dev"]
        assert (peer.name, peer.address, peer.port) == ("Alpha", "127.0.0.1", port)
        assert not peer.guessable
        # the showing side learned who typed its code, and which vault that device keeps
        told = ("b-dev", peer.key, device_name(), window.vault.vault_id, "computer")
        assert captured == [(told, "", 0)]
    finally:
        forget_peer("a-dev")
        server.stop()
        a.close()
        window.wifi.detach()


@needs_psk
def test_a_known_device_syncs_at_its_last_address(window, tmp_path, monkeypatch):
    """Choosing a paired device syncs with it even when discovery did not list it."""
    import zettelapp.ui.wifi_sync as ui_wifi
    from zettelapp.core.storage import Vault

    monkeypatch.setattr(ui_wifi, "Announcer", FakeAnnouncer)
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.attach(window.vault)
    key = b"k" * 32
    other = Vault.open(tmp_path / "other")
    with other.transaction():
        other._set_meta("vault_id", window.vault.vault_id)  # a device of the same vault
    other.create_note("From the desk", "written on the other device")
    from zettelapp.core.sync import sync_folder

    sync_folder(other, other.folder, device="a-dev", state="sync-wifi")
    server = SyncServer(
        other.folder, window.vault.vault_id, "a-dev", {window.wifi.device: key}.get, name="Alpha"
    )
    port = server.start()
    remember_peer("a-dev", key, name="Old name", address="127.0.0.1", port=port)
    done: list = []
    window.wifi.roundDone.connect(done.append)
    try:
        window.wifi.round(only="a-dev")
        for _ in range(100):
            pump(50)
            if done:
                break
        assert done and done[0][0]["device"] == "a-dev"
        assert any(n.title == "From the desk" for n in window.vault.all_notes())
        assert paired_peers()["a-dev"].name == "Alpha"  # the name it gave on the wire
    finally:
        forget_peer("a-dev")
        server.stop()
        other.close()
        window.wifi.detach()
        settings.put(settings.WIFI_SYNC_ENABLED, False)


@needs_psk
def test_the_dialog_constructs_and_forgets(window):
    remember_peer("c-dev-1234", b"x" * 32, name="Laptop")
    dialog = WifiSyncDialog(window, window.wifi)
    dialog.show()
    assert dialog.panel.paired_list.item(0).text().startswith("Laptop")
    assert (
        dialog.panel.code_label.text().replace(" ", "").isdigit()
        and len(dialog.panel.code_label.text().replace(" ", "")) == 9
    )
    assert dialog.panel.paired_list.count() == 1
    dialog.panel.paired_list.setCurrentRow(0)
    dialog.panel._forget()
    assert paired_peers() == {}
    dialog.close()
    dialog.deleteLater()


@needs_psk
def test_devices_an_older_version_paired_are_marked(window):
    """Their key was drawn from the nine digits; pairing again replaces it."""
    old = {"old-dev": {"key": "78" * 32, "name": "Tablet"}, "older-dev": "79" * 32}
    settings.put(settings.WIFI_PEERS, json.dumps(old))
    dialog = WifiSyncDialog(window, window.wifi)
    panel = dialog.panel
    try:
        dialog.show()
        rows = [panel.paired_list.item(i).text() for i in range(2)]
        assert all(row.endswith("pair again") for row in rows)
        assert panel.guessable_label.isVisible()
        remember_peer("old-dev", name="Tablet 2")  # heard from, but not paired again
        assert paired_peers()["old-dev"].guessable
        for device in old:
            remember_peer(device, b"n" * 32)
        assert not any(peer.guessable for peer in paired_peers().values())
        panel.refresh()
        assert not panel.guessable_label.isVisible()
    finally:
        for device in old:
            forget_peer(device)
        dialog.close()
        dialog.deleteLater()


@needs_psk
def test_the_dialog_shows_the_new_code_after_wrong_tries(window, monkeypatch):
    import zettelapp.ui.wifi_sync as ui_wifi

    monkeypatch.setattr(ui_wifi, "Announcer", FakeAnnouncer)
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.attach(window.vault)
    dialog = WifiSyncDialog(window, window.wifi)
    try:
        dialog.show()
        first = window.wifi.code.value
        wrong = f"{(int(first) + 1) % 10**9:09d}"
        for _ in range(TRIES):
            with pytest.raises(WifiSyncError):
                pair_with("127.0.0.1", window.wifi.server.port, wrong, "p-dev")
        for _ in range(100):
            pump(20)
            if window.wifi.code.value != first:
                break
        pump(20)
        shown = dialog.panel.code_label.text().replace(" ", "")
        assert shown == window.wifi.code.value != first
    finally:
        dialog.close()
        dialog.deleteLater()
        window.wifi.detach()
        settings.put(settings.WIFI_SYNC_ENABLED, False)


@needs_psk
def test_a_device_paired_while_running_syncs_until_forgotten(window, tmp_path, monkeypatch):
    """The server learns of a new pairing, and of a forgotten one, without a restart."""
    import zettelapp.ui.wifi_sync as ui_wifi
    from zettelapp.core.storage import Vault
    from zettelapp.core.sync import sync_folder

    monkeypatch.setattr(ui_wifi, "Announcer", FakeAnnouncer)
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.attach(window.vault)  # running before the phone is known
    port, code = window.wifi.server.port, window.wifi.arm_pairing()
    phone = Vault.open(tmp_path / "phone")
    with phone.transaction():
        phone._set_meta("vault_id", window.vault.vault_id)
    sync_folder(phone, phone.folder, device="p-dev", state="sync-wifi")
    try:
        key = pair_with("127.0.0.1", port, code, "p-dev", "Phone").key
        assert "p-dev" in paired_peers()  # kept before the phone heard that it worked

        def sync():
            ref, desk = window.vault.vault_id, window.wifi.device
            return round_with("127.0.0.1", port, phone.folder, ref, "p-dev", desk, key)

        assert sync()
        forget_peer("p-dev")
        with pytest.raises(WifiSyncError):
            sync()
    finally:
        forget_peer("p-dev")
        phone.close()
        window.wifi.detach()
        settings.put(settings.WIFI_SYNC_ENABLED, False)


@needs_psk
def test_a_device_that_starts_the_round_gets_the_notes_and_leaves_its_own(
    window, tmp_path, monkeypatch
):
    """A phone that this computer cannot discover starts the round: this computer's latest notes
    are in it, and what the phone brings shows up without a round started here."""
    import zettelapp.ui.wifi_sync as ui_wifi
    from zettelapp.core.storage import Vault
    from zettelapp.core.sync import sync_folder

    monkeypatch.setattr(ui_wifi, "Announcer", FakeAnnouncer)
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.attach(window.vault)
    key = b"k" * 32
    remember_peer("p-dev", key, name="Phone")
    window.vault.create_note("From the computer", "no round has run here")
    phone = Vault.open(tmp_path / "phone")
    with phone.transaction():
        phone._set_meta("vault_id", window.vault.vault_id)
    phone.create_note("From the phone", "text", note_id="20200101000000")  # not the same second
    sync_folder(phone, phone.folder, device="p-dev", state="sync-wifi")
    there = ("127.0.0.1", window.wifi.server.port, phone.folder, window.vault.vault_id)
    there += ("p-dev", window.wifi.device, key)
    done: list = []
    caller = threading.Thread(target=lambda: done.append(round_with(*there)))

    def titles(vault) -> set[str]:
        return {n.title for n in vault.all_notes()}

    try:
        caller.start()
        for _ in range(200):
            pump(20)
            if done and "From the phone" in titles(window.vault):
                break
        assert "From the phone" in titles(window.vault)
        sync_folder(phone, phone.folder, device="p-dev", state="sync-wifi")
        assert "From the computer" in titles(phone)
    finally:
        caller.join(15)
        forget_peer("p-dev")
        phone.close()
        window.wifi.detach()
        settings.put(settings.WIFI_SYNC_ENABLED, False)


@needs_psk
def test_a_failed_round_or_pairing_says_why(window, monkeypatch):
    import socket

    import zettelapp.ui.wifi_sync as ui_wifi

    monkeypatch.setattr(ui_wifi, "Announcer", FakeAnnouncer)
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.attach(window.vault)
    with socket.socket() as closed:
        closed.bind(("127.0.0.1", 0))
        port = closed.getsockname()[1]  # nothing listens there once it is closed
    remember_peer("p-dev", b"k" * 32, name="Phone", address="127.0.0.1", port=port)
    window.wifi.reach = {"q-dev": Reach("127.0.0.1", port, "Tablet", joined=False)}
    said: list[str] = []
    window.wifi.roundFailed.connect(said.append)
    try:
        window.wifi.round(only="p-dev")
        window.wifi.pair_with_reachable("q-dev", "135792468")
        for _ in range(200):
            pump(50)
            if len(said) == 2:
                break
        assert len(said) == 2 and all(s.startswith("could not reach the device") for s in said)
    finally:
        forget_peer("p-dev")
        window.wifi.detach()
        settings.put(settings.WIFI_SYNC_ENABLED, False)


@needs_psk
@pytest.mark.parametrize("choice", ["merge", "replace", ""])
def test_a_computer_may_join_the_vault_of_the_one_whose_code_it_typed(
    window, tmp_path, monkeypatch, choice
):
    import zettelapp.ui.wifi_sync as ui_wifi
    from zettelapp.core.storage import Vault
    from zettelapp.core.sync import sync_folder

    asked: list = []

    def answer(_parent, *question) -> str:
        asked.append(question)
        return choice

    monkeypatch.setattr(ui_wifi, "Announcer", FakeAnnouncer)
    monkeypatch.setattr(ui_wifi, "ask_join", answer)
    monkeypatch.setattr(ui_wifi, "backups_dir", lambda: tmp_path / "backups")
    settings.put(settings.WIFI_SYNC_ENABLED, True)
    window.wifi.attach(window.vault)
    window.vault.create_note("Mine", "on this computer", note_id="20200101000001")
    before = window.vault.vault_id
    desk = Vault.open(tmp_path / "desk")
    desk.create_note("Theirs", "on the other one", note_id="20200101000002")
    sync_folder(desk, desk.folder, device="deskdev1", state="sync-wifi")
    code, keys = PairingCode(), {}

    def paired(done, *_where) -> None:
        keys[done.peer] = done.key

    here = (desk.folder, desk.vault_id, "deskdev1", keys.get, paired)
    server = SyncServer(*here, name="Alpha", kind="computer", code=code)
    port = server.start()
    window.wifi.announcer.on_reach({"deskdev1": Reach("127.0.0.1", port, "Alpha", joined=False)})
    said: list[str] = []
    window.wifi.notice.connect(said.append)
    window.wifi.roundFailed.connect(said.append)
    try:
        window.wifi.pair_with_reachable("deskdev1", code.show())
        for _ in range(300):
            pump(50)
            if said:
                break
        assert [question[:2] for question in asked] == [("Alpha", 1)]
        titles = {n.title for n in window.vault.all_notes()}
        sync_folder(desk, desk.folder, device="deskdev1", state="sync-wifi")  # it merges
        theirs = {n.title for n in desk.all_notes()}
        backups = list((tmp_path / "backups").rglob("zettel-*.db"))
        if not choice:
            assert window.vault.vault_id == before and "pair with it again" in said[0]
            assert "Mine" in titles and theirs == {"Theirs"}  # nothing left this computer
        else:
            assert said[0].startswith("Joined the vault of Alpha")
            assert window.vault.vault_id == desk.vault_id
            kept = {"Mine", "Theirs"} if choice == "merge" else {"Theirs"}
            assert titles == kept and theirs == kept
        assert len(backups) == (1 if choice == "replace" else 0)
    finally:
        forget_peer("deskdev1")
        server.stop()
        desk.close()
        window.wifi.detach()
        settings.put(settings.WIFI_SYNC_ENABLED, False)
