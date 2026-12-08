"""Renaming a note writes the new title through to [[references]] in other notes,
and adding the same link twice achieves nothing unless Options allows it."""

import pytest

from zettelapp import settings
from zettelapp.core.storage import SCHEMA_VERSION, Vault


def test_rename_rewrites_wikilinks_in_other_notes(vault):
    a = vault.create_note("Alpha", "The first note")
    b = vault.create_note("Beta note", "See [[Alpha]] and discusses::[[alpha|the start]]")
    a.title = "Gamma"
    vault.save_note(a)
    body = vault.get_note(b.id).body
    assert "[[Gamma]]" in body
    assert "discusses::[[Gamma|the start]]" in body
    assert "[[Alpha]]" not in body
    # the declared link survives: [[Gamma]] still resolves to the same note
    assert (b.id, a.id) in {(l.src, l.dst) for l in vault.links_from(b.id)}


def test_rename_keeps_anchors_and_neighbour_text(vault):
    a = vault.create_note("Alpha", "")
    b = vault.create_note("B", "x [[Alpha#part]] y and [[Other]]")
    a.title = "Delta"
    vault.save_note(a)
    assert vault.get_note(b.id).body == "x [[Delta#part]] y and [[Other]]"


def test_rename_skipped_when_the_new_title_is_taken(vault):
    a = vault.create_note("Alpha", "")
    vault.create_note("Gamma", "already here")
    b = vault.create_note("B", "ref [[Alpha]]")
    a.title = "Gamma"
    vault.save_note(a)
    assert vault.get_note(b.id).body == "ref [[Alpha]]"


def test_rename_with_unsafe_title_writes_the_id(vault):
    a = vault.create_note("Alpha", "")
    b = vault.create_note("B", "ref [[Alpha]]")
    a.title = "weird [[name]]"
    vault.save_note(a)
    assert f"ref [[{a.id}]]" == vault.get_note(b.id).body
    assert (b.id, a.id) in {(l.src, l.dst) for l in vault.links_from(b.id)}


def test_rename_leaves_tags_and_own_text_alone(vault):
    a = vault.create_note("Alpha", "self [[Alpha]] is fine")
    a.title = "Gamma"
    vault.save_note(a)
    assert "[[Alpha]]" in vault.get_note(a.id).body  # only other notes are rewritten
    assert a.tags == []


def test_a_title_still_being_typed_leaves_other_notes_alone(vault):
    a = vault.create_note("Alpha", "")
    b = vault.create_note("B", "ref [[Alpha]]")
    for typed in ("Al", "Alpha centauri"):
        a.title = typed
        vault.save_note(a, follow_rename=False)
    assert vault.get_note(b.id).body == "ref [[Alpha]]"
    assert vault.follow_rename(a.id, "Alpha")
    assert vault.get_note(b.id).body == "ref [[Alpha centauri]]"
    assert (b.id, a.id) in {(l.src, l.dst) for l in vault.links_from(b.id)}
    assert not vault.follow_rename(a.id, "Alpha")  # nothing left to rewrite


def test_a_rename_leaves_the_links_of_an_older_note_with_that_title(vault):
    older = vault.create_note("Alpha", "")
    newer = vault.create_note("Alpha", "")
    b = vault.create_note("B", "ref [[Alpha]]")
    newer.title = "Gamma"
    vault.save_note(newer)
    assert vault.get_note(b.id).body == "ref [[Alpha]]"
    assert (b.id, older.id) in {(l.src, l.dst) for l in vault.links_from(b.id)}


def test_same_link_twice_is_a_no_op(vault):
    a = vault.create_note("A", "")
    b = vault.create_note("B", "")
    assert vault.add_link(a.id, b.id, "supports")
    assert not vault.add_link(a.id, b.id, "supports")
    assert len(vault.links_from(a.id)) == 1
    # the opposite direction is a different link for a directed type
    assert vault.add_link(b.id, a.id, "supports")


def test_undirected_link_either_end_is_the_same_link(vault):
    a = vault.create_note("A", "")
    b = vault.create_note("B", "")
    undirected = next(lt.id for lt in vault.link_types() if not lt.directed)
    assert vault.add_link(a.id, b.id, undirected)
    assert not vault.add_link(b.id, a.id, undirected)
    assert len(vault.all_links()) == 1


