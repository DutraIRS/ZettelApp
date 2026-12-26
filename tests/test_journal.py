"""The change journal: every change to notes and links is recorded, with who made it and
what was there before (docs/change-journal.md)."""

import inspect
import json
import sqlite3
import time
from datetime import UTC, datetime, timedelta

import pytest

from zettelapp.core import storage
from zettelapp.core.models import LinkType, new_mindmap_node
from zettelapp.core.storage import Vault, link_key


@pytest.fixture
def vault(tmp_path):
    v = Vault.open(tmp_path / "v")
    yield v
    v.close()


def _rows(vault) -> int:
    return vault.conn.execute("SELECT COUNT(*) FROM changes").fetchone()[0]


def _notes_and_links(vault) -> tuple:
    """The content the journal answers for (modified times and alarm bookkeeping aside)."""
    notes = vault.conn.execute(
        "SELECT id, title, body, url, image, mindmap, deleted, alarm FROM notes ORDER BY id"
    ).fetchall()
    tags = vault.conn.execute("SELECT * FROM tags ORDER BY note_id, tag").fetchall()
    links = vault.conn.execute(
        "SELECT src, dst, type, origin FROM links ORDER BY src, dst, type"
    ).fetchall()
    return [tuple(r) for r in notes], [tuple(r) for r in tags], [tuple(r) for r in links]


# --- no write path skips the journal ----------------------------------------------------


def _setup(vault):
    a = vault.create_note("Alpha", "first")
    b = vault.create_note("Beta", "second")
    vault.add_link(a.id, b.id, "related")
    vault.save_link_type(LinkType("echoes", "echoes", "echoed by", "#888888"))
    vault.add_link(b.id, a.id, "echoes")
    vault.end_editing_session()
    return a, b


def _edit(vault, a, b):
    note = vault.get_note(a.id)
    note.body = "first, edited"
    vault.save_note(note)


def _sync(vault, a, b):
    note = vault.get_note(a.id)
    note.body = "from another device"
    vault.apply_sync_note(note, tags=[], manual=[])


def _purge(vault, a, b):
    vault.trash_note(a.id)
    vault.purge_note(a.id)


def _empty_trash(vault, a, b):
    vault.trash_note(b.id)
    vault.empty_trash()


def _restore(vault, a, b):
    vault.restore_note(a.id)


def _restore_version(vault, a, b):
    vault.restore_version(a.id, vault.note_versions(a.id)[-1][0].id)  # back to as created


def _propose_note(vault, a=None, b=None) -> int:
    return vault.propose("note.create", vault.new_note_id(), {"title": "Proposed", "body": ""})


def _import_one(vault, a, b):
    with vault.acting("import", via="notes.zip"):
        vault.create_note("Imported", "")


def _conflict(vault, a, b):
    note = vault.get_note(a.id)
    note.body = "theirs"
    vault.apply_sync_note(note, tags=[], manual=[], conflict=True)


def _mindmap(vault, a, b):
    root = new_mindmap_node("Root")
    root["children"].append(new_mindmap_node("Child"))
    vault.notes_from_mindmap(root)


def _half_renamed(vault, a, b):
    """Beta links to Alpha, whose new title was saved while still being typed."""
    note = vault.get_note(b.id)
    note.body = "see [[Alpha]]"
    vault.save_note(note)
    note = vault.get_note(a.id)
    note.title = "Omega"
    vault.save_note(note, follow_rename=False)
    vault.end_editing_session()


