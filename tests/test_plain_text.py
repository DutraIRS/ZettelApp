# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""Text from outside (a synced note's title, an imported file's name) is shown as it is written.
Qt takes text with a tag in it for HTML, and would load the picture it names, from another
computer too: that alone can hand over the user's Windows password hash."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from PySide6 import QtGui  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QHelpEvent, QMouseEvent, QTextDocument  # noqa: E402
from PySide6.QtWidgets import QMessageBox, QToolTip  # noqa: E402

from tests.test_ui_smoke import pump, window  # noqa: F401,E402  (fixtures)
from zettelapp.ui.widgets import InfoBar, label, plain  # noqa: E402

TITLE = '<img src="//server.invalid/share/x.png"> & <b>bold</b>'


def _shown(text: str) -> str:
    """*text* as Qt would show it in a tooltip or a message box; no picture may be in it."""
    if not QtGui.Qt.mightBeRichText(text):
        return text
    document = QTextDocument()
    document.setHtml(text)
    assert "<img" not in document.toHtml()
    return document.toPlainText()


def test_plain_text_is_never_taken_for_html():
    assert plain("A plain title") == "A plain title"
    for text in (TITLE, "&lt;b&gt;", "a  <b>\n b", "<!-- x", "1 < 2"):
        assert _shown(plain(text)) == text


def test_labels_and_messages_show_text_as_written(window):
    assert label(TITLE).textFormat() == Qt.TextFormat.PlainText
    bar = InfoBar(window)
    bar.show_message(TITLE)
    assert bar.text.textFormat() == Qt.TextFormat.PlainText and bar.text.text() == TITLE
    bar.deleteLater()


def test_a_notes_title_is_shown_as_written_wherever_it_is_named(window, monkeypatch):
    evil = window.vault.create_note(TITLE, "nothing")
    here = window.vault.create_note("Here", "")
    window.vault.add_link(here.id, evil.id, "related")
    window.open_note(here.id)
    pump(50)
    tips = [window.side.outgoing.item(i).toolTip() for i in range(window.side.outgoing.count())]
    assert any(TITLE in _shown(tip) for tip in tips)

    from zettelapp.ui.graph2d import NodeItem

    nodes = [item for item in window.graph.view2d.scene().items() if isinstance(item, NodeItem)]
    assert all("<img" not in node.toolTip() for node in nodes)

    asked: list[str] = []
    monkeypatch.setattr(
        QMessageBox, "warning", lambda *args: asked.append(args[2]) or QMessageBox.StandardButton.No
    )
    window.purge_note(evil.id)
    assert TITLE in _shown(asked[0]) and window.vault.get_note(evil.id) is not None


def test_a_link_and_a_chart_name_things_as_written(window, monkeypatch):
    from zettelapp.ui.insights import BarChart

    tips: list[str] = []
    monkeypatch.setattr(QToolTip, "showText", lambda _pos, text, *_rest: tips.append(text))
    body = window.editor.body
    monkeypatch.setattr(body, "link_at", lambda _pos: ("note", TITLE))
    body.viewportEvent(QHelpEvent(QEvent.Type.ToolTip, QPoint(5, 5), QPoint(5, 5)))
    chart = BarChart()
    chart.set_rows([(TITLE, 3, None, None)])
    where = QPointF(10, 12)
    chart.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            where,
            where,
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )
    assert len(tips) == 2 and all(TITLE in _shown(tip) for tip in tips)
    chart.deleteLater()


def test_showing_a_file_never_runs_one(tmp_path, monkeypatch):
    """A path below a program is not in a folder: nothing is opened."""
    from zettelapp import platforms
    from zettelapp.platforms import windows

    program = tmp_path / "program.exe"
    program.write_bytes(b"MZ")
    opened: list[str] = []
    monkeypatch.setattr(windows.os, "startfile", opened.append, raising=False)
    platforms.windows.Windows().reveal(program / "note.txt")
    assert opened == []
    platforms.windows.Windows().reveal(tmp_path / "gone.txt")
    assert opened == [str(tmp_path)]
