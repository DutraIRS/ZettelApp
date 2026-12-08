"""A phone's vault joining the vault a desktop syncs through a folder."""

import time

import pytest

from zettelapp.core.starter import create_starter_notes
from zettelapp.core.storage import Vault
from zettelapp.core.sync import own_log_name, sync_folder
from zettelapp.core.sync_join import folder_vaults, join_vault, own_notes

SAME_SECOND = "20261206120000"  # a note made on both devices in the same second


@pytest.fixture
def devices(tmp_path):
    """A desktop vault already syncing through the folder, and a new phone vault."""
    desktop = Vault.open(tmp_path / "desktop")
    desktop.create_note("Desktop idea", "written at the desk")
    desktop.create_note("Desktop twin", "made on the desktop", note_id=SAME_SECOND)
    phone = Vault.open(tmp_path / "phone")
    create_starter_notes(phone, touch=True)
    yield desktop, phone, tmp_path / "folder"
    desktop.close()
    phone.close()


def _round(vault, folder, device):
    time.sleep(0.002)
    return sync_folder(vault, folder, device=device)


def _titles(vault):
    return sorted(note.title for note in vault.all_notes())


def test_the_folder_says_which_vaults_sync_through_it(devices):
    desktop, phone, folder = devices
    assert folder_vaults(folder) == {}
    _round(desktop, folder, "desk0001")
    assert folder_vaults(folder) == {desktop.vault_id: {"devices": 1, "notes": 2}}
    assert own_notes(phone) == 0  # only starter notes nobody has touched


def test_merge_keeps_the_phone_s_own_notes_and_leaves_its_starter_notes(devices):
    desktop, phone, folder = devices
    _round(desktop, folder, "desk0001")
    phone.create_note("Phone thought", "written on the bus")
    phone.create_note("Phone twin", "made on the phone", note_id=SAME_SECOND)
    edited = next(n for n in phone.all_notes() if n.title == "Mind maps")
    edited.body += "\n\nMy own addition."
    phone.save_note(edited)
    assert own_notes(phone) == 3

    result = join_vault(phone, desktop.vault_id, folder)
    assert result == {"removed": 10, "renumbered": 1}
    assert phone.vault_id == desktop.vault_id
    assert _titles(phone) == ["Mind maps", "Phone thought", "Phone twin"]
    assert phone.get_note(SAME_SECOND) is None  # the phone's twin moved to a free id

    _round(phone, folder, "phone001")
    _round(desktop, folder, "desk0001")
    both = ["Desktop idea", "Desktop twin", "Mind maps", "Phone thought", "Phone twin"]
    assert _titles(phone) == both
    assert _titles(desktop) == both
    assert desktop.get_note(SAME_SECOND).title == "Desktop twin"


def test_replace_takes_the_desktop_s_notes_and_sends_nothing(devices):
    desktop, phone, folder = devices
    _round(desktop, folder, "desk0001")
    phone.create_note("Phone thought", "written on the bus")

    result = join_vault(phone, desktop.vault_id, folder, replace=True)
    assert result == {"removed": 12, "renumbered": 0}
    _round(phone, folder, "phone001")
    _round(desktop, folder, "desk0001")
    assert _titles(phone) == ["Desktop idea", "Desktop twin"]
    assert _titles(desktop) == ["Desktop idea", "Desktop twin"]


@pytest.mark.parametrize("claimed", [True, False])  # False: the first vault synced before claims
def test_two_vaults_on_one_machine_keep_a_log_each(devices, claimed):
    from zettelapp import settings

    desktop, phone, folder = devices
    sync_folder(desktop, folder)  # this machine's own identity, as every vault uses
    if not claimed:
        settings.put(settings.SYNC_CLAIMS, "")
    join_vault(phone, desktop.vault_id, folder)
    assert sync_folder(phone, folder)["imported"] == 2
    assert own_log_name(phone) != own_log_name(desktop)
    phone.create_note("Second vault's idea", "")
    sync_folder(phone, folder)
    assert sync_folder(desktop, folder)["imported"] == 1
    assert "Second vault's idea" in _titles(desktop)
