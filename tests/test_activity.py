"""Undoing a batch, sync conflicts, and the Activity page (docs/change-journal.md)."""

import shutil
import time

import pytest

from zettelapp.core.storage import Vault
from zettelapp.core.sync import sync_folder


@pytest.fixture
def vault(tmp_path):
    v = Vault.open(tmp_path / "v")
    yield v
    v.close()


# --- undoing a batch --------------------------------------------------------------------


def test_undoing_an_agents_session(vault):
    mine = vault.create_note("Mine", "my text")
    other = vault.create_note("Other", "")
    with vault.acting("mcp", via="Claude Desktop"):
        made = vault.create_note("By the agent", "")
        edited = vault.get_note(mine.id)
        edited.body = "rewritten by the agent"
        vault.save_note(edited)
        vault.add_link(mine.id, other.id, "supports")
        batch = vault.batch
    assert vault.revert_batch(batch) == 3
    assert vault.get_note(made.id).deleted  # to the trash, not gone
    assert vault.get_note(mine.id).body == "my text"
    assert not vault.links_from(mine.id)
    assert {c.status for c in vault.changes(batch=batch)} == {"reverted"}
    undo = vault.changes(limit=1)[0]
    assert undo.actor == "user" and undo.batch != batch  # the undo is the user's own change
    assert vault.revert_batch(batch) == 0  # nothing left to undo


def test_an_undone_change_stays_a_version(vault):
    note = vault.create_note("Idea", "v1")
    with vault.acting("import", via="x"):
        n = vault.get_note(note.id)
        n.body = "v2"
        vault.save_note(n)
        batch = vault.batch
    vault.revert_batch(batch)
    assert [s["body"] for _c, s in vault.note_versions(note.id)] == ["v1", "v2", "v1"]


# --- sync conflicts ---------------------------------------------------------------------


@pytest.fixture
def twins(tmp_path):
    a = Vault.open(tmp_path / "a")
    a.create_note("Seed", "original")
    a.close()
    shutil.copytree(tmp_path / "a", tmp_path / "b")
    a, b = Vault.open(tmp_path / "a"), Vault.open(tmp_path / "b")
    folder = tmp_path / "folder"
    sync_folder(a, folder, device="devA")
    sync_folder(b, folder, device="devB")
    sync_folder(a, folder, device="devA")
    yield a, b, folder
    a.close()
    b.close()


def _edit(vault, note_id, body):
    note = vault.get_note(note_id)
    note.body = body
    vault.save_note(note)


def test_identical_copies_and_edits_built_on_each_other_are_no_conflict(twins):
    a, b, folder = twins
    assert not a.conflicts() and not b.conflicts()  # two copies of one vault met
    note_id = a.all_notes()[0].id
    time.sleep(1.1)
    _edit(a, note_id, "A's edit")
    sync_folder(a, folder, device="devA")
    sync_folder(b, folder, device="devB")
    time.sleep(1.1)
    _edit(b, note_id, "B builds on A's edit")
    sync_folder(b, folder, device="devB")
    result = sync_folder(a, folder, device="devA")
    assert result["conflicts"] == 0 and not a.conflicts()
    assert a.get_note(note_id).body == "B builds on A's edit"


def test_edits_made_alongside_each_other_are_flagged_and_can_be_settled(twins):
    a, b, folder = twins
    note_id = a.all_notes()[0].id
    time.sleep(1.1)
    _edit(a, note_id, "A's edit")
    sync_folder(a, folder, device="devA")
    time.sleep(1.1)
    _edit(b, note_id, "B's later edit, made without seeing A's")
    sync_folder(b, folder, device="devB")
    result = sync_folder(a, folder, device="devA")
    assert result["conflicts"] == 1
    (conflict,) = a.conflicts()
    assert conflict.before["body"] == "A's edit" and conflict.actor == "sync"
    assert a.get_note(note_id).body.startswith("B's later edit")  # the later edit won

    a.resolve_conflict(conflict.id, keep_mine=True)
    assert a.get_note(note_id).body == "A's edit" and not a.conflicts()
    sync_folder(a, folder, device="devA")
    sync_folder(b, folder, device="devB")
    assert b.get_note(note_id).body == "A's edit"  # mine went everywhere


def test_keeping_theirs_only_clears_the_flag(twins):
    a, b, folder = twins
    note_id = a.all_notes()[0].id
    time.sleep(1.1)
    _edit(a, note_id, "A's edit")
    sync_folder(a, folder, device="devA")
    time.sleep(1.1)
    _edit(b, note_id, "B's edit")
    sync_folder(b, folder, device="devB")
    sync_folder(a, folder, device="devA")
    a.resolve_conflict(a.conflicts()[0].id, keep_mine=False)
    assert a.get_note(note_id).body == "B's edit" and not a.conflicts()