# Every public Vault method that changes notes or links, and how to make it do so.
JOURNALED = {
    "create_note": lambda v, a, b: v.create_note("Gamma", "third"),
    "save_note": _edit,
    "follow_rename": lambda v, a, b: v.follow_rename(a.id, "Alpha"),
    "apply_sync_note": _sync,
    "duplicate_note": lambda v, a, b: v.duplicate_note(a.id, "Alpha copy"),
    "trash_note": lambda v, a, b: v.trash_note(a.id),
    "restore_note": _restore,
    "purge_note": _purge,
    "empty_trash": _empty_trash,
    "notes_from_mindmap": _mindmap,
    "restore_version": _restore_version,
    "approve_change": lambda v, a, b: v.approve_change(v.pending_changes()[0].id),
    "revert_batch": lambda v, a, b: v.revert_batch(v.changes()[0].batch),
    "resolve_conflict": lambda v, a, b: v.resolve_conflict(v.conflicts()[0].id, keep_mine=True),
    "add_link": lambda v, a, b: v.add_link(a.id, b.id, "cites"),
    "remove_link": lambda v, a, b: v.remove_link(a.id, b.id),
    "change_link_type": lambda v, a, b: v.change_link_type(a.id, b.id, "related", "cites"),
    "reverse_link": lambda v, a, b: v.reverse_link(a.id, b.id, "related"),
    "delete_link_type": lambda v, a, b: v.delete_link_type("echoes"),
}

# What a scenario needs in place first (outside the change it is measured on).
PREPARE = {
    "follow_rename": _half_renamed,
    "restore_note": lambda v, a, b: v.trash_note(a.id),
    "restore_version": _edit,
    "approve_change": _propose_note,
    "revert_batch": _import_one,
    "resolve_conflict": _conflict,
}

# Every other public method, and a call for those that write: they must leave notes and links
# alone (cards, reviews, the ontology, link type styles and assets aren't journaled). A link type's
# names do decide which type the links written in the text are of: those follow the text, as
# they do when a note is saved, without a row of their own (tests/test_type_names.py).
NOT_JOURNALED = {
    "discard_if_empty": None,  # an empty note goes without a trace
    "save_card": None,
    "delete_card": None,
    "set_anki_note_id": None,
    "save_review": None,
    "record_feedback": lambda v, a, b: v.record_feedback(a.id, b.id, 1),
    "reset_feedback": lambda v, a, b: v.reset_feedback(),
    "add_tag_relationship": lambda v, a, b: v.add_tag_relationship("x", "y", "parent"),
    "remove_tag_relationship": lambda v, a, b: v.remove_tag_relationship("x", "y", "parent"),
    "save_link_type": lambda v, a, b: v.save_link_type(
        LinkType("echoes", "repeats", "repeated by", "#123456")
    ),
    "mark_alarm_fired": lambda v, a, b: v.mark_alarm_fired(a.id),
    "add_image": None,
    "add_image_file": None,
    "take_in_image": None,
    "rebuild_search_index": lambda v, a, b: v.rebuild_search_index(),
    "backup": None,
    "prune_history": lambda v, a, b: v.prune_history(),
    "clear_history": lambda v, a, b: v.clear_history(),
    "end_editing_session": lambda v, a, b: v.end_editing_session(),
    "propose": _propose_note,
    "update_proposal": lambda v, a, b: v.update_proposal(_propose_note(v), {"title": "Edited"}),
    "reject_change": lambda v, a, b: v.reject_change(_propose_note(v), "no"),
    "acting": None,
    "transaction": None,
    "close": None,
    "open": None,
    "is_vault": None,
    "last_backup_date": None,
    "new_note_id": None,
    "bulk_writes": None,
}
READERS = {
    "all_links", "all_notes", "all_tag_names", "all_tags", "asset_path", "card_counts", "cards_for",
    "cards_for_notes", "change", "changes", "conflicts", "count_links", "count_notes", "due_alarms",
    "due_cards", "feedback", "get_meta", "get_note", "labels", "link_choices", "link_text",
    "implied_between", "implied_links", "link_type_map", "link_types", "links_from",
    "links_to", "live_mindmap", "manual_tags", "mindmap_from_links", "neighbors", "note_exists",
    "note_versions",
    "notes_by_ids", "notes_by_tag", "notes_with_tags", "pending_alarm_count", "pending_alarms",
    "pending_changes", "pending_count",
    "pending_note", "relations", "resolve_title", "review_state", "search", "tag_filter_counts",
    "tag_graph",
    "tag_relationships", "titles", "unknown_link_types",
}  # fmt: skip


def test_every_public_vault_method_is_classified():
    """A new method that writes must be added to JOURNALED (and hooked) or NOT_JOURNALED."""
    public = {
        name
        for name, member in inspect.getmembers(Vault)
        if not name.startswith("_") and callable(member)
    }
    unclassified = public - set(JOURNALED) - set(NOT_JOURNALED) - READERS
    assert not unclassified


