# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""The text panel and the reading panel keep each other in view in SPLIT mode, word by word."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import pump, window  # noqa: F401,E402  (fixtures)
from zettelapp.core.render import NoteRenderer  # noqa: E402
from zettelapp.core.sourcemap import matching_offset, word_span  # noqa: E402

# --- the pure parts -----------------------------------------------------------------------


def test_a_word_is_matched_by_its_place_among_equal_words():
    source = "Some **bold** and [[20261027153012|alias]] words, then more words here"
    shown = "Some bold and alias words, then more words here"
    second = shown.rindex("words") + 2  # inside the second "words"
    column = matching_offset(shown, second, source)
    assert source[column - 2 : column + 3] == "words" and column > source.index("more")
    # and back
    assert matching_offset(source, column, shown) == second
    # markup in front of a word doesn't shift it
    assert source[matching_offset(shown, shown.index("bold"), source) :].startswith("bold**")


def test_without_a_matching_word_the_share_of_the_line_is_kept():
    assert matching_offset("abc def", 7, "xyz") == 3
    assert matching_offset("", 0, "text") == 0
    assert matching_offset("text", 2, "") == 0


def test_word_span():
    assert word_span("say hello there", 6) == (4, 9)
    assert word_span("say hello there", 9) == (4, 9)  # at its end, still the word
    assert word_span("a  b", 2) == (2, 2)  # between words: none


def test_source_line_anchors_only_when_asked():
    renderer = NoteRenderer(resolve=lambda target: None, math_href=lambda latex, d: "math:x")
    text = (
        "# Head\n\none\ntwo **bold**\n\n$$\na+b\n$$\n\nafter\n\n- item\n\n```\ncode 1\ncode 2\n```"
    )
    html = renderer.render(text, source_lines=True)
    for line in (0, 2, 3, 5, 7, 9, 11, 14, 15):
        assert f'<a name="zl-{line}"></a>' in html, line
    assert 'class="picture"' in html  # the formula alone in its paragraph is still centred
    assert "zl-" not in renderer.render(text)  # exports and cards never carry them


# --- the panels -----------------------------------------------------------------------------


def _open_split(window, text=None):
    note = window.vault.create_note("Sync", "")
    window.open_note(note.id)
    window.editor.set_view_mode(1)  # SPLIT
    body = window.editor.body
    body.setPlainText(text or "\n\n".join(f"Paragraph {i} with some words." for i in range(40)))
    window.editor._edited()
    pump(500)  # the preview refresh timer (350 ms) plus layout
    return body


def _shown_position(preview, word, nth=0):
    """The document position of the nth occurrence of *word* in the preview."""
    text = preview.document().toPlainText()
    at = -1
    for _ in range(nth + 1):
        at = text.index(word, at + 1)
    return at


def test_clicking_the_text_centers_the_same_word_in_the_preview(window):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextCursor
    from PySide6.QtTest import QTest

    body = _open_split(window)
    editor = window.editor
    preview = editor.preview

    placed = []
    body.caretPlaced.connect(lambda: placed.append(True))
    QTest.mouseClick(body.viewport(), Qt.MouseButton.LeftButton)
    assert placed == [True]

    preview.verticalScrollBar().setValue(0)
    block = body.document().findBlockByNumber(60)  # "Paragraph 30 with some words."
    cursor = QTextCursor(block)
    cursor.setPosition(block.position() + block.text().index("words"))
    body.setTextCursor(cursor)
    editor._center_preview_on_caret()
    shown = QTextCursor(preview.document())
    shown.setPosition(_shown_position(preview, "Paragraph 30") + len("Paragraph 30 with some "))
    rect = preview.cursorRect(shown)
    assert abs(rect.center().y() - preview.viewport().height() // 2) <= rect.height()


def test_a_click_in_the_preview_puts_the_caret_on_that_word(window):
    body = _open_split(window, "intro\n\n" + "one two three two one\n" * 30)
    editor = window.editor
    preview = editor.preview
    position = _shown_position(preview, "two", nth=2 * 20 + 1)  # line 22's second "two"
    spot = preview.source_spot(position + 1)
    assert spot is not None and spot[0] == 22
    body.verticalScrollBar().setValue(0)
    preview.sourceClicked.emit(*spot)
    caret = body.textCursor()
    assert caret.blockNumber() == 22
    assert word_span(caret.block().text(), caret.positionInBlock()) == (14, 17)  # the 2nd "two"
    assert body.verticalScrollBar().value() > 0
    assert editor._syncing is False  # the handler never leaves the echo lock on


def test_the_same_word_clicked_twice_is_a_no_op(window):
    body = _open_split(window)
    editor = window.editor
    preview = editor.preview
    position = _shown_position(preview, "Paragraph 20")
    preview.sourceClicked.emit(*preview.source_spot(position + 2))
    caret = body.textCursor().position()
    scroll = body.verticalScrollBar().value()
    # a second click a little further into the same word: nothing moves
    preview.sourceClicked.emit(*preview.source_spot(position + 6))
    assert body.textCursor().position() == caret
    assert body.verticalScrollBar().value() == scroll
    # another word does move the caret
    preview.sourceClicked.emit(*preview.source_spot(position + len("Paragraph 20 with ")))
    assert body.textCursor().position() != caret
    # and the same word again, once scrolled out of view, is brought back
    preview.sourceClicked.emit(*preview.source_spot(position + 2))
    body.verticalScrollBar().setValue(0)
    preview.sourceClicked.emit(*preview.source_spot(position + 2))
    assert body.verticalScrollBar().value() > 0


def test_the_echo_guard_keeps_the_click_from_re_centering(window):
    from PySide6.QtGui import QTextCursor

    body = _open_split(window)
    editor = window.editor

    preview_scroll = editor.preview.verticalScrollBar().value()
    editor._syncing = True
    editor._center_preview_on_caret()
    assert editor.preview.verticalScrollBar().value() == preview_scroll
    editor._syncing = False
    body.setTextCursor(QTextCursor(body.document().findBlockByNumber(78)))
    editor._center_preview_on_caret()
    assert editor.preview.verticalScrollBar().value() > preview_scroll


def test_a_blank_line_follows_the_line_before_it(window):
    from PySide6.QtGui import QTextCursor

    body = _open_split(window)
    editor = window.editor
    body.setTextCursor(QTextCursor(body.document().findBlockByNumber(61)))  # a blank line
    editor._center_preview_on_caret()
    first = editor.preview.verticalScrollBar().value()
    body.setTextCursor(QTextCursor(body.document().findBlockByNumber(60)))
    editor._center_preview_on_caret()
    assert abs(editor.preview.verticalScrollBar().value() - first) < 40


def test_a_click_after_emoji_still_puts_the_caret_on_that_word(window):
    lead = "\U0001f600" * 12  # two units each to Qt, one character each to Python
    body = _open_split(window, "intro\n\n" + f"{lead} alpha beta gamma\n" * 5)
    preview = window.editor.preview
    clicked = preview.document().find("gamma").selectionStart() + 1  # Qt's own position
    spot = preview.source_spot(clicked)
    assert spot is not None and spot[1][spot[2] :].startswith("amma")
    preview.sourceClicked.emit(*spot)
    caret = body.textCursor()
    caret.select(caret.SelectionType.WordUnderCursor)
    assert caret.selectedText() == "gamma"
