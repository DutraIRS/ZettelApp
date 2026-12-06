import pytest

from zettelapp.core.models import (
    MAX_MINDMAP_DEPTH,
    new_mindmap_node,
)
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


def test_storage_still_offers_what_other_modules_import_from_it():
    """Vault is put together from parts (zettelapp/core/vault/); what other modules import
    from storage.py stays importable from there."""
    from zettelapp.core import storage

    exported = {
        "HISTORY_ALL_DAYS",
        "HISTORY_DAILY_DAYS",
        "MAX_BODY",
        "MAX_TITLE",
        "SCHEMA_VERSION",
        "SESSION_MINUTES",
        "Vault",
        "VaultError",
        "_pack",
        "link_key",
        "split_query",
    }
    assert exported <= set(storage.__all__)
    assert all(hasattr(storage, name) for name in exported)


def test_no_two_parts_of_the_vault_define_the_same_name():
    """Vault inherits its parts: a name defined in two of them would hide one of the two."""
    owners: dict[str, str] = {}
    for cls in Vault.__mro__[:-1]:  # all but object
        for name in vars(cls):
            if not name.startswith("__"):
                assert name not in owners, f"{name} is in {owners[name]} and {cls.__name__}"
                owners[name] = cls.__name__