@pytest.mark.parametrize("name", sorted(JOURNALED))
def test_changing_notes_or_links_leaves_a_journal_row(vault, name):
    a, b = _setup(vault)
    if name in PREPARE:
        PREPARE[name](vault, a, b)
    before, rows = _notes_and_links(vault), _rows(vault)
    JOURNALED[name](vault, a, b)
    assert _notes_and_links(vault) != before, "the scenario must change something"
    assert _rows(vault) > rows or name in ("purge_note", "empty_trash")
    if name in ("purge_note", "empty_trash"):  # their history goes; a purge row stays
        assert vault.conn.execute(
            "SELECT COUNT(*) FROM changes WHERE action = 'note.purge'"
        ).fetchone()[0]


@pytest.mark.parametrize("name", sorted(n for n, f in NOT_JOURNALED.items() if f))
def test_what_isnt_journaled_never_touches_notes_or_links(vault, name):
    a, b = _setup(vault)
    before = _notes_and_links(vault)
    NOT_JOURNALED[name](vault, a, b)
    assert _notes_and_links(vault) == before


# --- what a row holds -------------------------------------------------------------------


def test_a_creation_and_the_typing_after_it_are_one_row(vault):
    note = vault.create_note("Idea", "")
    for text in ("a", "ab", "abc"):
        note.body = text
        vault.save_note(note)
    (row,) = vault.changes(note.id)
    assert row.action == "note.create" and row.before is None and row.actor == "user"


def test_an_editing_session_keeps_the_state_from_before_it(vault):
    note = vault.create_note("Idea", "v1")
    vault.end_editing_session()  # the user opened another note, then came back
    for text in ("v2", "v3"):
        note.body = text
        vault.save_note(note)
    edit, create = vault.changes(note.id)
    assert edit.action == "note.edit" and edit.before["body"] == "v1"
    assert create.action == "note.create"


def test_a_session_closes_after_a_pause_or_when_another_note_opens(vault):
    note = vault.create_note("Idea", "v1")
    vault.end_editing_session()
    note.body = "v2"
    vault.save_note(note)
    long_ago = (datetime.now(UTC) - timedelta(minutes=storage.SESSION_MINUTES + 1)).isoformat()
    vault.conn.execute("UPDATE changes SET updated = ?", (long_ago,))
    vault.conn.commit()
    note.body = "v3"
    vault.save_note(note)  # after the pause: a row of its own
    vault.end_editing_session()
    note.body = "v4"
    vault.save_note(note)  # after opening another note: another one
    assert [c.before["body"] for c in vault.changes(note.id)[:3]] == ["v3", "v2", "v1"]


def test_saving_what_is_already_there_leaves_no_row(vault):
    note = vault.create_note("Idea", "same")
    vault.end_editing_session()
    rows = _rows(vault)
    vault.save_note(vault.get_note(note.id))
    assert _rows(vault) == rows


def test_trash_restore_and_purge(vault):
    note = vault.create_note("Idea", "text")
    vault.trash_note(note.id)
    vault.trash_note(note.id)  # already in the trash: nothing more to say
    vault.restore_note(note.id)
    assert [c.action for c in vault.changes(note.id)] == [
        "note.restore",
        "note.trash",
        "note.create",
    ]
    vault.purge_note(note.id)
    (row,) = vault.changes(note.id)
    assert row.action == "note.purge" and row.before is None  # nothing of the text is kept


def test_a_rename_journals_the_notes_whose_text_it_rewrote(vault):
    target = vault.create_note("Seed", "")
    other = vault.create_note("Other", "see [[Seed]]")
    vault.end_editing_session()
    renamed = vault.get_note(target.id)
    renamed.title = "Sprout"
    vault.save_note(renamed)
    (rewrite, *_rest) = vault.changes(other.id)
    assert rewrite.action == "note.edit" and rewrite.before["body"] == "see [[Seed]]"
    assert vault.get_note(other.id).body == "see [[Sprout]]"


