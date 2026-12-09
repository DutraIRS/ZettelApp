"""Undoing a batch, sync conflicts, and the Activity page (docs/change-journal.md)."""

# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)

import shutil
import time

import pytest

from tests.test_ui_smoke import window  # noqa: F401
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


def test_undoing_one_of_your_own_changes_leaves_the_rest(vault):
    """Everything done by hand since the vault opened used to be one batch: undoing one row
    took back the whole session."""
    first = vault.create_note("First", "kept")
    second = vault.create_note("Second", "")
    vault.end_editing_session()  # the note is opened later
    note = vault.get_note(second.id)
    note.body = "typed"
    vault.save_note(note)
    note.body = "typed more"  # the same editing session: one row
    vault.save_note(note)
    with vault.transaction():  # one operation (as trashing several notes at once): one batch
        vault.trash_note(first.id)
        vault.trash_note(second.id)
    trashed = vault.changes(limit=1)[0].batch
    assert len(vault.changes(batch=trashed)) == 2

    assert vault.revert_batch(trashed) == 2
    assert not vault.get_note(first.id).deleted and not vault.get_note(second.id).deleted
    typing = next(c for c in vault.changes() if c.action == "note.edit" and c.status == "applied")
    assert vault.revert_batch(typing.batch) == 1
    assert vault.get_note(second.id).body == ""
    assert vault.get_note(first.id).body == "kept"  # its creation is a batch of its own


def test_the_history_says_rename_restore_and_undo(vault):
    """Renaming, restoring a version and undoing all read “Edited «X»”."""
    from zettelapp.core.activity import describe

    def said(change):
        titles = vault.titles(include_trashed=True)
        return describe(change, titles.get, lambda t: t)

    note = vault.create_note("Old name", "text")
    vault.end_editing_session()
    note.title = "New name"
    vault.save_note(note)
    renamed = vault.changes(limit=1)[0]
    assert said(renamed) == "Renamed «Old name» to «New name»"

    first = next(c for c in vault.changes(target=note.id) if c.action == "note.create")
    vault.restore_version(note.id, first.id)
    assert said(vault.changes(limit=1)[0]) == "Restored an earlier version of «Old name»"

    vault.end_editing_session()
    note = vault.get_note(note.id)
    note.body = "more"
    vault.save_note(note)
    vault.revert_batch(vault.changes(limit=1)[0].batch)
    assert said(vault.changes(limit=1)[0]) == "Undid a change to «Old name»"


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


# --- the Activity page ------------------------------------------------------------------


def _propose(vault, title, link_to=None):
    with vault.acting("mcp", via="Claude Desktop", new_batch=False):
        note_id = vault.new_note_id()
        change = vault.propose("note.create", note_id, {"title": title, "body": "", "tags": []})
        if link_to:
            after = {"src": note_id, "dst": link_to, "type": "related"}
            vault.propose("link.add", f"{note_id}>{link_to}:related", after)
    return note_id, change


def test_approving_from_the_activity_page(window):
    vault = window.vault
    target = vault.create_note("Target", "")
    new_id, _change = _propose(vault, "Proposed", link_to=target.id)
    window.vault_changed_elsewhere()
    assert window.activity_badge.isVisibleTo(window)
    assert "2" in window.activity_badge.text()

    window.show_changes_to_approve()
    page = window.activity
    assert page.tabs.currentIndex() == 0 and len(page._ticked()) == 2
    page._approve()
    assert vault.get_note(new_id).title == "Proposed"
    assert vault.links_from(new_id)[0].dst == target.id
    assert not window.activity_badge.isVisibleTo(window)
    assert page.pending_empty.isVisibleTo(page)


def test_rejecting_with_a_reason(window, monkeypatch):
    from PySide6.QtWidgets import QLineEdit

    from zettelapp.ui import activity_page

    vault = window.vault
    _new_id, change = _propose(vault, "Too vague")
    window.show_changes_to_approve()

    def answer(dialog):
        dialog.findChild(QLineEdit).setText("Say more.")
        return 1

    monkeypatch.setattr(activity_page, "run_dialog", answer)
    window.activity._reject()
    rejected = vault.change(change)
    assert rejected.status == "rejected" and rejected.reason == "Say more."
    assert vault.pending_count() == 0


def test_editing_a_proposal_before_approving(window, monkeypatch):
    from PySide6.QtWidgets import QLineEdit

    from zettelapp.ui import activity_page

    vault = window.vault
    new_id, _change = _propose(vault, "Draft title")
    window.show_changes_to_approve()

    def answer(dialog):
        title, tags = dialog.findChildren(QLineEdit)[:2]
        title.setText("Better title")
        tags.setText("One two")
        return 1

    monkeypatch.setattr(activity_page, "run_dialog", answer)
    window.activity._edit_pending()
    window.activity._approve()
    note = vault.get_note(new_id)
    assert note.title == "Better title" and note.tags == ["one", "two"]


def test_history_tab_lists_and_undoes_a_batch(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    vault = window.vault
    with vault.acting("import", via="notes.zip"):
        imported = vault.create_note("Imported", "")
    page = window.activity
    window.choose_page(window.pages.indexOf(page))
    tree = page.history_tree
    assert tree.topLevelItemCount() >= 1
    assert "Imported" in tree.topLevelItem(0).text(2)
    page.history_filter.setCurrentIndex(4)  # imports only
    assert all("notes.zip" in tree.topLevelItem(i).text(1) for i in range(tree.topLevelItemCount()))
    tree.setCurrentItem(tree.topLevelItem(0))
    assert page.undo_button.isEnabled()
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    page._undo_batch()
    assert vault.get_note(imported.id).deleted
    page._copy_history()
    from PySide6.QtGui import QGuiApplication

    assert "Imported" in QGuiApplication.clipboard().text()


def test_conflicts_tab_keeps_mine(window):
    vault = window.vault
    note = vault.create_note("Shared", "mine")
    theirs = vault.get_note(note.id)
    theirs.body = "theirs"
    with vault.acting("sync", via="devB"):
        vault.apply_sync_note(theirs, tags=[], manual=[], conflict=True)
    page = window.activity
    window.choose_page(window.pages.indexOf(page))
    assert page.conflict_list.count() == 1
    assert "[-mine-]" in page.conflict_view.toPlainText()
    page._resolve(True)
    assert vault.get_note(note.id).body == "mine"
    assert page.conflict_list.count() == 0


def test_the_review_option_follows_the_write_option_and_is_saved(window):
    from zettelapp import settings
    from zettelapp.ui.settings_dialog import OptionsDialog

    assert settings.get(settings.MCP_REVIEW_WRITES)  # on by default
    options = OptionsDialog(window, "MCP server")
    assert options.mcp_review.isChecked() and not options.mcp_review.isEnabled()
    options.mcp_writes.setChecked(True)
    assert options.mcp_review.isEnabled()
    options.mcp_review.setChecked(False)
    assert options.apply()
    options.close()
    assert settings.get(settings.MCP_ALLOW_WRITES) and not settings.get(settings.MCP_REVIEW_WRITES)