def test_duplicate_link_allowed_by_option(vault):
    settings.put(settings.LINKS_ALLOW_DUPLICATE, True)
    try:
        a = vault.create_note("A", "")
        b = vault.create_note("B", "")
        assert vault.add_link(a.id, b.id, "supports")
        assert vault.add_link(a.id, b.id, "supports")
        assert len(vault.links_from(a.id)) == 2
    finally:
        settings.put(settings.LINKS_ALLOW_DUPLICATE, False)


def test_change_link_type_does_not_duplicate(vault):
    a = vault.create_note("A", "")
    b = vault.create_note("B", "")
    vault.add_link(a.id, b.id, "related")
    vault.add_link(a.id, b.id, "supports")
    vault.change_link_type(a.id, b.id, "related", "supports")
    links = vault.links_from(a.id)
    assert [l.type for l in links] == ["supports"]


def test_reverse_link_does_not_duplicate(vault):
    a = vault.create_note("A", "")
    b = vault.create_note("B", "")
    vault.add_link(a.id, b.id, "related")
    vault.add_link(b.id, a.id, "related")
    vault.reverse_link(a.id, b.id, "related")
    assert len(vault.links_from(b.id)) == 1
    assert vault.links_from(a.id) == []


def test_vault_from_schema_6_keeps_links(tmp_path):
    v = Vault.open(tmp_path / "v")
    a = v.create_note("A", "")
    b = v.create_note("B", "")
    v.add_link(a.id, b.id, "related")
    v._set_meta("schema_version", str(SCHEMA_VERSION - 1))  # pretend an older vault
    v.close()
    v = Vault.open(tmp_path / "v")
    assert len(v.links_from(a.id)) == 1
    v.close()


@pytest.mark.parametrize("how", ["restore", "sync"])
def test_a_note_back_from_the_trash_gets_its_links_back(vault, how):
    b = vault.create_note("Beta", "")
    a = vault.create_note("Alpha", "see [[Beta]]")
    by_id = vault.create_note("Gamma", f"see [[{b.id}|that one]]")
    vault.trash_note(b.id)
    for note in (a, by_id):
        note.body += " (edited while Beta was away)"
        vault.save_note(note)
    assert not vault.links_to(b.id)
    if how == "restore":
        vault.restore_note(b.id)
    else:  # restored on another device
        back = vault.get_note(b.id)
        back.deleted = False
        vault.apply_sync_note(back, tags=[], manual=[])
    assert sorted(l.src for l in vault.links_to(b.id)) == sorted([a.id, by_id.id])


def test_a_rename_reaches_the_notes_in_the_trash(vault):
    a = vault.create_note("Alpha", "")
    b = vault.create_note("B", "ref [[Alpha]]")
    vault.trash_note(b.id)
    a.title = "Gamma"
    vault.save_note(a)
    vault.restore_note(b.id)
    assert vault.get_note(b.id).body == "ref [[Gamma]]"
    assert [l.dst for l in vault.links_from(b.id)] == [a.id]


@pytest.mark.parametrize("title", ["C# tips", "A | B", "Notes [draft]", "long " * 50, "", "Twice"])
def test_a_link_written_for_any_title_leads_to_its_note(vault, title):
    vault.create_note("Twice")  # the older note owns the name
    note = vault.create_note(title)
    reader = vault.create_note("Reader", f"See [[{vault.link_text(note.id)}]].")
    assert [link.dst for link in vault.links_from(reader.id)] == [note.id]


def test_a_link_to_an_ordinary_title_is_just_the_title(vault):
    note = vault.create_note("  Plain title ")
    assert vault.link_text(note.id) == "Plain title"


def test_a_rename_to_a_title_too_long_for_a_link_keeps_the_links(vault):
    note = vault.create_note("Short")
    reader = vault.create_note("Reader", "See [[Short]].")
    note.title = "long " * 50
    vault.save_note(note)
    assert vault.get_note(reader.id).body == f"See [[{note.id}]]."
    assert [link.dst for link in vault.links_from(reader.id)] == [note.id]
