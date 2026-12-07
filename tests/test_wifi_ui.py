# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""The Wi-Fi sync controller and its dialog: attach and stop, the status bar,
pairing end-to-end on loopback, and forgetting a paired device."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import pump, window  # noqa: F401,E402  (fixtures)
from zettelapp import settings  # noqa: E402
from zettelapp.core.wifi_sync import PSK_AVAILABLE, SyncServer, peer_key  # noqa: E402
from zettelapp.ui.wifi_sync import (  # noqa: E402
    WifiSyncDialog,
    forget_peer,
    paired_peers,
    remember_peer,
)

needs_psk = pytest.mark.skipif(not PSK_AVAILABLE, reason="TLS-PSK needs Python 3.13+")


class FakeAnnouncer:
    def __init__(self, vault_id, device, on_reach):
        self.vault_id = vault_id
        self.device = device
        self.on_reach = on_reach

    def register(self, port):
        self.port = port

    def browse(self):
        pass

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
    window.wifi.reach = {"b-dev": ("127.0.0.1", 1)}
    window.wifi._update_status()
    assert "1 device in reach" in window.status_wifi.text()
    window.wifi.reach = {"b-dev": ("127.0.0.1", 1), "c-dev": ("127.0.0.2", 2)}
    window.wifi._update_status()
    assert "2 devices in reach" in window.status_wifi.text()
    window.wifi.reach = {}
    window.wifi._update_status()
    assert window.status_wifi.isHidden()
    window.wifi.detach()


@needs_psk
def test_pairing_through_the_dialog_records_both_sides(window, tmp_path):
    from zettelapp.core.storage import Vault

    a = Vault.open(tmp_path / "a")
    captured: list[str] = []

    class Peers:
        peers: dict = {}
        code = "135792468"

        @staticmethod
        def key_for(identity, own=""):
            if identity == "pairing":
                from zettelapp.core.wifi_sync import pairing_key

                return pairing_key(Peers.code)
            return Peers.peers.get(identity)

    server = SyncServer(a.folder, a.vault_id, "a-dev", Peers.key_for, on_pair=captured.append)
    port = server.start()
    window.wifi.device = "b-dev"
    window.wifi.vault = window.vault
    window.wifi.announcer = FakeAnnouncer(a.vault_id, "b-dev", lambda reach: None)
    window.wifi.reach = {"a-dev": ("127.0.0.1", port)}
    try:
        window.wifi.pair_with_reachable("a-dev", "135792468")
        for _ in range(100):
            pump(50)
            if paired_peers():
                break
        assert "a-dev" in paired_peers()
        assert paired_peers()["a-dev"] == peer_key("135792468", "a-dev", "b-dev")
        assert captured == ["b-dev"]  # the showing side learned who typed its code
    finally:
        forget_peer("a-dev")
        server.stop()
        a.close()
        window.wifi.detach()


@needs_psk
def test_the_dialog_constructs_and_forgets(window):
    remember_peer("c-dev-1234", b"x" * 32)
    dialog = WifiSyncDialog(window, window.wifi)
    dialog.show()
    assert (
        dialog.code_label.text().replace(" ", "").isdigit()
        and len(dialog.code_label.text().replace(" ", "")) == 9
    )
    assert dialog.paired_list.count() == 1
    dialog.paired_list.setCurrentRow(0)
    dialog._forget()
    assert paired_peers() == {}
    dialog.close()
    dialog.deleteLater()