def test_link_rows_hold_the_link_before_and_after(vault):
    a = vault.create_note("A", "")
    b = vault.create_note("B", "")
    vault.add_link(a.id, b.id, "related")
    vault.reverse_link(a.id, b.id, "related")
    vault.remove_link(b.id, a.id)
    removed, reversed_, added = vault.changes(a.id)[:3]
    assert added.action == "link.add" and added.target == link_key(a.id, b.id, "related")
    assert added.before is None and added.after["src"] == a.id
    assert reversed_.action == "link.reverse" and reversed_.after["src"] == b.id
    assert removed.action == "link.remove" and removed.after is None
    assert removed.before == {"src": b.id, "dst": a.id, "type": "related", "origin": "manual"}


def test_links_written_in_the_text_follow_the_note_and_need_no_rows(vault):
    vault.create_note("A", "")
    b = vault.create_note("B", "see [[A]]")
    assert vault.all_links()  # the text made a link
    assert all(c.action.startswith("note.") for c in vault.changes())
    assert vault.changes(b.id)[0].action == "note.create"


def test_snapshots_hold_everything_needed_to_put_a_note_back(vault):
    note = vault.create_note(
        "Idea", "#inline text", tags=["by-hand"], url="https://example.org/page"
    )
    note.mindmap = new_mindmap_node("Map")
    vault.save_note(note)
    vault.end_editing_session()
    note.body = "changed"
    vault.save_note(note)
    before = vault.changes(note.id)[0].before
    assert before["body"] == "#inline text" and before["url"] == "https://example.org/page"
    assert before["tags"] == ["by-hand", "inline"] and before["manual"] == ["by-hand"]
    assert json.loads(before["mindmap"])["text"] == "Map"


# --- who made the change ----------------------------------------------------------------


def test_acting_names_the_actor_and_starts_a_batch(vault):
    vault.create_note("Mine", "")
    with vault.acting("import", via="notes.zip"):
        vault.create_note("Imported", "")
        vault.create_note("Imported too", "")
    vault.create_note("Mine again", "")
    rows = vault.changes()
    assert [(c.actor, c.via) for c in rows] == [
        ("user", ""),
        ("import", "notes.zip"),
        ("import", "notes.zip"),
        ("user", ""),
    ]
    assert rows[1].batch == rows[2].batch
    # what the user does directly is a batch per operation, never the import's
    assert len({rows[0].batch, rows[1].batch, rows[3].batch}) == 3


def test_an_edit_by_someone_else_never_folds_into_the_users_session(vault):
    note = vault.create_note("Idea", "v1")
    with vault.acting("mcp", via="Claude Desktop"):
        n = vault.get_note(note.id)
        n.body = "v2"
        vault.save_note(n)
    n = vault.get_note(note.id)
    n.body = "v3"
    vault.save_note(n)
    assert [c.actor for c in vault.changes(note.id)] == ["user", "mcp", "user"]


def test_mcp_changes_carry_the_clients_name(vault):
    from zettelapp.mcp_server import ZettelMcpServer

    server = ZettelMcpServer(
        vault, allow_writes=True, writes_enabled=lambda: True, switched_on=lambda: True
    )
    server.handle(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-11-25", "clientInfo": {"name": "Claude\x00 Code"}},
        }
    )
    server.handle(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "create_note", "arguments": {"title": "From an agent"}},
        }
    )
    (row,) = vault.changes()
    assert (row.actor, row.via, row.action) == ("mcp", "Claude Code", "note.create")


def test_sync_rows_name_the_device_and_keep_what_they_replaced(tmp_path):
    import shutil

    from zettelapp.core.sync import sync_folder

    a = Vault.open(tmp_path / "a")
    note = a.create_note("Seed", "original")
    a.close()
    shutil.copytree(tmp_path / "a", tmp_path / "b")
    a, b = Vault.open(tmp_path / "a"), Vault.open(tmp_path / "b")
    folder = tmp_path / "folder"
    sync_folder(a, folder, device="devA")
    sync_folder(b, folder, device="devB")
    time.sleep(1.1)
    edited = a.get_note(note.id)
    edited.body = "edited on A"
    a.save_note(edited)
    sync_folder(a, folder, device="devA")
    sync_folder(b, folder, device="devB")
    row = b.changes(note.id)[0]
    assert (row.actor, row.via, row.action) == ("sync", "devA", "note.edit")
    assert row.before["body"] == "original"
    a.close()
    b.close()


