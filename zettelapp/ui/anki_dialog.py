"""Choose what an Anki package becomes before importing it: which decks come in, and for each
note type its title, its text and its flashcards, with a note shown as it will come in."""

from __future__ import annotations

import html

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from zettelapp.core.anki_import import FIRST_QUESTION, AnkiOptions, TypeOptions, preview
from zettelapp.core.anki_package import AnkiPackage
from zettelapp.core.render import NoteRenderer
from zettelapp.i18n import _, n_
from zettelapp.ui.preview import preview_css
from zettelapp.ui.widgets import Splitter, label, place_dialog, save_dialog_place

_PLACE = "dialogs/ankiImport"
_ID = Qt.ItemDataRole.UserRole


def deck_name(name: str) -> str:
    """Anki's Parent::Child, as a path."""
    return name.replace("::", " ▸ ")


def card_name(kind: dict, index: int) -> str:
    """A card template by what it asks: Card 1 · Front → Back."""
    name = kind["templates"][index]
    if kind["cloze"]:
        return _("{name}: a card for each deletion").format(name=name)
    question, answer = kind["asks"][index]
    if not question:
        return name
    return f"{name} · {' + '.join(question)} → {' + '.join(answer) or '…'}"


class AnkiImportDialog(QDialog):
    """Once accepted, ``options`` holds the choices made."""

    def __init__(self, parent: QWidget | None, package: AnkiPackage, summary: dict):
        super().__init__(parent)
        self.package, self.summary = package, summary
        self.options = AnkiOptions()
        self.kinds = summary["types"]
        self.choices = {kind["id"]: TypeOptions(**kind["defaults"]) for kind in self.kinds}
        self.shown: dict | None = None  # the note type whose choices are on screen
        self.index = 0  # the note shown in the preview
        self._loading = False
        self.renderer = NoteRenderer(lambda _target: None, allow_new_note_links=False)
        self.setWindowTitle(_("Import from Anki"))
        layout = QVBoxLayout(self)
        layout.addWidget(label(self._overview(), "caption", wrap=True))
        split = Splitter(Qt.Orientation.Horizontal)
        split.addWidget(self._choices_pane())
        split.addWidget(self._preview_pane())
        split.setStretchFactor(1, 1)
        split.setSizes([420, 540])
        layout.addWidget(split, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.import_button = buttons.addButton(_("Import"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.import_button.setProperty("accent", True)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._refresh = QTimer(self, singleShot=True, interval=120, timeout=self._show_preview)
        self._show_type(0)
        place_dialog(self, _PLACE, QSize(1000, 680))

    def _overview(self) -> str:
        notes, cards, studied = (
            self.summary["notes"],
            self.summary["cards"],
            self.summary["scheduled"],
        )
        text = _("“{name}” holds {notes} and {cards}.").format(
            name=self.summary["name"],
            notes=n_("{n} note", "{n} notes", notes).format(n=notes),
            cards=n_("{n} card", "{n} cards", cards).format(n=cards),
        )
        if studied:
            text += " " + n_(
                "{n} of them has been studied in Anki.",
                "{n} of them have been studied in Anki.",
                studied,
            ).format(n=studied)
        return text

    # --- the choices --------------------------------------------------------------------

    def _choices_pane(self) -> QScrollArea:
        inner = QWidget()
        box = QVBoxLayout(inner)
        box.setContentsMargins(0, 0, 8, 0)
        box.addWidget(label(_("Decks"), "section"))
        self.decks = self._checklist(_("Decks"))
        for deck in self.summary["decks"]:
            count = n_("{n} note", "{n} notes", deck["notes"]).format(n=deck["notes"])
            self._add_check(self.decks, f"{deck_name(deck['name'])} · {count}", deck["id"], True)
        self._fit(self.decks)
        box.addWidget(self.decks)
        self._type_section(box)
        self._card_section(box)
        box.addSpacing(12)
        box.addWidget(label(_("Tags"), "section"))
        self.keep_tags = QCheckBox(_("Keep Anki's tags"))
        self.keep_tags.setChecked(True)
        self.deck_tags = QCheckBox(_("Tag each note with its deck"))
        for check in (self.keep_tags, self.deck_tags):
            check.toggled.connect(self._changed)
            box.addWidget(check)
        box.addStretch(1)
        self.decks.itemChanged.connect(self._changed)
        scroll = QScrollArea()
        scroll.setWidget(inner)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        return scroll

    def _type_section(self, box: QVBoxLayout) -> None:
        box.addSpacing(12)
        box.addWidget(label(_("Each note"), "section"))
        self.type_box = QComboBox()
        self.type_box.setAccessibleName(_("Note type"))
        for kind in self.kinds:
            count = n_("{n} note", "{n} notes", kind["notes"]).format(n=kind["notes"])
            self.type_box.addItem(f"{kind['name']} · {count}", kind["id"])
        self.type_box.setVisible(len(self.kinds) > 1)
        self.type_box.currentIndexChanged.connect(self._show_type)
        box.addWidget(self.type_box)
        box.addWidget(label(_("Title"), "secondary"))
        self.title_box = QComboBox()
        self.title_box.setAccessibleName(_("Title"))
        self.title_box.currentIndexChanged.connect(self._changed)
        box.addWidget(self.title_box)
        box.addWidget(label(_("Text"), "secondary"))
        self.body = self._checklist(_("Text"))
        self.body.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.body.itemChanged.connect(self._changed)
        self.body.model().rowsMoved.connect(self._changed)
        box.addWidget(self.body)
        box.addWidget(
            label(
                _("The fields ticked make the note's text; drag one to move it."), "caption", True
            )
        )
        self.labels = QCheckBox(_("Each field under its name, as a heading"))
        self.labels.toggled.connect(self._changed)
        box.addWidget(self.labels)

    def _card_section(self, box: QVBoxLayout) -> None:
        box.addSpacing(12)
        box.addWidget(label(_("Flashcards"), "section"))
        self.make_cards = QCheckBox(_("Create flashcards"))
        self.make_cards.setChecked(True)
        self.make_cards.toggled.connect(self._changed)
        box.addWidget(self.make_cards)
        self.templates = self._checklist(_("Card types"))
        self.templates.itemChanged.connect(self._changed)
        box.addWidget(self.templates)
        self.keep_schedule = QRadioButton(_("Keep Anki's schedule"))
        self.keep_schedule.setChecked(True)
        self.start_fresh = QRadioButton(_("Start them as new cards"))
        group = QButtonGroup(self)
        for choice in (self.keep_schedule, self.start_fresh):
            group.addButton(choice)
            choice.setVisible(self.summary["scheduled"] > 0)  # nothing to keep otherwise
            box.addWidget(choice)
        suspended = self.summary["suspended"]
        self.suspended = QCheckBox(
            n_(
                "Include the {n} suspended card", "Include the {n} suspended cards", suspended
            ).format(n=suspended)
        )
        self.suspended.setVisible(suspended > 0)
        self.suspended.toggled.connect(self._changed)
        box.addWidget(self.suspended)

    @staticmethod
    def _checklist(name: str) -> QListWidget:
        widget = QListWidget()
        widget.setAccessibleName(name)
        widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        return widget

    @staticmethod
    def _fit(widget: QListWidget) -> None:
        """As tall as its rows, up to six of them; it scrolls past that."""
        rows = range(min(widget.count(), 6))
        height = sum(max(widget.sizeHintForRow(row), 0) for row in rows) or 24
        widget.setFixedHeight(height + 2 * widget.frameWidth() + 4)

    @staticmethod
    def _add_check(widget: QListWidget, text: str, value: int, checked: bool) -> None:
        item = QListWidgetItem(text)
        item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        item.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
        item.setData(_ID, value)
        widget.addItem(item)

    @staticmethod
    def _checked(widget: QListWidget) -> list[int]:
        return [
            widget.item(row).data(_ID)
            for row in range(widget.count())
            if widget.item(row).checkState() == Qt.CheckState.Checked
        ]

    def _show_type(self, row: int) -> None:
        """Put the choices for the note type number *row* on screen."""
        self._keep_type()
        if not 0 <= row < len(self.kinds):
            return
        kind = self.shown = self.kinds[row]
        chosen = self.choices[kind["id"]]
        fields = kind["fields"]
        self._loading = True
        self.title_box.clear()
        for index, name in enumerate(fields):
            self.title_box.addItem(name, index)
        self.title_box.addItem(_("The first card's question"), FIRST_QUESTION)
        self.title_box.setCurrentIndex(max(0, self.title_box.findData(chosen.title)))
        self.body.clear()
        ticked = [i for i in chosen.body if 0 <= i < len(fields)]
        for index in ticked + [i for i in range(len(fields)) if i not in ticked]:
            self._add_check(self.body, fields[index], index, index in ticked)
        self.labels.setChecked(chosen.labels)
        self.templates.clear()
        for index, count in enumerate(kind["cards"]):
            text = (
                f"{card_name(kind, index)} · {n_('{n} card', '{n} cards', count).format(n=count)}"
            )
            self._add_check(self.templates, text, index, index in chosen.cards)
        self._fit(self.body)
        self._fit(self.templates)
        self._loading = False
        self.index = 0
        self._changed()

    def _keep_type(self) -> None:
        """Note the choices on screen for their note type."""
        if self.shown is None:
            return
        self.choices[self.shown["id"]] = TypeOptions(
            title=self.title_box.currentData() if self.title_box.count() else 0,
            body=self._checked(self.body),
            labels=self.labels.isChecked(),
            cards=self._checked(self.templates),
        )

    def _changed(self, *_args) -> None:
        if self._loading:
            return
        cards = self.make_cards.isChecked()
        for widget in (self.templates, self.keep_schedule, self.start_fresh, self.suspended):
            widget.setEnabled(cards)
        self.import_button.setEnabled(bool(self._checked(self.decks)))
        self._refresh.start()

    def chosen_options(self) -> AnkiOptions:
        self._keep_type()
        decks = self._checked(self.decks)
        return AnkiOptions(
            types=dict(self.choices),
            decks=None if len(decks) == self.decks.count() else decks,
            cards=self.make_cards.isChecked(),
            keep_schedule=self.keep_schedule.isChecked(),
            skip_suspended=not self.suspended.isChecked(),
            keep_tags=self.keep_tags.isChecked(),
            deck_tags=self.deck_tags.isChecked(),
        )

    # --- the preview --------------------------------------------------------------------

    def _preview_pane(self) -> QWidget:
        pane = QWidget()
        box = QVBoxLayout(pane)
        box.setContentsMargins(8, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(label(_("Preview"), "section"))
        row.addStretch(1)
        self.position = label("", "caption")
        row.addWidget(self.position)
        self.previous = QPushButton(_("Previous"))
        self.previous.clicked.connect(lambda: self._step(-1))
        self.next = QPushButton(_("Next"))
        self.next.clicked.connect(lambda: self._step(1))
        row.addWidget(self.previous)
        row.addWidget(self.next)
        box.addLayout(row)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        self.view.setAccessibleName(_("Preview"))
        self.view.document().setDefaultStyleSheet(preview_css())
        box.addWidget(self.view, 1)
        return pane

    def _step(self, by: int) -> None:
        self.index += by
        self._show_preview()

    def _show_preview(self) -> None:
        if self.shown is None:
            return
        shown = preview(self.package, self.chosen_options(), self.shown["id"], self.index)
        if not shown:
            self.view.clear()
            return
        self.index = shown["index"]
        self.position.setText(
            _("Note {n} of {count}").format(n=shown["index"] + 1, count=shown["count"])
        )
        for button in (self.previous, self.next):
            button.setEnabled(shown["count"] > 1)
        self.view.setHtml(self._preview_html(shown))

    def _preview_html(self, shown: dict) -> str:
        esc = html.escape
        parts = [f"<h2>{esc(shown['title'] or _('Untitled'))}</h2>"]
        if shown["tags"]:
            parts.append("<p>" + " ".join(f"#{esc(tag)}" for tag in shown["tags"]) + "</p>")
        if shown["body"]:
            parts.append(self.renderer.render(shown["body"]))
        else:
            parts.append(f"<p><i>{esc(_('No text'))}</i></p>")
        if shown["cards"]:
            count = len(shown["cards"])
            heading = n_("{n} flashcard", "{n} flashcards", count).format(n=count)
            parts.append(f"<h3>{esc(heading)}</h3>")
        for card in shown["cards"]:
            parts.append(
                f"<hr><p><b>{esc(_('Question'))}</b></p>{self.renderer.render(card['front'])}"
                f"<p><b>{esc(_('Answer'))}</b></p>{self.renderer.render(card['back'])}"
            )
        return "".join(parts)

    def _accept(self) -> None:
        self.options = self.chosen_options()
        self.accept()

    def done(self, result: int) -> None:
        save_dialog_place(self, _PLACE)
        super().done(result)
