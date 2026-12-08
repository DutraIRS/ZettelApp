"""Tools ▸ Options ▸ Sync: the synced folder is remembered and synced with from there, and the
Wi-Fi switch is the one the Wi-Fi sync window has."""

# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)

from pathlib import Path

import pytest

from tests.test_ui_smoke import window  # noqa: F401
from zettelapp import settings
from zettelapp.core.wifi_sync import PSK_AVAILABLE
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
def test_the_wifi_switch_is_saved_with_the_other_options(window, monkeypatch):
    calls = []
    monkeypatch.setattr(window.wifi, "set_enabled", calls.append)
    options = OptionsDialog(window, "Sync")
    assert options.wifi_on.isChecked() == window.wifi.enabled()
    options.wifi_on.setChecked(not window.wifi.enabled())
    assert options.apply()
    assert calls == [options.wifi_on.isChecked()]
    options.close()
