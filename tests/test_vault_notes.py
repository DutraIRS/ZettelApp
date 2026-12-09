"""Notes and the trash (zettelapp/core/vault/notes.py)."""

import pytest

from zettelapp.core.models import MAX_MINDMAP_DEPTH, new_mindmap_node
from zettelapp.core.security import UnsafeInputError
from zettelapp.core.storage import Vault


def test_create_and_reload(tmp_path):
    v = Vault.open(tmp_path / "v")
    n = v.create_note("Hello", "World", tags=["Greeting", " greeting ", "#Misc"], url="example.com")
    v.close()
    v = Vault.open(tmp_path / "v")
    loaded = v.get_note(n.id)
    assert loaded.title == "Hello"
    assert loaded.tags == ["greeting", "misc"]
    assert loaded.url == "https://example.com"
    assert len(n.id) == 14 and n.id.isdigit()
    v.close()


def test_ids_are_unique_timestamps(vault):
    ids = {vault.create_note(str(i)).id for i in range(5)}
    assert len(ids) == 5
    assert all(len(i) == 14 for i in ids)


def test_unsafe_url_is_dropped(vault):
    n = vault.create_note("x", url="javascript:alert(1)")
    assert vault.get_note(n.id).url == ""


def test_trash_restore_and_purge(sample, vault):
    vault.trash_note(sample["a"].id)
    assert sample["a"].id not in {n.id for n in vault.all_notes()}
    assert vault.links_to(sample["a"].id) == []
    vault.restore_note(sample["a"].id)
    assert len(vault.links_to(sample["a"].id)) == 2
    vault.trash_note(sample["d"].id)
    assert vault.empty_trash() == 1
    assert vault.get_note(sample["d"].id) is None


def test_saving_an_overdeep_mindmap_preserves_the_previous_tree(vault):
    note = vault.create_note("Map")
    note.mindmap = new_mindmap_node("Saved root")
    vault.save_note(note)

    root = new_mindmap_node("Too deep")
    current = root
    for depth in range(MAX_MINDMAP_DEPTH + 1):
        child = new_mindmap_node(str(depth))
        current["children"].append(child)
        current = child
    note.mindmap = root

    with pytest.raises(UnsafeInputError, match="deeper"):
        vault.save_note(note)

    assert vault.get_note(note.id).mindmap["text"] == "Saved root"


def test_notes_from_mindmap_creates_linked_notes(vault):
    from zettelapp.core.models import new_mindmap_node

    root = new_mindmap_node("Root idea")
    a = new_mindmap_node("Idea A")
    b = new_mindmap_node("Idea B")
    a["children"].append(new_mindmap_node("Idea A1"))
    root["children"].extend([a, b])
    created, mapped = vault.notes_from_mindmap(root)
    assert [n.title for n in created] == ["Root idea", "Idea A", "Idea A1", "Idea B"]
    assert len(vault.links_from(created[0].id)) == 2  # root -> A, root -> B
    assert [l.dst for l in vault.links_from(created[1].id)] == [created[2].id]
    # the notes are written onto the nodes, so running it again creates nothing
    assert mapped["children"][0]["note"] == created[1].id
    created_again, _unused = vault.notes_from_mindmap(mapped)
    assert created_again == []


def test_notes_from_mindmap_keeps_attached_notes(vault):
    from zettelapp.core.models import new_mindmap_node

    existing = vault.create_note("Already a note")
    root = new_mindmap_node("Root", existing.id)
    root["children"].append(new_mindmap_node("Fresh idea"))
    created, mapped = vault.notes_from_mindmap(root)
    assert [n.title for n in created] == ["Fresh idea"]
    assert [l.dst for l in vault.links_from(existing.id)] == [created[0].id]
    assert mapped["children"][0]["note"] == created[0].id


def test_an_idea_whose_note_is_in_the_trash_has_no_note(vault):
    """Deleting the notes a mind map made left the link icons on its ideas, and To notes
    then made nothing for them."""
    from zettelapp.core.models import new_mindmap_node

    kept, gone = vault.create_note("Kept"), vault.create_note("Gone")
    root = new_mindmap_node("Root", kept.id)
    root["children"].append(new_mindmap_node("Idea", gone.id))
    vault.trash_note(gone.id)

    live = vault.live_mindmap(root)
    assert live["note"] == kept.id and "note" not in live["children"][0]
    assert root["children"][0]["note"] == gone.id  # the map itself is left as it was
    vault.restore_note(gone.id)
    assert vault.live_mindmap(root)["children"][0]["note"] == gone.id

    vault.trash_note(gone.id)
    created, mapped = vault.notes_from_mindmap(root)
    assert [n.title for n in created] == ["Idea"]
    assert mapped["children"][0]["note"] == created[0].id
    assert [l.dst for l in vault.links_from(kept.id)] == [created[0].id]


def test_editing_a_map_keeps_the_note_of_an_idea_in_the_trash(vault):
    """The editor saves the map it shows, without the trashed note; restoring the note
    has to bring the idea's note back all the same."""
    from zettelapp.core.models import new_mindmap_node

    gone = vault.create_note("Gone")
    holder = vault.create_note("Holder")
    root = new_mindmap_node("Root")
    root["children"].append(new_mindmap_node("Idea", gone.id))
    holder.mindmap = root
    vault.save_note(holder)
    vault.trash_note(gone.id)

    shown = vault.live_mindmap(vault.get_note(holder.id).mindmap)
    shown["text"] = "Root, edited"
    edited = vault.get_note(holder.id)
    edited.mindmap = shown
    vault.save_note(edited)

    vault.restore_note(gone.id)
    saved = vault.get_note(holder.id).mindmap
    assert saved["text"] == "Root, edited"
    assert vault.live_mindmap(saved)["children"][0]["note"] == gone.id


def test_mindmap_from_links_groups_the_links_by_type(vault, monkeypatch):
    hub = vault.create_note("Hub")
    near = vault.create_note("Near")
    far = vault.create_note("Far")
    back = vault.create_note("Back")
    assert vault.mindmap_from_links(hub.id, "Hub") == (None, 0)
    vault.add_link(hub.id, near.id, "related")
    vault.add_link(near.id, far.id, "related")
    vault.add_link(back.id, hub.id, "related")
    root, left_out = vault.mindmap_from_links(hub.id, "Hub")
    assert (root["text"], root["note"], left_out) == ("Hub", hub.id, 0)
    linked = {c["note"]: c for branch in root["children"] for c in branch["children"]}
    assert set(linked) == {near.id, back.id}
    assert [c["note"] for c in linked[near.id]["children"]] == [far.id]
    monkeypatch.setattr("zettelapp.core.models.MAX_MINDMAP_NODES", 3)
    root, left_out = vault.mindmap_from_links(hub.id, "Hub")
    from zettelapp.core.models import mindmap_nodes

    assert sum(1 for _ in mindmap_nodes(root)) <= 3 and left_out > 0


def test_a_note_left_empty_is_discarded_without_a_trace(vault):
    """A New note closed without writing anything stayed in the list as Untitled."""
    empty = vault.create_note("")
    assert vault.discard_if_empty(empty.id)
    assert vault.get_note(empty.id) is None
    assert vault.changes(target=empty.id) == []

    titled, linked = vault.create_note("Kept"), vault.create_note("")
    vault.add_link(titled.id, linked.id)
    assert not vault.discard_if_empty(titled.id)
    assert not vault.discard_if_empty(linked.id)  # a link is something
    assert not vault.discard_if_empty("no-such-note")
