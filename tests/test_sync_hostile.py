"""What another device puts in the synced folder is checked before it is used: one bad entry or
picture never stops a round, the vault from opening, or the entries after it."""

import json

import pytest

from tests.conftest import tiny_png
from zettelapp.core.models import local_time
from zettelapp.core.security import is_valid_asset_name, is_valid_note_id
from zettelapp.core.storage import Vault
from zettelapp.core.sync import SYNC_DIR, sync_folder
from zettelapp.core.sync_join import folder_vaults, join_vault

GOOD_ID = "20260101120000"


def _state(note_id: str = GOOD_ID, **fields) -> dict:
    stamp = "2026-01-01T12:00:00+00:00"
    return {"id": note_id, "title": "Good", "created": stamp, "modified": stamp, **fields}


def _entry(stamp: str = '[1767268800000, 0, "peer"]', **fields) -> str:
    return f'{{"stamp": {stamp}, "base": null, "note": {json.dumps(_state(**fields))}}}'


BAD_LINES = {
    "a time without end": _entry('[1e999, 0, "peer"]'),
    "not a number": _entry('[NaN, 0, "peer"]'),
    "a negative time": _entry('[-5, 0, "peer"]'),
    "a counter too long to write": _entry(f'[1, {"9" * 4000}, "peer"]'),
    "true as a time": _entry('[true, 0, "peer"]'),
    "no device": _entry('[1767268800000, 0, ""]'),
    "a device that can't be stored": _entry('[1767268800000, 0, "\\ud800"]'),
    "a stamp that is text": _entry('"now"'),
    "nesting without end": "[" * 200_000,
    "a nested mind map": _entry().replace(
        '"title"', '"mindmap": ' + '{"a":' * 5000 + "1" + "}" * 5000 + ', "title"'
    ),
    "a note id with a line break": _entry(note_id=GOOD_ID + "\n"),
    "a note that is a list": '{"stamp": [1, 0, "peer"], "note": []}',
    "a list": "[]",
    "not JSON": "{",
}


def _write_log(folder, vault_id: str, *lines: str) -> None:
    path = folder / SYNC_DIR / f"{vault_id}-peer0000.zsync"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")


@pytest.fixture
def vault(tmp_path):
    vault = Vault.open(tmp_path / "vault")
    yield vault
    vault.close()


@pytest.mark.parametrize("bad", BAD_LINES)
def test_a_bad_entry_is_skipped_and_the_rest_arrive(vault, tmp_path, bad):
    folder = tmp_path / "folder"
    _write_log(folder, vault.vault_id, BAD_LINES[bad], _entry())
    assert sync_folder(vault, folder, device="me")["imported"] == 1
    assert vault.get_note(GOOD_ID).title == "Good"
    assert sync_folder(vault, folder, device="me")["imported"] == 0  # and the next round runs


def test_a_vault_can_join_one_whose_log_holds_bad_entries(vault, tmp_path):
    folder = tmp_path / "folder"
    _write_log(folder, "abc123", *BAD_LINES.values(), _entry())
    assert folder_vaults(folder)["abc123"]["devices"] == 1
    join_vault(vault, "abc123", folder)
    assert vault.vault_id == "abc123"


@pytest.mark.parametrize("bad", ["yesterday", "9999-12-31T23:59:59+00:00", "", 5])
def test_a_note_never_keeps_a_date_this_computer_cannot_show(vault, tmp_path, bad):
    folder = tmp_path / "folder"
    _write_log(folder, vault.vault_id, _entry(created=bad, modified=bad, alarm=bad))
    sync_folder(vault, folder, device="me")
    note = vault.get_note(GOOD_ID)
    for value in (note.created, note.modified):
        assert local_time(value) is not None or value == bad  # Linux can show the year 9999
    assert note.alarm == "" or local_time(note.alarm) is not None


def test_dates_already_in_a_vault_never_stop_the_app(vault):
    pytest.importorskip("PySide6")
    from datetime import date

    from zettelapp.core.export import _fmt_date
    from zettelapp.ui.editor import friendly_time
    from zettelapp.ui.history_dialog import when
    from zettelapp.ui.note_list import _short_date

    for bad in ("nonsense", "9999-12-31T23:59:59+00:00", "0001-01-01T00:00:00+14:00"):
        assert all(isinstance(show(bad), str) for show in (_fmt_date, friendly_time, when))
        assert isinstance(_short_date(bad, date(2026, 1, 1)), str)


def test_a_picture_must_be_what_its_name_says(vault, tmp_path):
    folder = tmp_path / "folder"
    other = Vault.open(tmp_path / "other")
    real = other.add_image(tiny_png((1, 2, 3)))
    swapped = other.add_image(tiny_png((4, 5, 6)))
    shared = folder / SYNC_DIR / "assets"
    shared.mkdir(parents=True)
    (shared / real).write_bytes((other.assets_dir / real).read_bytes())
    (shared / swapped).write_bytes(b"MZ not a picture at all")
    vault.create_note("Pictures", f"![](asset:{real}) ![](asset:{swapped})")

    assert sync_folder(vault, folder, device="me", pictures=True)["pictures_received"] == 1
    assert vault.asset_path(real) is not None and vault.asset_path(swapped) is None

    # A device that has the picture puts the broken copy right, and then it comes in.
    other._set_meta("vault_id", vault.vault_id)
    other.conn.commit()
    other.create_note("Has it", f"![](asset:{swapped})")
    assert sync_folder(other, folder, device="other", pictures=True)["pictures_sent"] == 1
    assert sync_folder(vault, folder, device="me", pictures=True)["pictures_received"] == 1
    assert vault.asset_path(swapped) is not None
    other.close()


def test_names_are_matched_to_their_end():
    assert is_valid_note_id(GOOD_ID) and is_valid_note_id(GOOD_ID + "-12")
    assert not is_valid_note_id(GOOD_ID + "\n") and not is_valid_note_id("٠" * 14)
    assert is_valid_asset_name("0" * 20 + ".png")
    assert not is_valid_asset_name("0" * 20 + ".png\n")
