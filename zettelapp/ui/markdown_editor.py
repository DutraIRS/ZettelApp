"""Markdown editing: syntax highlighting, [[ and \\ completion, Ctrl+click links, image paste and
drop."""

from __future__ import annotations

import ntpath
import re
from collections.abc import Callable, Iterable
from functools import partial
from typing import NamedTuple

from PySide6.QtCore import (
    QBuffer,
    QByteArray,
    QEvent,
    QIODevice,
    QModelIndex,
    QPoint,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QColor,
    QContextMenuEvent,
    QCursor,
    QFont,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QStandardItem,
    QStandardItemModel,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import QCompleter, QMenu, QPlainTextEdit, QTextEdit, QToolTip

from zettelapp import settings
from zettelapp.core import type_names
from zettelapp.core.models import LinkType, link_type_tokens
from zettelapp.core.security import file_url, local_file_path
from zettelapp.core.textutil import (
    ADDRESS,
    ASSET_IMAGE_RE,
    HASHTAG_RE,
    MATH_RE,
    emphasis_spans,
    find_wikilinks,
    index_at_utf16,
    normalize_tag,
    picker_key,
    picture_names,
    slugify_type,
    utf16_offsets,
)
from zettelapp.i18n import _
from zettelapp.ui import icons, theme
from zettelapp.ui.link_style import LIST_ICON, type_icon
from zettelapp.ui.widgets import plain

_IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")
MAX_COMPLETIONS = 100
_ASSET_IMAGE_RE = ASSET_IMAGE_RE


def referenced_assets(text: str) -> set[str]:
    """Every asset name a ![image](asset:…) in *text* points at."""
    return set(picture_names(text))


# Quote, list, checklist, heading and flashcard marks, which bold and italics leave outside.
_LINE_MARKS_RE = re.compile(
    r"[ \t]*(?:>[ \t]?)*"
    r"(?:(?:[-*+]|\d+[.)])[ \t]+(?:\[[ xX]\][ \t]+)?|#{1,6}[ \t]+)?"
    r"(?:(?:Q|A|Question|Answer)[ \t]*:[ \t]*)?",
    re.I,
)


def _emphasis_around(text: str, a: int, b: int, size: int) -> tuple[int, int] | None:
    """If text[a:b] is already bold (*size* 2) or italic (1), where its text starts and ends
    inside the markers; they may sit outside the selection, inside it or across its edges."""
    spans = emphasis_spans(text)
    selected = text[a:b]
    for ch in "*_":
        out_left = a - len(text[:a].rstrip(ch))
        in_left = len(selected) - len(selected.lstrip(ch))
        in_right = len(selected) - len(selected.rstrip(ch))
        out_right = len(text[b:]) - len(text[b:].lstrip(ch))
        start, end = a + in_left, b - in_right
        if start >= end:
            continue
        count = min(out_left + in_left, in_right + out_right)
        if count >= 2 if size == 2 else count % 2 == 1:  # ** is bold, * italic, *** both
            if any(a - out_left <= s < start and end < e <= b + out_right for s, e, _b in spans):
                return start, end
    return None


def _enclosing_emphasis(text: str, a: int, b: int, size: int) -> tuple[int, int] | None:
    """The bold (*size* 2) or italic (1) span whose markers enclose text[a:b] with other text
    between them and the selection, as (start, end) of the whole span; None if there is none."""
    best = None
    for s, e, bold in emphasis_spans(text):
        if bold != (size == 2):
            continue
        if s + size <= a and b <= e - size and (s + size < a or b < e - size):
            if best is None or e - s < best[1] - best[0]:
                best = (s, e)  # the innermost one
    return best


def _split_emphasis(text: str, s: int, e: int, a: int, b: int, size: int) -> tuple[str, int, int]:
    """Take bold or italics off text[a:b] inside the span text[s:e]: the parts before and after
    keep it. Returns the new text of the span and where the selection sits in it. The markers
    become * (or **), since _ can't open or close in the middle of a word, and spaces at a cut
    stay outside the markers, or Markdown wouldn't read them as emphasis."""
    marker = "*" * size
    left, right = text[s + size : a], text[b : e - size]
    left_text, right_text = left.rstrip(), right.lstrip()
    out = f"{marker}{left_text}{marker}" if left_text else ""
    out += left[len(left_text) :]
    start = len(out)
    out += text[a:b]
    end = len(out)
    out += right[: len(right) - len(right_text)]
    out += f"{marker}{right_text}{marker}" if right_text else ""
    return out, start, end


_MD_LINK_RE = re.compile(
    r"(?<!!)\[[^\[\]\n]*\]"
    r"\((?:<([^<>\n]+)>|((?:[^)\s\]]|\](?!\())++))(?:\s+\"[^\"\n]*\")?\)"
)
_URL_RE = re.compile(r"\b(?:https?://|mailto:|file:///)[^\s<>()\[\]]*[^\s<>()\[\].,;:!?'\"]")
_PATH_RE = re.compile(r"(?<![\w/\\])[A-Za-z]:\\[^\s<>\"|?*]*[^\s<>\"|?*.,;:!']")  # C:\no\spaces


def _fmt(
    color: str | None = None,
    bold: bool = False,
    italic: bool = False,
    size: float | None = None,
    background: str | None = None,
    underline: bool = False,
) -> QTextCharFormat:
    f = QTextCharFormat()
    if color:
        f.setForeground(QColor(color) if color.startswith("#") else theme.current().q(color))
    if bold:
        f.setFontWeight(QFont.Weight.DemiBold)
    if italic:
        f.setFontItalic(True)
        f.setFontFamilies(theme.ITALIC_FONTS)
    if size:
        f.setFontPointSize(size)
    if background:
        f.setBackground(theme.current().q(background))
    if underline:
        f.setFontUnderline(True)
    return f


class MarkdownHighlighter(QSyntaxHighlighter):
    def __init__(self, document, base_size: float):
        super().__init__(document)
        self.base_size = base_size
        self.type_names: set[str] | None = None  # what may stand before ::, once it is known
        self.rebuild()

    def rebuild(self) -> None:
        s = self.base_size
        self.rules = [
            (re.compile(r"^#{1}\s.*$"), _fmt("text", bold=True, size=s * 1.6)),
            (re.compile(r"^#{2}\s.*$"), _fmt("text", bold=True, size=s * 1.35)),
            (re.compile(r"^#{3,6}\s.*$"), _fmt("text", bold=True, size=s * 1.15)),
            (re.compile(r"^\s*(?:[-*+]|\d+[.)])\s(?:\[[ xX]\]\s)?"), _fmt("accent", bold=True)),
            (MATH_RE, _fmt("accent")),
            (re.compile(r"^>.*$"), _fmt("text_secondary", italic=True)),
            (re.compile(r"`[^`\n]+`"), _fmt("text_secondary", background="hover")),
            (re.compile(rf"!?\[[^\[\]\n]*\]{ADDRESS}"), _fmt("link")),
            (
                re.compile(r"(?:[A-Za-z][\w-]{0,30}::[ \t]*)?\[\[[^\[\]\n]+\]\]"),
                _fmt("link", underline=True),
            ),
            (
                re.compile(r"\{\{c\d+::(?:(?!\{\{c\d).)*?\}\}"),
                _fmt(bold=True, background="accent_subtle"),
            ),
            (re.compile(r"^\s*(?:Q|A|Question|Answer)\s*:", re.I), _fmt("accent", bold=True)),
            (re.compile(r"(?<![\w#&/])#[^\W\d_][\w/-]*"), _fmt("text_secondary", bold=True)),
        ]
        self.code_format = _fmt("text_secondary", background="hover")
        # A link type that doesn't exist: not in the link's colour, and marked as a slip is.
        self.unknown_format = _fmt("text_secondary")
        self.unknown_format.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
        self.unknown_format.setUnderlineColor(theme.current().q("danger"))
        self.rehighlight()

    def highlightBlock(self, text: str) -> None:  # noqa: N802 - Qt API
        at = utf16_offsets(text)  # where Qt has each of Python's characters
        in_code = self.previousBlockState() == 1
        if text.lstrip().startswith("```"):
            self.setFormat(0, at[-1], self.code_format)
            self.setCurrentBlockState(0 if in_code else 1)
            return
        if in_code:
            self.setFormat(0, at[-1], self.code_format)
            self.setCurrentBlockState(1)
            return
        self.setCurrentBlockState(0)
        for pattern, fmt in self.rules:
            for m in pattern.finditer(text):
                self.setFormat(at[m.start()], at[m.end()] - at[m.start()], fmt)
        if self.type_names is not None:
            for unknown in type_names.unknown_in_line(text, self.type_names):
                length = at[unknown.end] - at[unknown.start]
                self.setFormat(at[unknown.start], length, self.unknown_format)
        self._emphasis(text, at)

    def _emphasis(self, text: str, at) -> None:
        """Bold and italics are added to what the rules above set, so they nest
        (*a **b** c*) and also show in headings, quotes and links."""
        style = [0] * len(text)  # 1 bold, 2 italic
        for start, end, bold in emphasis_spans(text):
            for i in range(start, end):
                style[i] |= 1 if bold else 2
        i = 0
        while i < len(text):
            if not style[i]:
                i += 1
                continue
            base, j = self.format(at[i]), i + 1
            while j < len(text) and style[j] == style[i] and self.format(at[j]) == base:
                j += 1
            fmt = QTextCharFormat(base)
            if style[i] & 1 and fmt.fontWeight() < QFont.Weight.DemiBold.value:
                fmt.setFontWeight(QFont.Weight.DemiBold)
            if style[i] & 2:
                fmt.setFontItalic(True)
                fmt.setFontFamilies(theme.ITALIC_FONTS)
            self.setFormat(at[i], at[j] - at[i], fmt)
            i = j


def _match_at(pattern: re.Pattern, text: str, col: int) -> re.Match | None:
    """The match of *pattern* in *text* that spans column *col*, if any."""
    return next((m for m in pattern.finditer(text) if m.start() <= col < m.end()), None)


def _link_in_line(text: str, col: int) -> tuple[str, str] | None:
    """The link at *col* in a line: ("note", title), ("url", href) or ("tag", tag)."""
    for wl in find_wikilinks(text):
        if wl.start <= col < wl.end:
            return "note", wl.target
    if m := _match_at(_MD_LINK_RE, text, col):
        return "url", m.group(1) or m.group(2)
    for pattern in (_URL_RE, _PATH_RE):
        if m := _match_at(pattern, text, col):
            return "url", m.group(0)
    if m := _match_at(HASHTAG_RE, text, col):
        return "tag", normalize_tag(m.group(1))
    return None


def _apply_emphasis(cursor: QTextCursor, parts: list, marker: str) -> list:
    """Add the markers to every part, or take them off every part if each already has them;
    where each part's text now is, last line first."""
    size = len(marker)
    remove = all(found is not None or inside for *_unused, found, inside in parts)
    selected = []
    cursor.beginEditBlock()
    for block, a, b, found, inside in reversed(parts):  # later lines first
        at, qt = block.position(), utf16_offsets(block.text())
        if remove and found is None:
            s, e = inside
            new, sel_start, sel_end = _split_emphasis(block.text(), s, e, a, b, size)
            cursor.setPosition(at + qt[s])
            cursor.setPosition(at + qt[e], QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(new)
            selected.append((block, s + sel_start, s + sel_end))
        elif remove:
            text_start, text_end = found
            for pos in (text_end, text_start - size):  # the markers nearest the text
                cursor.setPosition(at + qt[pos])
                cursor.setPosition(at + qt[pos] + size, QTextCursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
            selected.append((block, text_start - size, text_end - size))
        elif found is None:
            cursor.setPosition(at + qt[b])
            cursor.insertText(marker)
            cursor.setPosition(at + qt[a])
            cursor.insertText(marker)
            selected.append((block, a + size, b + size))
        else:
            selected.append((block, *found))
    cursor.endEditBlock()
    return selected


class Offer(NamedTuple):
    """A row of the list that [[ or \\ opens."""

    label: str
    take: Callable[[], None]
    icon: QIcon | None = None


class MarkdownEditor(QPlainTextEdit):
    """Plain-text Markdown editor.

    *store_image* receives (bytes, original name) and returns an asset name; it
    validates the data, so pasted or dropped files can never inject anything
    but a real raster image into the vault.

    Ctrl+click follows a [[note link]], a web or Zotero link or a #tag, like links in
    Word or VS Code; a plain click keeps placing the caret so links stay editable.
    *resolve_note* maps a link target to a note id (None when there is no such note).
    """

    imageError = Signal(str)
    fileLinkError = Signal(str)
    linkActivated = Signal(str, str)  # kind ("note", "url" or "tag"), target
    caretPlaced = Signal()  # a click or drag (mouse) moved the caret

    def __init__(self, store_image: Callable[[bytes, str], str], parent=None):
        super().__init__(parent)
        self.setObjectName("BodyEdit")
        self.store_image = store_image
        self.resolve_note: Callable[[str], str | None] | None = None
        # Given an asset name, the (text, callback) actions to offer when right-clicking an image.
        self.image_actions: Callable[[str], list[tuple[str, Callable[[], None]]]] | None = None
        # Given a name, make a link type of it; its name in the text, or None if it wasn't made.
        self.create_type: Callable[[str], str | None] | None = None
        self.link_types: list[LinkType] = []
        self._type_choices: list[type_names.TypeChoice] = []
        self._type_icons: dict[str, QIcon] = {}  # by type id, drawn once
        self._pressed_link: tuple[str, str] | None = None
        # Alt+Shift+click (or Alt+click, which many Linux window managers keep for moving
        # windows) adds a caret: typing, deleting and moving then happen at every one.
        self.extra_cursors: list[QTextCursor] = []
        self._layers: dict[str, list] = {}  # highlights by owner (find, extra carets)
        self.viewport().setMouseTracking(True)
        self.setAccessibleName(_("Note text"))
        self.setPlaceholderText(
            _(
                "Start writing… Use [[ to link a note, \\ for a link type, #tags, "
                "Q:/A: or {{c1::cloze}} for flashcards."
            )
        )
        # Tab indents, unless Options ▸ Accessibility says it moves on (settings_changed).
        self.setTabChangesFocus(settings.get(settings.TAB_MOVES_FOCUS))
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setViewportMargins(0, 0, 0, 0)
        self.document().setDocumentMargin(4)
        size = 11.0
        font = theme.ui_font(size)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 4)
        self.highlighter = MarkdownHighlighter(self.document(), size)
        self.note_id = ""  # the note being written, which [[ doesn't offer
        self.link_choices: list[tuple[str, str, str, str]] = []  # (key, id, label, link), sorted
        # The popup lists only what _maybe_complete puts here, so refreshing the choices after
        # an autosave can't reset it while someone is picking a note.
        self._offered: list[Offer] = []  # its rows
        self.matches_model = QStandardItemModel(self)
        self.completer = QCompleter(self.matches_model, self)
        self.completer.setWidget(self)
        self.completer.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.completer.activated[QModelIndex].connect(
            lambda index: self._offered[index.row()].take()
        )
        self.completer.popup().setIconSize(LIST_ICON)
        self.textChanged.connect(self._maybe_complete)

    def set_font_size(self, size: float, family: str = "") -> None:
        self.setFont(theme.ui_font(size, family=family))
        self.highlighter.base_size = size
        self.recolour()

    def recolour(self) -> None:
        """Colour the text again, for a new theme, size or set of link types. Qt reports new
        colours as a change to the text: nobody is told, or the note would count as edited and
        be saved with a new date."""
        blocked = self.blockSignals(True)
        self.highlighter.rebuild()
        self.blockSignals(blocked)

    def set_link_choices(self, choices: Iterable[tuple[str, str, str]]) -> None:
        """The notes [[ offers, as Vault.link_choices() has them; those without a title have
        nothing to be found by."""
        named = [choice for choice in choices if choice[1].strip()]
        named.sort(key=lambda choice: choice[1].casefold())
        self.link_choices = [(picker_key(label), i, label, link) for i, label, link in named]

    def set_link_types(self, types: list[LinkType]) -> None:
        """The link types \\ offers; a [[link]] written with the name of none is underlined."""
        self.link_types = types
        self._type_choices = type_names.type_choices(types)
        on_highlight = theme.current().q("on_highlight")
        self._type_icons = {lt.id: type_icon(lt, selected=on_highlight) for lt in types}
        known = set(link_type_tokens(types))
        if known != self.highlighter.type_names:
            self.highlighter.type_names = known
            self.recolour()

    # --- [[ and \\ completion -------------------------------------------------

    def _link_prefix(self) -> str | None:
        cursor = self.textCursor()
        line = cursor.block().text()
        block = line[: index_at_utf16(utf16_offsets(line), cursor.positionInBlock())]
        start = block.rfind("[[")
        if start < 0 or "]]" in block[start:]:
            return None
        prefix = block[start + 2 :]
        return prefix if len(prefix) <= 80 and "\n" not in prefix else None

    def _matches(self, typed: str) -> list[tuple[str, str]]:
        """The notes, as (label, link), whose label contains *typed*, ignoring case and accents:
        those that start with it first, then those with a word that does."""
        key = picker_key(typed)
        ranked = []
        for folded, note_id, label, link in self.link_choices:
            at = folded.find(key) if note_id != self.note_id else -1
            if at == 0:
                ranked.append((0, label, link))
            elif at > 0:
                word = any(w.startswith(key) for w in re.split(r"[\W_]+", folded))
                ranked.append((1 if word else 2, label, link))
        ranked.sort(key=lambda r: r[0])  # stable: alphabetical within each group
        return [(label, link) for _rank, label, link in ranked[:MAX_COMPLETIONS]]

    def _maybe_complete(self) -> None:
        prefix = self._link_prefix()
        popup = self.completer.popup()
        chosen = True
        if prefix is not None:
            offers = [
                Offer(label, lambda link=link: self._insert_completion(link))
                for label, link in self._matches(prefix)
            ]
        else:
            offers, chosen = self._type_offers()
        if not offers:
            popup.hide()
            return
        self._offered = offers
        self.matches_model.clear()
        for offer in offers:
            self.matches_model.appendRow(QStandardItem(offer.icon or QIcon(), offer.label))
        rect = self.cursorRect()
        rect.setWidth(max(280, popup.sizeHintForColumn(0) + 30))
        self.completer.complete(rect)
        # The best match starts highlighted, so Enter or Tab takes it.
        popup.setCurrentIndex(self.matches_model.index(0, 0) if chosen else QModelIndex())

    def _typed_type(self) -> str | None:
        """What was typed after the \\ before the caret, or None where it opens no list."""
        cursor = self.textCursor()
        if cursor.hasSelection() or "\\" not in cursor.block().text():
            return None
        return type_names.menu_text(self._text_between(0, cursor.position()))

    def _text_between(self, start: int, end: int) -> str:
        cursor = QTextCursor(self.document())
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        return cursor.selectedText().replace("\u2029", "\n")

    def _type_offers(self) -> tuple[list[Offer], bool]:
        """The link types for what follows the \\, and whether the first starts chosen: only
        one that starts with what was typed (a \\ and Enter is a line break), never the row
        that creates a type."""
        typed = self._typed_type()
        if typed is None or not self._type_choices:
            return [], False
        found = type_names.matching_types(self._type_choices, typed)
        if found:
            offers = [
                Offer(c.label, partial(self._insert_type, c.name), self._type_icons[c.type.id])
                for c in found
            ]
            return offers, type_names.begins(found[0], typed)
        if self.create_type is None or not type_names.creatable(typed):
            return [], False
        text = _("Create link type “{name}”…").format(name=type_names.label_of(typed))
        return [Offer(text, partial(self._create_typed, typed), icons.icon("add"))], False

    def _create_typed(self, typed: str) -> None:
        """Ask for a new type called as *typed* and write it; once the list has closed, for a
        window can't open on top of it."""

        def create() -> None:
            name = self.create_type(typed)
            if name and self._typed_type() == typed:
                self._insert_type(name)

        QTimer.singleShot(0, self, create)

    def _insert_type(self, name: str) -> None:
        """Write name::[[ over the \\ and what follows it; the list of notes opens next. A
        link that is already there takes the type: only name:: is written before it."""
        typed = self._typed_type()
        if typed is None:
            return
        cursor = self.textCursor()
        block = cursor.block()
        rest = self._text_between(cursor.position(), block.position() + block.length() - 1)
        start = cursor.position() - utf16_offsets(typed)[-1] - 1
        cursor.setPosition(start, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(name + type_names.link_tail(rest))
        self.setTextCursor(cursor)
        QTimer.singleShot(0, self, self._maybe_complete)  # a click closes the list after this

    def _insert_completion(self, link: str) -> None:
        prefix = self._link_prefix() or ""
        cursor = self.textCursor()
        start = cursor.position() - utf16_offsets(prefix)[-1]
        cursor.setPosition(start, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(link + "]]")
        self.setTextCursor(cursor)

    # --- highlights and several carets -----------------------------------------------

    def set_selection_layer(self, name: str, selections: list) -> None:
        """Show *selections* (extra selections) alongside those of other owners."""
        self._layers[name] = selections
        self.setExtraSelections([s for layer in self._layers.values() for s in layer])

    def add_cursor_at(self, pos: QPoint) -> None:
        """Alt+Shift+click or Alt+click: keep the current caret and add one at *pos* (or take that
        one away)."""
        clicked = self.cursorForPosition(pos)
        where = clicked.position()
        kept = [c for c in self.extra_cursors if c.position() != where]
        if len(kept) != len(self.extra_cursors):  # Alt+click on a caret removes it
            self.extra_cursors = kept
        elif where == self.textCursor().position() and self.extra_cursors:
            self.setTextCursor(self.extra_cursors.pop())  # the main one too: the last added leads
        elif where != self.textCursor().position():
            self.extra_cursors.append(QTextCursor(self.textCursor()))
            self.setTextCursor(clicked)
        self._show_extra_cursors()

    def clear_extra_cursors(self) -> None:
        if self.extra_cursors:
            self.extra_cursors = []
            self._show_extra_cursors()

    def _show_extra_cursors(self) -> None:
        colour = QColor(theme.current().highlight)
        colour.setAlphaF(0.3)
        selections = []
        for cursor in self.extra_cursors:
            if cursor.hasSelection():
                selection = QTextEdit.ExtraSelection()
                selection.cursor = cursor
                selection.format.setBackground(colour)
                selections.append(selection)
        self.set_selection_layer("carets", selections)
        self.viewport().update()

    _MOVES = {
        Qt.Key.Key_Left: QTextCursor.MoveOperation.Left,
        Qt.Key.Key_Right: QTextCursor.MoveOperation.Right,
        Qt.Key.Key_Up: QTextCursor.MoveOperation.Up,
        Qt.Key.Key_Down: QTextCursor.MoveOperation.Down,
        Qt.Key.Key_Home: QTextCursor.MoveOperation.StartOfLine,
        Qt.Key.Key_End: QTextCursor.MoveOperation.EndOfLine,
    }

    def _multi_key(self, event) -> bool:
        """Apply a key press at every caret; False lets the editor handle it as usual."""
        key, mods = event.key(), event.modifiers()
        if key == Qt.Key.Key_Escape:
            self.clear_extra_cursors()
            return True
        if mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier):
            if key not in (Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Shift):
                self.clear_extra_cursors()  # shortcuts act on the main caret only
            return False
        text = event.text()
        typing = bool(text) and (text.isprintable() or text == "\t") and key not in self._MOVES
        if not (
            typing
            or key in self._MOVES
            or key in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete, Qt.Key.Key_Return, Qt.Key.Key_Enter)
        ):
            return False
        main = QTextCursor(self.textCursor())
        cursors = [main, *self.extra_cursors]
        keep = (
            QTextCursor.MoveMode.KeepAnchor
            if mods & Qt.KeyboardModifier.ShiftModifier
            else QTextCursor.MoveMode.MoveAnchor
        )
        main.beginEditBlock()  # one undo for the edit at every caret
        for cursor in cursors:
            self._caret_key(cursor, key, text, keep)
        main.endEditBlock()
        self.setTextCursor(main)
        seen = {main.position()}
        self.extra_cursors = []
        for cursor in cursors[1:]:  # carets that ran into each other become one
            if cursor.position() not in seen:
                seen.add(cursor.position())
                self.extra_cursors.append(cursor)
        self._show_extra_cursors()
        self.ensureCursorVisible()
        return True

    def _caret_key(self, cursor: QTextCursor, key, text: str, keep) -> None:
        """One caret's part of a key press: move, delete or type."""
        if key in self._MOVES:
            cursor.movePosition(self._MOVES[key], keep)
        elif key == Qt.Key.Key_Backspace:
            cursor.deletePreviousChar()
        elif key == Qt.Key.Key_Delete:
            cursor.deleteChar()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            cursor.insertText("\n")
        else:
            cursor.insertText(text)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if not self.extra_cursors:
            return
        painter = QPainter(self.viewport())
        colour = self.palette().text().color()
        for cursor in self.extra_cursors:
            rect = self.cursorRect(cursor)
            painter.fillRect(rect.left(), rect.top(), 2, rect.height(), colour)
        painter.end()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if self.extra_cursors and not self.completer.popup().isVisible():
            if self._multi_key(event):
                return
        popup = self.completer.popup()
        if popup.isVisible() and event.key() in (
            Qt.Key.Key_Enter,
            Qt.Key.Key_Return,
            Qt.Key.Key_Escape,
            Qt.Key.Key_Tab,
        ):
            if popup.currentIndex().isValid() or event.key() == Qt.Key.Key_Escape:
                event.ignore()
                return
            popup.hide()  # nothing chosen in it: the key is for the text
        if self._editing_key(event):
            return
        if (
            event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down)
            and not self.extra_cursors
            and not event.modifiers()
            & ~(Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.KeypadModifier)
            and self._snap_line_edge(event.key() == Qt.Key.Key_Down, event.modifiers())
        ):
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.modifiers():
            self._continue_list()
            return
        if event.key() == Qt.Key.Key_Control:
            self._update_link_cursor(Qt.KeyboardModifier.ControlModifier)
        super().keyPressEvent(event)

    def _editing_key(self, event) -> bool:
        """Bold, italics, indenting and moving lines; True if *event* was one of them."""
        if event.matches(QKeySequence.StandardKey.Bold):
            self.toggle_emphasis("**")
        elif event.matches(QKeySequence.StandardKey.Italic):
            self.toggle_emphasis("*")
        elif event.text() in ("*", "_") and self.textCursor().hasSelection():
            self.toggle_emphasis(event.text())  # Shift+8 and Shift+_ wrap the selection
        elif event.key() == Qt.Key.Key_Tab and self.textCursor().hasSelection():
            self.prefix_lines("    ")  # Tab indents the selected lines one level
        elif event.key() == Qt.Key.Key_Backtab:
            self.outdent_lines()
        elif (
            event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down)
            and event.modifiers() == Qt.KeyboardModifier.AltModifier
        ):
            self.move_lines(event.key() == Qt.Key.Key_Up)
        else:
            return False
        return True

    def keyReleaseEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Control:
            self._update_link_cursor(Qt.KeyboardModifier.NoModifier)
        super().keyReleaseEvent(event)

    # --- Ctrl+click links -------------------------------------------------------

    def link_at(self, pos: QPoint) -> tuple[str, str] | None:
        """The link under a viewport position: ("note", title), ("url", href) or ("tag", tag)."""
        found = self._line_at(pos)
        return _link_in_line(*found) if found else None

    def _line_at(self, pos: QPoint) -> tuple[str, int] | None:
        """The line under a viewport position and the column in it, if it is on the text."""
        cursor = self.cursorForPosition(pos)
        rect = self.cursorRect(cursor)
        if not rect.top() <= pos.y() <= rect.bottom():
            return None  # below the last line
        col = self._column_under(cursor, pos.x())
        if col is None:
            return None
        text = cursor.block().text()
        return text, index_at_utf16(utf16_offsets(text), col)

    def _column_under(self, gap: QTextCursor, x: int) -> int | None:
        """The column of the character under *x*, given the gap between characters nearest to
        it (what cursorForPosition finds): the one before or after it, whichever lies on x's
        side, which in right-to-left text is the other way round."""
        here = self.cursorRect(gap)
        for move in (
            QTextCursor.MoveOperation.PreviousCharacter,
            QTextCursor.MoveOperation.NextCharacter,
        ):
            other = QTextCursor(gap)
            if not other.movePosition(move) or other.blockNumber() != gap.blockNumber():
                continue
            there = self.cursorRect(other)
            left, right = sorted((here.center().x(), there.center().x()))
            if there.top() == here.top() and left <= x <= right:
                return min(gap.positionInBlock(), other.positionInBlock())
        return None

    def _tip_at(self, pos: QPoint) -> str:
        unknown = self._unknown_at(self.cursorForPosition(pos)) if self._line_at(pos) else None
        if unknown is not None:
            return _(
                "No link type is called “{name}”, so this is a plain related link. "
                "Right-click to create it."
            ).format(name=unknown[2])
        link = self.link_at(pos)
        return self._link_tip(*link) if link else ""

    def _link_tip(self, kind: str, target: str) -> str:
        if kind == "note":
            if self.resolve_note is not None and self.resolve_note(target) is None:
                return _("No note called “{title}” yet. Ctrl+click to create it.").format(
                    title=target
                )
            return _("Ctrl+click to open “{title}”").format(title=target)
        if kind == "tag":
            return _("Ctrl+click to list the notes tagged #{tag}").format(tag=target)
        path = local_file_path(target)
        if path:
            return _("Ctrl+click to show {name} in your file manager").format(
                name=ntpath.basename(path) or path
            )
        return _("Ctrl+click to open {link}").format(link=target)

    def _update_link_cursor(self, modifiers) -> None:
        pos = self.viewport().mapFromGlobal(QCursor.pos())
        over = (
            bool(modifiers & Qt.KeyboardModifier.ControlModifier)
            and self.viewport().rect().contains(pos)
            and self.link_at(pos) is not None
        )
        self.viewport().setCursor(
            Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.IBeamCursor
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        left = event.button() == Qt.MouseButton.LeftButton
        mods = event.modifiers()
        if (
            left
            and mods & Qt.KeyboardModifier.AltModifier
            and not mods & Qt.KeyboardModifier.ControlModifier
        ):
            self.add_cursor_at(event.position().toPoint())
            event.accept()
            return
        if left:
            self.clear_extra_cursors()  # a plain click goes back to one caret
        if left and mods & Qt.KeyboardModifier.ControlModifier:
            self._pressed_link = self.link_at(event.position().toPoint())
            if self._pressed_link is not None:
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        link, self._pressed_link = self._pressed_link, None
        if link is not None:
            if link == self.link_at(event.position().toPoint()):
                self.linkActivated.emit(*link)
            event.accept()
            return
        super().mouseReleaseEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self.caretPlaced.emit()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        super().mouseMoveEvent(event)
        if not event.buttons():
            self._update_link_cursor(event.modifiers())

    def viewportEvent(self, event) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.ToolTip:
            tip = self._tip_at(event.pos())
            if tip:
                QToolTip.showText(event.globalPos(), plain(tip), self.viewport())
            else:
                QToolTip.hideText()
            return True
        return super().viewportEvent(event)

    def _snap_line_edge(self, down: bool, modifiers) -> bool:
        """Down on the last line puts the caret at the end of the line, Up on the first one
        at its start (Qt leaves the caret where it is; a wrapped line counts visual lines,
        so only its true edge snaps). True when the press was handled."""
        probe = QTextCursor(self.textCursor())
        probe.movePosition(
            QTextCursor.MoveOperation.Down if down else QTextCursor.MoveOperation.Up,
            QTextCursor.MoveMode.KeepAnchor
            if modifiers & Qt.KeyboardModifier.ShiftModifier
            else QTextCursor.MoveMode.MoveAnchor,
        )
        if probe.position() != self.textCursor().position():
            return False
        cursor = self.textCursor()
        cursor.movePosition(
            QTextCursor.MoveOperation.EndOfLine if down else QTextCursor.MoveOperation.StartOfLine,
            QTextCursor.MoveMode.KeepAnchor
            if modifiers & Qt.KeyboardModifier.ShiftModifier
            else QTextCursor.MoveMode.MoveAnchor,
        )
        self.setTextCursor(cursor)
        self.ensureCursorVisible()
        return True

    def _continue_list(self) -> None:
        cursor = self.textCursor()
        line = cursor.block().text()
        m = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(\[[ xX]\]\s+)?(.*)$", line)
        if not m:
            cursor.insertText("\n")
            return
        if not m.group(4).strip():  # empty item ends the list
            cursor.movePosition(
                QTextCursor.MoveOperation.StartOfBlock, QTextCursor.MoveMode.KeepAnchor
            )
            cursor.removeSelectedText()
            cursor.insertText("\n")
            return
        marker = m.group(2)
        if marker[0].isdigit():
            marker = f"{int(marker[:-1]) + 1}{marker[-1]}"
        box = "[ ] " if m.group(3) else ""  # a new checklist item starts unchecked
        cursor.insertText(f"\n{m.group(1)}{marker} {box}")

    # --- images in the text -----------------------------------------------------

    def asset_at(self, pos: QPoint) -> str | None:
        """The asset name of the ![image](asset:…) under a viewport position, if any."""
        cursor = self.cursorForPosition(pos)
        text = cursor.block().text()
        col = index_at_utf16(utf16_offsets(text), cursor.positionInBlock())
        for m in _ASSET_IMAGE_RE.finditer(text):
            if m.start() <= col <= m.end():
                return m.group(1)
        return None

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        keyboard = event.reason() == QContextMenuEvent.Reason.Keyboard
        self.context_menu(event.pos(), keyboard).exec(event.globalPos())

    def context_menu(self, pos: QPoint, keyboard: bool = False) -> QMenu:
        """The menu for a right-click at *pos*, or for the menu key (*keyboard*), which is
        about where the caret is."""
        menu = self.createStandardContextMenu(pos)
        self._add_type_actions(menu, self.textCursor() if keyboard else self.cursorForPosition(pos))
        asset = self.asset_at(pos)
        if asset and self.image_actions:
            menu.addSeparator()
            for text, callback in self.image_actions(asset):
                menu.addAction(text, callback)
        return menu

    # --- link types written with a name that none has -------------------------------

    def _unknown_at(self, cursor: QTextCursor) -> tuple[int, int, str] | None:
        """The underlined name at *cursor*: where it is in the document, and the name."""
        block = cursor.block()
        known = self.highlighter.type_names
        if known is None or block.userState() == 1:  # in a code block
            return None
        text = block.text()
        at = utf16_offsets(text)
        unknown = type_names.unknown_at(text, index_at_utf16(at, cursor.positionInBlock()), known)
        if unknown is None:
            return None
        start, end = block.position() + at[unknown.start], block.position() + at[unknown.end]
        return start, end, unknown.name

    def _add_type_actions(self, menu: QMenu, cursor: QTextCursor) -> None:
        """For an unknown link type: change it to the one it looks like, or create it."""
        unknown = self._unknown_at(cursor)
        if unknown is None:
            return
        start, end, name = unknown
        actions = []
        if close := type_names.closest_type(name, self.link_types):
            change = QAction(_("Change to “{name}”").format(name=close.label), menu)
            change.triggered.connect(lambda: self._rename_type(start, end, name, close.name))
            actions.append(change)
        if self.create_type is not None:
            label = type_names.label_of(name)
            create = QAction(_("Create link type “{name}”…").format(name=label), menu)
            create.triggered.connect(
                lambda: self._rename_type(start, end, name, self.create_type(name))
            )
            actions.append(create)
        if not actions:
            return
        first = menu.actions()[0] if menu.actions() else None
        menu.insertActions(first, actions)
        menu.insertSeparator(first)

    def _rename_type(self, start: int, end: int, old: str, new: str | None) -> None:
        """Write *new* over the link type *old* at that place, if it is still there."""
        if not new or self._text_between(start, end) != old:
            return
        if slugify_type(old) in self.highlighter.type_names:  # created under the name written
            return
        cursor = self.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(new)

    # --- formatting helpers ---------------------------------------------------

    def toggle_emphasis(self, marker: str) -> None:
        """Make the selected text bold (marker "**") or italic ("*"), or plain again if it
        already is, like the buttons in a word processor. Each line is formatted on its own,
        since Markdown can't carry bold across lines; spaces and list, heading or quote marks
        at the edges stay outside the markers, or the Markdown wouldn't work. The text stays
        selected, so bold and italics can be combined."""
        cursor = self.textCursor()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        size = len(marker)
        if start == end:
            self._toggle_empty_emphasis(cursor, marker)
            return
        parts = self._emphasis_parts(start, end, size)
        if not parts:
            return
        selected = _apply_emphasis(cursor, parts, marker)
        last, first = selected[0], selected[-1]
        start = first[0].position() + utf16_offsets(first[0].text())[first[1]]
        end = last[0].position() + utf16_offsets(last[0].text())[last[2]]
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(cursor)

    def _toggle_empty_emphasis(self, cursor: QTextCursor, marker: str) -> None:
        """With nothing selected: a pair of markers to type between, or the pair taken out."""
        size, here = len(marker), cursor.position()
        text = cursor.block().text()
        col = index_at_utf16(utf16_offsets(text), cursor.positionInBlock())
        # Positions, not Left and Right: in right-to-left text those go the other way.
        if col >= size and text[col - size : col + size] == marker * 2:
            cursor.setPosition(here - size)
            cursor.setPosition(here + size, QTextCursor.MoveMode.KeepAnchor)
            cursor.removeSelectedText()  # pressed twice: take the empty markers back out
        else:
            cursor.insertText(marker * 2)
            cursor.setPosition(here + size)
        self.setTextCursor(cursor)

    def _emphasis_parts(self, start: int, end: int, size: int) -> list:
        """For each line of the selection with text in it: (block, start, end in the block, the
        emphasis right around it, the longer emphasis it is part of)."""
        parts = []
        block = self.document().findBlock(start)
        while block.isValid() and block.position() <= end:
            text = block.text()
            qt = utf16_offsets(text)
            marks = len(_LINE_MARKS_RE.match(text).group(0))
            a = max(index_at_utf16(qt, start - block.position()), marks)
            b = index_at_utf16(qt, end - block.position())
            while a < b and text[a].isspace():
                a += 1
            while b > a and text[b - 1].isspace():
                b -= 1
            if a < b:
                found = _emphasis_around(text, a, b, size)
                # Part of a longer bold or italic stretch: pressing the button takes it off
                # that part, like a word processor (instead of nesting a second one).
                inside = None if found else _enclosing_emphasis(text, a, b, size)
                parts.append((block, a, b, found, inside))
            block = block.next()
        return parts

    def wrap_selection(self, before: str, after: str | None = None) -> None:
        after = before if after is None else after
        cursor = self.textCursor()
        text = cursor.selectedText()
        cursor.insertText(f"{before}{text}{after}")
        if not text:
            cursor.setPosition(cursor.position() - utf16_offsets(after)[-1])
            self.setTextCursor(cursor)

    def prefix_lines(self, prefix: str) -> None:
        cursor = self.textCursor()
        start, end = sorted((cursor.selectionStart(), cursor.selectionEnd()))
        cursor.setPosition(start)
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        cursor.beginEditBlock()
        while True:
            cursor.insertText(prefix)
            end += len(prefix)
            if (
                not cursor.movePosition(QTextCursor.MoveOperation.NextBlock)
                or cursor.position() > end
            ):
                break
        cursor.endEditBlock()

    def outdent_lines(self) -> None:
        """Shift+Tab: take one indent level (a tab or up to four spaces) off every line
        the selection touches."""
        cursor = self.textCursor()
        start, end = sorted((cursor.selectionStart(), cursor.selectionEnd()))
        last_number = self.document().findBlock(end).blockNumber()
        cursor.beginEditBlock()
        block = self.document().findBlock(start)
        while block.isValid() and block.blockNumber() <= last_number:
            m = re.match(r"\t| {1,4}", block.text())
            if m:
                cursor.setPosition(block.position())
                cursor.setPosition(block.position() + m.end(), QTextCursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
            block = block.next()
        cursor.endEditBlock()

    def move_lines(self, up: bool) -> None:
        """Alt+Up / Alt+Down: carry the caret's line — or the selected lines — past the
        neighbouring line, the caret and any selection going with them."""
        cursor = self.textCursor()
        start, end = sorted((cursor.selectionStart(), cursor.selectionEnd()))
        first, last = self.document().findBlock(start), self.document().findBlock(end)
        neighbour = first.previous() if up else last.next()
        if not neighbour.isValid():
            return
        lines = [
            self.document().findBlockByNumber(n)
            for n in range(first.blockNumber(), last.blockNumber() + 1)
        ]
        before = [b.position() for b in lines]
        edited = QTextCursor(self.document())
        edited.beginEditBlock()

        def swap(above, below):
            # In-block text replacement only: no block is ever split, so both handles
            # keep pointing at their lines and their lengths stay readable.
            for block, text in ((above, below.text()), (below, above.text())):
                edited.setPosition(block.position())
                edited.setPosition(
                    block.position() + block.length() - 1, QTextCursor.MoveMode.KeepAnchor
                )
                edited.insertText(text)

        if up:  # the neighbour's text bubbles down; each selected line goes one up
            swap(neighbour, lines[0])
            for k in range(len(lines) - 1):
                swap(lines[k], lines[k + 1])
        else:  # it bubbles up; each selected line goes one down
            swap(lines[-1], neighbour)
            for k in range(len(lines) - 1, 0, -1):
                swap(lines[k - 1], lines[k])
        edited.endEditBlock()

        def moved(pos: int, k: int) -> int:  # where that column sits after the exchange
            if up:
                to = neighbour if k == 0 else lines[k - 1]
            else:
                to = neighbour if k + 1 == len(lines) else lines[k + 1]
            return to.position() + (pos - before[k])

        cursor.setPosition(moved(start, 0))
        cursor.setPosition(moved(end, len(lines) - 1), QTextCursor.MoveMode.KeepAnchor)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def insert_block(self, text: str) -> None:
        cursor = self.textCursor()
        if cursor.positionInBlock() > 0:
            text = "\n" + text
        cursor.insertText(text)
        self.setTextCursor(cursor)
        self.setFocus()

    # --- images -----------------------------------------------------------------

    def canInsertFromMimeData(self, source) -> bool:  # noqa: N802
        # Must be a real bool: handing Qt a list makes it reject every dropped file.
        return bool(
            source.hasImage() or self._local_files(source) or super().canInsertFromMimeData(source)
        )

    def insertFromMimeData(self, source) -> None:  # noqa: N802
        files = self._local_files(source)
        if files:  # images are copied into the vault; other files are linked where they are
            for path in files:
                if path.lower().endswith(_IMAGE_SUFFIXES):
                    self._insert_image_file(path)
                else:
                    self.insert_file_link(path)
            return
        if source.hasImage():
            image = source.imageData()
            if isinstance(image, QByteArray):  # some sources hand over the encoded bytes
                image = QImage.fromData(image)
            elif hasattr(image, "toImage"):  # a QPixmap
                image = image.toImage()
            if not isinstance(image, QImage) or image.isNull():
                # Offered but empty: the program that copied it has quit and nothing kept the
                # picture (Spectacle's background copy on Plasma). Say so, not "unsupported".
                self.imageError.emit(
                    _("The image on the clipboard could not be read. Copy it again, then paste.")
                )
                return
            data = QByteArray()
            buffer = QBuffer(data)
            buffer.open(QIODevice.OpenModeFlag.WriteOnly)
            image.save(buffer, "PNG")
            self._insert_image_bytes(bytes(data), "pasted.png")
            return
        super().insertFromMimeData(source)

    @staticmethod
    def _local_files(source) -> list[str]:
        if not source.hasUrls():
            return []
        return [u.toLocalFile() for u in source.urls() if u.isLocalFile() and u.toLocalFile()]

    def insert_file_link(self, path: str) -> bool:
        """Insert [name](file:///…) for a file on a local drive; False if it can't be linked."""
        local = local_file_path(path)
        if local is None:
            self.fileLinkError.emit(_("Only files on this computer's drives can be linked."))
            return False
        name = re.sub(r"[\[\]]", "", ntpath.basename(local))[:120] or local
        self.textCursor().insertText(f"[{name}]({file_url(local)})")
        self.setFocus()
        return True

    def _insert_image_file(self, path: str) -> None:
        try:
            with open(path, "rb") as fh:
                data = fh.read(25 * 1024 * 1024 + 1)
        except OSError as exc:
            self.imageError.emit(str(exc))
            return
        self._insert_image_bytes(data, path.replace("\\", "/").rsplit("/", 1)[-1])

    def _insert_image_bytes(self, data: bytes, name: str) -> None:
        try:
            asset = self.store_image(data, name)
        except ValueError as exc:  # UnsafeInputError is a ValueError
            self.imageError.emit(str(exc))
            return
        alt = re.sub(r"[\[\]]", "", name.rsplit(".", 1)[0])[:60]
        self.insert_block(f"![{alt}](asset:{asset})\n")