def test_imports_are_one_batch_named_after_the_file(vault, tmp_path):
    from zettelapp.core.importer import import_path

    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "One.md").write_text("one", encoding="utf-8")
    (tmp_path / "notes" / "Two.md").write_text("two", encoding="utf-8")
    import_path(vault, tmp_path / "notes")
    rows = [c for c in vault.changes() if c.action == "note.create"]
    assert len(rows) == 2 and {c.actor for c in rows} == {"import"}
    assert {c.via for c in rows} == {"notes"} and len({c.batch for c in rows}) == 1


# --- retention --------------------------------------------------------------------------


def _row(vault, at: datetime, target: str = "20260101000000", actor: str = "user", n=0):
    vault.conn.execute(
        "INSERT INTO changes (at, updated, actor, batch, action, target, before)"
        " VALUES (?, ?, ?, 'b', 'note.edit', ?, ?)",
        (at.isoformat(), at.isoformat(), actor, target, storage._pack({"body": str(n)})),
    )


def test_old_history_thins_to_the_first_version_of_each_day_then_week(vault):
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    day = now - timedelta(days=40)  # past the keep-everything window
    for n, hours in enumerate((1, 2, 3)):
        _row(vault, day + timedelta(hours=hours), n=n)
    _row(vault, day + timedelta(days=1), n=3)  # the next day: stays
    _row(vault, day + timedelta(days=1, hours=1), actor="mcp", n=4)  # someone else: stays
    old = datetime(2025, 6, 2, tzinfo=UTC)  # a Monday, past a year: weekly
    for n, days in enumerate((0, 2, 4), start=5):
        _row(vault, old + timedelta(days=days), n=n)
    for n, hours in enumerate((1, 2), start=8):  # recent: every version stays
        _row(vault, now - timedelta(hours=hours), n=n)
    vault.conn.commit()

    assert vault.prune_history(now) == 4
    kept = sorted(int(c.before["body"]) for c in vault.changes())
    assert kept == [0, 3, 4, 5, 8, 9]


def test_thinning_never_merges_across_a_trash_or_another_note(vault):
    now = datetime(2026, 12, 5, tzinfo=UTC)
    day = now - timedelta(days=40)
    _row(vault, day, n=0)
    vault.conn.execute(
        "INSERT INTO changes (at, updated, actor, batch, action, target)"
        " VALUES (?, ?, 'user', 'b', 'note.trash', '20260101000000')",
        ((day + timedelta(hours=1)).isoformat(),) * 2,
    )
    _row(vault, day + timedelta(hours=2), n=1)
    _row(vault, day + timedelta(hours=3), target="20260101000001", n=2)
    vault.conn.commit()
    assert vault.prune_history(now) == 0


def test_clear_history(vault):
    vault.create_note("Idea", "")
    vault.clear_history()
    assert vault.changes() == []


# --- schema -----------------------------------------------------------------------------


def test_a_schema_7_vault_gains_the_journal(tmp_path):
    v = Vault.open(tmp_path / "v")
    v.conn.execute("DROP TABLE changes")
    v.conn.execute("UPDATE meta SET value = '7' WHERE key = 'schema_version'")
    v.conn.commit()
    v.close()
    v = Vault.open(tmp_path / "v")
    assert v.get_meta("schema_version") == str(storage.SCHEMA_VERSION) == "8"
    v.create_note("After the upgrade", "")
    assert len(v.changes()) == 1
    v.close()
    ro = Vault.open(tmp_path / "v", readonly=True)
    assert len(ro.changes()) == 1
    ro.close()


def test_a_journal_row_is_part_of_the_changes_transaction(vault):
    with pytest.raises(sqlite3.IntegrityError), vault.transaction():
        vault.create_note("Doomed", "")
        vault.conn.execute("INSERT INTO notes (id) VALUES (NULL)")  # fails the whole thing
    assert vault.changes() == [] and vault.all_notes() == []
