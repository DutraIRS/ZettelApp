"""Tools ▸ Options ▸ Sync: the synced folder is remembered and synced with from there, and the
Wi-Fi panel is the one Tools ▸ Sync over Wi-Fi shows."""

# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)

from pathlib import Path

import pytest

from tests.test_ui_smoke import window  # noqa: F401
from zettelapp import settings
from zettelapp.core.wifi_sync import PSK_AVAILABLE
from zettelapp.ui.options import PAGES
from zettelapp.ui.settings_dialog import OptionsDialog


def test_the_folder_chosen_is_remembered_and_synced_with(window, tmp_path, monkeypatch):
    synced = tmp_path / "Synced"
    synced.mkdir()
    settings.put(settings.SYNC_FOLDER, "")
    starts = []

    def pick(_parent, _title, start):
        starts.append(start)
        return str(synced)

    monkeypatch.setattr("zettelapp.ui.main_window.QFileDialog.getExistingDirectory", pick)
    options = OptionsDialog(window, "Sync")
    assert not options.sync_now.isEnabled() and options.sync_stop.isHidden()
    options.sync_choose.click()
    assert settings.get(settings.SYNC_FOLDER) == str(synced)
    assert options.sync_folder_label.text() == str(synced)
    assert options.sync_now.isEnabled() and not options.sync_stop.isHidden()

    window.vault.create_note("Travels", "to the other devices")
    options.sync_now.click()
    assert any((synced / ".zettelapp-sync").rglob("*")), "the round wrote the note logs"

    window.sync_folder_dialog()  # Tools ▸ Sync with a Synced Folder… starts there now
    assert Path(starts[-1]) == synced

    options.sync_stop.click()
    assert settings.get(settings.SYNC_FOLDER) == ""
    assert not options.sync_now.isEnabled()
    options.close()


@pytest.mark.skipif(not PSK_AVAILABLE, reason="Wi-Fi sync needs Python 3.13")
def test_pairing_is_on_the_page_and_open_only_while_it_shows(window, monkeypatch):
    """No second window: the switch, the code and the paired devices are on the Sync page."""
    from PySide6.QtWidgets import QApplication, QDialog

    calls = []
    monkeypatch.setattr(window.wifi, "set_enabled", calls.append)
    options = OptionsDialog(window, "Sync")
    options.show()
    QApplication.processEvents()
    panel = options.wifi_panel
    assert panel.window() is options and not options.findChildren(QDialog)
    assert panel.switch.isChecked() == window.wifi.enabled()
    panel.switch.setChecked(not window.wifi.enabled())
    assert calls == [panel.switch.isChecked()]  # at once, without OK or Apply
    assert window.wifi._pairing_code and panel.code_label.text()
    options.nav.setCurrentRow(0)
    assert window.wifi._pairing_code is None  # another page: no code is answered
    window.wifi.reachChanged.emit({})
    assert window.wifi._pairing_code is None
    options.nav.setCurrentRow(PAGES.index("Sync"))
    assert window.wifi._pairing_code
    window.wifi.roundFailed.emit("The device refused the code.")
    assert panel.message.text() == "The device refused the code." and not panel.message.isHidden()
    options.reject()  # as Esc does
    assert window.wifi._pairing_code is None
