"""A note's history: its versions, what changed between them, and putting one back."""

# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)

import pytest

from tests.test_ui_smoke import window  # noqa: F401
from zettelapp.core.history import MAX_WORD_TOKENS, field_changes, word_diff
from zettelapp.core.storage import Vault, VaultError


@pytest.fixture
def vault(tmp_path):
    v = Vault.open(tmp_path / "v")
    yield v
    v.close()


def _sides(runs):
    old = "".join(t for op, t in runs if op != "+")
    new = "".join(t for op, t in runs if op != "-")
    return old, new


@pytest.mark.parametrize(
    "old, new",
    [
        ("The quick brown fox", "The quick red fox"),
        ("", "all new"),
        ("all gone", ""),
        ("Olá, mundo!\nSegunda linha", "Olá mundo!\nSegunda linha, nova"),
        ("same", "same"),
    ],
)
def test_word_diff_gives_both_texts_back(old, new):
    assert _sides(word_diff(old, new)) == (old, new)


def test_word_diff_marks_words_not_lines():
    assert word_diff("The quick brown fox", "The quick red fox") == [
        ("=", "The quick "),
        ("-", "brown"),
        ("+", "red"),
        ("=", " fox"),
    ]


def test_a_huge_text_is_compared_line_by_line():
    old = "word " * (MAX_WORD_TOKENS // 2 + 10) + "\nlast line\n"
    new = old.replace("last line", "final line")
    runs = word_diff(old, new)
    assert _sides(runs) == (old, new)
    assert ("-", "last line\n") in runs and ("+", "final line\n") in runs


def test_field_changes():
    before = {"title": "A", "tags": ["x", "y"], "url": "", "image": "", "mindmap": None}
    after = {"title": "B", "tags": ["y", "z"], "url": "https://e.org", "image": "", "mindmap": None}
    changes = field_changes(before, after)
    assert changes.title == ("A", "B")
    assert changes.tags_added == ["z"] and changes.tags_removed == ["x"]
    assert changes.other and changes.any
    assert not field_changes(before, before).any


def _new_session_edit(vault, note_id, body):
    vault.end_editing_session()
    note = vault.get_note(note_id)
    note.body = body
    vault.save_note(note)


def test_versions_are_the_note_as_each_change_left_it(vault):
    note = vault.create_note("Idea", "v1")
    _new_session_edit(vault, note.id, "v2")
    vault.trash_note(note.id)
    vault.restore_note(note.id)
    _new_session_edit(vault, note.id, "v3")
    versions = vault.note_versions(note.id)
    assert [(c.action, s["body"], s["deleted"]) for c, s in versions] == [
        ("note.edit", "v3", False),
        ("note.restore", "v2", False),
        ("note.trash", "v2", True),
        ("note.edit", "v2", False),
        ("note.create", "v1", False),
    ]


def test_link_rows_are_not_versions(vault):
    a = vault.create_note("A", "")
    b = vault.create_note("B", "")
    vault.add_link(a.id, b.id)
    assert [c.action for c, _s in vault.note_versions(a.id)] == ["note.create"]


def test_restoring_a_version_puts_its_text_title_and_tags_back(vault):
    note = vault.create_note("Idea", "first #draft", tags=["pinned"])
    created = vault.note_versions(note.id)[0][0]
    vault.end_editing_session()
    note = vault.get_note(note.id)
    note.title, note.body = "Renamed", "second"
    vault.save_note(note, manual_tags=[])
    vault.trash_note(note.id)

    restored = vault.restore_version(note.id, created.id)
    again = vault.get_note(note.id)
    assert (again.title, again.body) == ("Idea", "first #draft")
    assert again.tags == ["draft", "pinned"] and vault.manual_tags(note.id) == ["pinned"]
    assert again.deleted  # still in the trash: restoring a version isn't restoring the note
    assert restored.id == note.id
    latest = vault.changes(note.id)[0]
    assert latest.action == "note.edit" and latest.before["body"] == "second"


def test_restoring_is_a_row_of_its_own(vault):
    note = vault.create_note("Idea", "v1")
    created = vault.note_versions(note.id)[0][0]
    note.body = "v2"
    vault.save_note(note)  # still the creation's session
    vault.restore_version(note.id, created.id)  # back to... the session's end state, v2
    n = vault.get_note(note.id)
    n.body = "v3"
    vault.save_note(n)
    assert [c.action for c in vault.changes(note.id)] == ["note.edit", "note.create"]


def test_an_unknown_version_is_refused(vault):
    note = vault.create_note("Idea", "")
    with pytest.raises(VaultError):
        vault.restore_version(note.id, 999_999)


# --- the dialog and the option ----------------------------------------------------------


def test_restoring_from_the_history_dialog(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from zettelapp.ui import main_window

    vault = window.vault
    note = vault.create_note("Idea", "first draft")
    _new_session_edit(vault, note.id, "second draft")
    window.open_note(note.id)
    seen = {}

    def drive(dialog):
        seen["rows"] = dialog.list.count()
        dialog.list.setCurrentRow(0)
        seen["current_restorable"] = dialog.restore.isEnabled()
        dialog.list.setCurrentRow(1)  # the creation: "first draft"
        seen["diff"] = dialog.view.toPlainText()
        dialog._restore()
        return dialog.result()

    monkeypatch.setattr(main_window, "run_dialog", drive)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    window.show_note_history()
    assert seen == {"rows": 2, "current_restorable": False, "diff": "Idea\nfirst draft"}
    assert vault.get_note(note.id).body == "first draft"
    assert window.editor.body.toPlainText() == "first draft"


def test_the_diff_marks_words_in_the_text_itself(window):
    from zettelapp.ui.history_dialog import diff_html

    marked = diff_html("a red fox", "a brown fox\n\nNew paragraph.")
    assert "[-red-]" in marked and "{+brown+}" in marked
    assert "\n\n<span" in marked  # a new paragraph's marks start on its own line


def test_clear_history_from_options(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from zettelapp.ui.settings_dialog import OptionsDialog

    window.vault.create_note("Idea", "")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    dialog = OptionsDialog(window, "Backups")
    dialog._clear_history()
    assert window.vault.changes() == []
