# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""The text panel and the reading panel keep each other in view in SPLIT mode."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import pump, window  # noqa: F401,E402  (fixtures)


def _open_split(window):
    note = window.vault.create_note("Sync", "")
    window.open_note(note.id)
    window.editor.set_view_mode(1)  # SPLIT
    body = window.editor.body
    body.setPlainText("\n\n".join(f"Paragraph {i} with some words." for i in range(40)))
    window.editor._edited()
    pump(500)  # the preview refresh timer (350 ms) plus layout
    return body


def test_clicking_the_text_centers_the_preview(window):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QTextCursor
    from PySide6.QtTest import QTest

    body = _open_split(window)
    editor = window.editor
    preview = editor.preview

    # a mouse click reaches the handler (the caret may land on a blank line, which skips)
    placed = []
    body.caretPlaced.connect(lambda: placed.append(True))
    QTest.mouseClick(body.viewport(), Qt.MouseButton.LeftButton)
    assert placed == [True]

    # the handler itself: caret on a late paragraph scrolls the preview to follow
    preview.verticalScrollBar().setValue(0)
    body.setTextCursor(QTextCursor(body.document().findBlockByNumber(78)))
    editor._center_preview_on_caret()
    assert preview.verticalScrollBar().value() > 0

    # the other direction: a click in the preview moves the caret and the text's scroll
    body.verticalScrollBar().setValue(0)
    preview.sourceClicked.emit(20, 0.5)
    assert body.textCursor().block().text().strip() != ""
    assert body.verticalScrollBar().value() > 0
    assert editor._syncing is False  # the handler never leaves the echo lock on


def test_the_same_spot_clicked_twice_is_a_no_op(window):
    body = _open_split(window)
    editor = window.editor

    editor._center_text_on_source(20, 0.5)
    caret = body.textCursor().position()
    scroll = body.verticalScrollBar().value()
    editor._center_text_on_source(20, 0.5)  # the second click on the same word
    assert body.textCursor().position() == caret
    assert body.verticalScrollBar().value() == scroll
    # a different spot in the same paragraph still moves the caret
    editor._source_focus = None
    editor._center_text_on_source(20, 0.9)
    assert body.textCursor().position() != caret or body.verticalScrollBar().value() != scroll


def test_the_echo_guard_keeps_the_click_from_re_centering(window):
    from PySide6.QtGui import QTextCursor

    body = _open_split(window)
    editor = window.editor

    # what the caret echo inside _center_text_on_source sees: the lock on, so no move
    preview_scroll = editor.preview.verticalScrollBar().value()
    editor._syncing = True
    editor._center_preview_on_caret()
    assert editor.preview.verticalScrollBar().value() == preview_scroll
    editor._syncing = False
    body.setTextCursor(QTextCursor(body.document().findBlockByNumber(78)))
    editor._center_preview_on_caret()
    assert editor.preview.verticalScrollBar().value() > preview_scroll


def test_written_block_helpers_roundtrip(window):
    from zettelapp.ui.preview import written_block, written_index

    body = _open_split(window)
    doc = body.document()
    index = written_index(doc, doc.findBlockByNumber(2))
    assert index == 1  # block 1 is the blank line between paragraphs
    assert written_block(doc, index).blockNumber() == 2
    assert written_index(doc, doc.findBlockByNumber(1)) is None  # the blank line
    assert written_block(doc, 10_000) is None
