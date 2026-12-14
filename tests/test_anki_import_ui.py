"""The desktop's Anki import dialog: the choices it offers become the import's options."""

# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.anki_fixtures import Card, Note, basic_and_reversed, build, cloze_model  # noqa: E402
from tests.test_ui_smoke import window  # noqa: E402, F401


def _package(tmp_path):
    basic, cloze = basic_and_reversed(), cloze_model()
    notes = [
        Note(
            1_650_000_000_000,
            basic.id,
            ["Front text", "Back text"],
            tags=["a::b"],
            cards=[Card(0, deck=5, type=2, queue=2, due=10, interval=8), Card(1, deck=5)],
        ),
        Note(
            1_650_000_001_000,
            cloze.id,
            ["{{c1::Rome}} is in Italy.", ""],
            cards=[Card(0, deck=6, queue=-1)],
        ),
    ]
    decks = {1: "Default", 5: "Words", 6: "Places::Europe"}
    return build(tmp_path / "deck.apkg", [basic, cloze], notes, decks=decks)


def test_the_dialog_turns_its_choices_into_options(window, tmp_path):
    from PySide6.QtCore import Qt

    from zettelapp.core.anki_import import FIRST_QUESTION, summarize
    from zettelapp.core.anki_package import open_package
    from zettelapp.ui.anki_dialog import AnkiImportDialog

    with open_package(_package(tmp_path)) as package:
        dialog = AnkiImportDialog(window, package, summarize(package))
        assert dialog.type_box.count() == 2 and dialog.decks.count() == 2
        assert not dialog.suspended.isHidden() and not dialog.keep_schedule.isHidden()
        dialog._show_preview()
        assert "Front text" in dialog.view.toPlainText()
        dialog.title_box.setCurrentIndex(dialog.title_box.findData(FIRST_QUESTION))
        dialog.body.item(1).setCheckState(Qt.CheckState.Checked)  # Front, after Back
        dialog.templates.item(1).setCheckState(Qt.CheckState.Unchecked)  # no reversed card
        dialog.decks.item(0).setCheckState(Qt.CheckState.Unchecked)  # Places::Europe
        dialog.start_fresh.setChecked(True)
        dialog.deck_tags.setChecked(True)
        options = dialog.chosen_options()
        basic = options.types[1001]
        assert (basic.title, basic.body, basic.cards) == (FIRST_QUESTION, [1, 0], [0])
        assert options.decks == [5] and not options.keep_schedule and options.deck_tags
        dialog.type_box.setCurrentIndex(1)  # the cloze type: its own choices
        assert dialog.templates.count() == 1 and "deletion" in dialog.templates.item(0).text()
        assert dialog.chosen_options().types[1001] == basic  # kept for the other type
        dialog.decks.item(1).setCheckState(Qt.CheckState.Unchecked)
        assert not dialog.import_button.isEnabled()  # no deck, nothing to import
        dialog.close()


def test_choosing_an_anki_package_opens_the_dialog_and_imports(window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QDialog, QFileDialog

    from zettelapp.ui import anki_dialog

    path = _package(tmp_path)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))

    def accept(dialog):
        dialog.make_cards.setChecked(False)
        dialog._accept()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(anki_dialog.AnkiImportDialog, "exec", accept)
    monkeypatch.setattr("zettelapp.ui.window.transfer.QMessageBox.information", lambda *a: None)
    window.import_dialog()
    titles = sorted(note.title for note in window.vault.all_notes())
    assert "Front text" in titles and "Rome is in Italy." in titles
    assert window.vault.cards_for_notes() == []  # notes only, as chosen
