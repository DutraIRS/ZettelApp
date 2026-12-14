"""The drawing pad: ink drawn with the mouse becomes a picture cropped to it, on white paper."""

# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import window  # noqa: E402, F401


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("ZETTELAPP_SETTINGS_FILE", str(tmp_path / "settings.ini"))
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication(["test"])


def _canvas():
    from zettelapp.ui.scribble import Canvas

    canvas = Canvas()
    canvas.resize(400, 300)
    canvas.show()
    return canvas


def _drag(widget, points):
    """Press the left button at the first point, move through the rest, let go at the last."""
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication

    left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    steps = [(QEvent.Type.MouseButtonPress, points[0], left, left)]
    steps += [(QEvent.Type.MouseMove, p, none, left) for p in points[1:]]
    steps.append((QEvent.Type.MouseButtonRelease, points[-1], left, none))
    for kind, (x, y), button, held in steps:
        point = QPointF(x, y)
        event = QMouseEvent(
            kind, point, widget.mapToGlobal(point), button, held, Qt.KeyboardModifier.NoModifier
        )
        QApplication.sendEvent(widget, event)


def test_a_drawing_becomes_a_png_cropped_to_its_ink(app):
    from PySide6.QtGui import QColor, QImage

    from zettelapp.core.security import sniff_image_type
    from zettelapp.ui.scribble import MARGIN, png_bytes

    canvas = _canvas()
    canvas.colour, canvas.width = QColor("#d93025"), 4.0
    _drag(canvas, [(100, 100), (150, 120), (200, 100)])
    assert len(canvas.strokes) == 1 and canvas.has_ink()
    picture = canvas.picture()
    # 100 px of line, 2 px of pen either side, a pixel of slack, and the margin
    assert abs(picture.width() - (100 + 2 * (3 + MARGIN))) <= 2
    assert picture.pixelColor(0, 0) == QColor("white")
    middle = picture.pixelColor(picture.width() // 2, 20 + 3 + MARGIN - 1)
    assert middle.red() > 180 and middle.green() < 120  # the red line, not paper
    data = png_bytes(picture)
    assert sniff_image_type(data) == "png" and not QImage.fromData(data).isNull()


def test_undo_redo_and_clear(app):
    canvas = _canvas()
    _drag(canvas, [(10, 10), (60, 60)])
    _drag(canvas, [(80, 10), (120, 60)])
    assert len(canvas.strokes) == 2 and canvas.can_undo() and not canvas.can_redo()
    canvas.undo()
    assert len(canvas.strokes) == 1 and canvas.can_redo()
    canvas.redo()
    assert len(canvas.strokes) == 2 and not canvas.can_redo()
    canvas.clear()
    assert canvas.strokes == () and not canvas.has_ink() and canvas.picture() is None
    canvas.undo()  # clearing can be undone too
    assert len(canvas.strokes) == 2
    canvas.undo()
    _drag(canvas, [(30, 200), (90, 220)])  # drawing anew forgets what was undone
    assert not canvas.can_redo()


def test_the_eraser_alone_draws_nothing_and_erases_ink(app):
    from PySide6.QtGui import QColor

    from zettelapp.ui.scribble import ERASER

    canvas = _canvas()
    canvas.tool = ERASER
    _drag(canvas, [(10, 10), (100, 100)])
    assert not canvas.has_ink() and canvas.picture() is None
    canvas.tool = "pen"
    canvas.colour, canvas.width = QColor("black"), 8.0
    _drag(canvas, [(50, 150), (250, 150)])
    canvas.tool = ERASER
    _drag(canvas, [(150, 120), (150, 180)])  # across the middle of the line
    picture = canvas.picture()
    assert picture.pixelColor(picture.width() // 2, picture.height() // 2) == QColor("white")
    assert picture.pixelColor(picture.width() // 4, picture.height() // 2).lightness() < 60


def test_pressure_thickens_only_the_pen(app):
    from PySide6.QtGui import QColor

    from zettelapp.ui.scribble import HIGHLIGHTER, PEN, WIDE, Stroke

    pen = Stroke(PEN, QColor("black"), 4.0)
    assert pen.line_width(0.1) < pen.line_width(0.5) < pen.line_width(1.0) == 4.0
    marker = Stroke(HIGHLIGHTER, QColor("yellow"), 4.0)
    assert marker.line_width(0.1) == marker.line_width(1.0) == 4.0 * WIDE


def test_the_dialog_remembers_the_pen_and_asks_before_discarding(app, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from zettelapp.ui.scribble import ERASER, HIGHLIGHTER, PEN, ScribbleDialog

    dialog = ScribbleDialog(None)
    assert not dialog.insert_button.isEnabled()
    next(b for b in dialog.tool_group.buttons() if b.property("value") == HIGHLIGHTER).click()
    next(b for b in dialog.colour_group.buttons() if b.property("value") == "#1a73e8").click()
    next(b for b in dialog.width_group.buttons() if b.property("value") == 8.0).click()
    _drag(dialog.canvas, [(20, 20), (200, 20)])
    assert dialog.insert_button.isEnabled() and dialog.canvas.strokes[0].tool == HIGHLIGHTER
    asked = []
    monkeypatch.setattr(
        QMessageBox, "question", lambda *a: asked.append(a) or QMessageBox.StandardButton.No
    )
    dialog.reject()
    assert asked
    assert dialog.canvas.strokes  # kept: the user said no
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.StandardButton.Yes)
    dialog.reject()
    again = ScribbleDialog(None)
    canvas = again.canvas
    assert (canvas.tool, canvas.colour.name(), canvas.width) == (HIGHLIGHTER, "#1a73e8", 8.0)
    assert again.colour_group.checkedButton().property("value") == "#1a73e8"
    again.canvas.tool = ERASER
    again.done(0)
    assert ScribbleDialog(None).canvas.tool == PEN  # a blank page has nothing to erase


def test_insert_drawing_puts_the_picture_in_the_note(window, monkeypatch):
    from PySide6.QtWidgets import QDialog

    from zettelapp.ui import scribble

    note = window.vault.create_note("Sketches", "")
    window.open_note(note.id)

    def draw_and_insert(dialog):
        _drag(dialog.canvas, [(40, 40), (140, 90), (240, 40)])
        dialog._insert()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(scribble.ScribbleDialog, "exec", draw_and_insert)
    window.editor.insert_drawing()
    body = window.editor.body.toPlainText()
    assert "![Drawing](asset:" in body
    asset = body.split("(asset:", 1)[1].split(")", 1)[0]
    assert asset.endswith(".png") and window.vault.asset_path(asset) is not None
