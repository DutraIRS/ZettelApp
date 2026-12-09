"""A drawing pad: freehand ink with a pen, a highlighter and an eraser, put into the note as a
PNG picture cropped to what was drawn, on white paper so it reads the same in every theme.

A pen tablet's pressure thickens the pen's line, and the stylus's eraser end erases."""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QKeySequence,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QPointingDevice,
    QResizeEvent,
    QShortcut,
    QTabletEvent,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QMessageBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from zettelapp import settings
from zettelapp.i18n import N_, _
from zettelapp.ui import theme
from zettelapp.ui.widgets import place_dialog, save_dialog_place, tool_button

PEN, HIGHLIGHTER, ERASER = "pen", "highlighter", "eraser"
COLOURS = (
    ("#202124", N_("Black")),
    ("#1a73e8", N_("Blue")),
    ("#d93025", N_("Red")),
    ("#188038", N_("Green")),
    ("#e8710a", N_("Orange")),
    ("#fbbc04", N_("Yellow")),
)
WIDTHS = ((2.0, N_("Fine")), (4.0, N_("Medium")), (8.0, N_("Thick")))
WIDE = 4  # the highlighter and the eraser are this many times as wide as the pen
HIGHLIGHTER_ALPHA = 96  # of 255: the ink under it shows through
MARGIN = 12  # px of paper left around the ink in the picture
PAPER = QColor("white")

_PLACE = "dialogs/drawing"
_TOOL, _COLOUR, _WIDTH = "drawing/tool", "drawing/colour", "drawing/width"


@dataclass
class Stroke:
    """One line drawn without lifting the pen: its points and, from a tablet, their pressure."""

    tool: str
    colour: QColor
    width: float
    points: list[QPointF] = field(default_factory=list)
    pressures: list[float] = field(default_factory=list)

    def line_width(self, pressure: float = 1.0) -> float:
        if self.tool != PEN:
            return self.width * WIDE
        return self.width * (0.35 + 0.65 * pressure)

    def bounds(self) -> QRectF:
        xs = [p.x() for p in self.points]
        ys = [p.y() for p in self.points]
        half = self.line_width() / 2 + 1
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)).adjusted(
            -half, -half, half, half
        )

    def paint(self, painter: QPainter, erase_with: QColor | None = None) -> None:
        """Draw the stroke; an eraser clears what is under it, or, given *erase_with*, paints
        over it in that colour (on screen, where the paper lies beneath)."""
        painter.save()
        colour = QColor(self.colour)
        if self.tool == HIGHLIGHTER:
            colour.setAlpha(HIGHLIGHTER_ALPHA)
        elif self.tool == ERASER:
            if erase_with is None:
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
            colour = erase_with or QColor("black")
        if self.tool == PEN and any(p != 1.0 for p in self.pressures):
            self._paint_pressed(painter, colour)
        else:
            self._paint_even(painter, colour)
        painter.restore()

    def _paint_even(self, painter: QPainter, colour: QColor) -> None:
        # One path, so a see-through highlighter doesn't darken where the line crosses itself.
        painter.setPen(_round_pen(colour, self.line_width()))
        if len(self.points) == 1:
            painter.drawPoint(self.points[0])
            return
        path = QPainterPath(self.points[0])
        for point in self.points[1:]:
            path.lineTo(point)
        painter.drawPath(path)

    def _paint_pressed(self, painter: QPainter, colour: QColor) -> None:
        # Segment by segment, each as thick as the pen was pressed; the pen's ink is opaque,
        # so the round ends overlapping don't show.
        if len(self.points) == 1:
            painter.setPen(_round_pen(colour, self.line_width(self.pressures[0])))
            painter.drawPoint(self.points[0])
            return
        for i in range(1, len(self.points)):
            pressure = (self.pressures[i - 1] + self.pressures[i]) / 2
            painter.setPen(_round_pen(colour, self.line_width(pressure)))
            painter.drawLine(self.points[i - 1], self.points[i])


def _round_pen(colour: QColor, width: float) -> QPen:
    pen = QPen(colour, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def render(strokes: tuple[Stroke, ...]) -> QImage | None:
    """The drawing on white paper, cropped to its ink with a margin; None with no ink."""
    inked = [s.bounds() for s in strokes if s.tool != ERASER]
    if not inked:
        return None
    box = inked[0]
    for rect in inked[1:]:
        box = box.united(rect)
    area = box.adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN).toAlignedRect()
    ink = QImage(area.size(), QImage.Format.Format_ARGB32_Premultiplied)
    ink.fill(Qt.GlobalColor.transparent)
    painter = QPainter(ink)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(-area.topLeft())
    for stroke in strokes:
        stroke.paint(painter)
    painter.end()
    picture = QImage(area.size(), QImage.Format.Format_RGB32)
    picture.fill(PAPER)
    painter = QPainter(picture)
    painter.drawImage(0, 0, ink)
    painter.end()
    return picture


def png_bytes(image: QImage) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    buffer.close()
    return bytes(data.data())


class Canvas(QWidget):
    """The paper: draw on it with the mouse, a finger or a pen tablet."""

    changed = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.tool, self.colour, self.width = PEN, QColor(COLOURS[0][0]), WIDTHS[1][0]
        self.strokes: tuple[Stroke, ...] = ()
        self._past: list[tuple[Stroke, ...]] = []  # earlier drawings, for Undo
        self._future: list[tuple[Stroke, ...]] = []  # undone ones, for Redo
        self._active: Stroke | None = None
        self._ink = QImage()  # the strokes drawn so far, kept to repaint quickly
        self.setMinimumSize(320, 220)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setAccessibleName(_("Drawing area"))
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)

    # --- the drawing ---------------------------------------------------------

    def has_ink(self) -> bool:
        return any(s.tool != ERASER for s in self.strokes)

    def can_undo(self) -> bool:
        return bool(self._past)

    def can_redo(self) -> bool:
        return bool(self._future)

    def undo(self) -> None:
        if self._past:
            self._future.append(self.strokes)
            self._show(self._past.pop())

    def redo(self) -> None:
        if self._future:
            self._past.append(self.strokes)
            self._show(self._future.pop())

    def clear(self) -> None:
        if self.strokes:
            self._past.append(self.strokes)
            self._future.clear()
            self._show(())

    def picture(self) -> QImage | None:
        return render(self.strokes)

    def _show(self, strokes: tuple[Stroke, ...]) -> None:
        self.strokes = strokes
        self._render()
        self.update()
        self.changed.emit()

    def _render(self) -> None:
        ratio = max(1.0, self.devicePixelRatioF())
        self._ink = QImage(self.size() * ratio, QImage.Format.Format_ARGB32_Premultiplied)
        self._ink.setDevicePixelRatio(ratio)
        self._ink.fill(Qt.GlobalColor.transparent)
        painter = QPainter(self._ink)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for stroke in self.strokes:
            stroke.paint(painter)
        painter.end()

    # --- drawing with the mouse or a pen ---------------------------------------

    def _begin(self, point: QPointF, pressure: float, tool: str | None = None) -> None:
        self._active = Stroke(tool or self.tool, QColor(self.colour), self.width)
        self._extend(point, pressure)

    def _extend(self, point: QPointF, pressure: float) -> None:
        stroke = self._active
        if stroke is None:
            return
        if stroke.points and (point - stroke.points[-1]).manhattanLength() < 0.5:
            return
        last = stroke.points[-1] if stroke.points else point
        stroke.points.append(point)
        stroke.pressures.append(pressure)
        reach = stroke.line_width() + 2
        area = QRectF(last, point).normalized().adjusted(-reach, -reach, reach, reach)
        self.update(area.toAlignedRect())

    def _finish(self) -> None:
        stroke, self._active = self._active, None
        if stroke is None:
            return
        self._past.append(self.strokes)
        self._future.clear()
        self.strokes = (*self.strokes, stroke)
        painter = QPainter(self._ink)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        stroke.paint(painter)
        painter.end()
        self.update()
        self.changed.emit()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton:
            self._begin(event.position(), 1.0)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._extend(event.position(), 1.0)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton:
            self._finish()

    def tabletEvent(self, event: QTabletEvent) -> None:  # noqa: N802 - Qt API
        kind = event.type()
        if kind == QTabletEvent.Type.TabletPress:
            eraser = event.pointerType() == QPointingDevice.PointerType.Eraser
            self._begin(event.position(), event.pressure(), ERASER if eraser else None)
        elif kind == QTabletEvent.Type.TabletMove:
            self._extend(event.position(), event.pressure())
        elif kind == QTabletEvent.Type.TabletRelease:
            self._finish()
        event.accept()  # no mouse events made up from it as well

    # --- painting ----------------------------------------------------------------

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        self._render()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setClipRect(event.rect())
        painter.fillRect(self.rect(), PAPER)
        painter.drawImage(0, 0, self._ink)
        if self._active is not None:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            self._active.paint(painter, erase_with=PAPER)
        painter.setPen(QColor(theme.current().border_strong))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        painter.end()


def _swatch(colour: QColor) -> QIcon:
    """A round patch of *colour*, ringed so that yellow shows on a light theme, black on a dark."""
    size, ratio = 16, 2
    pixmap = QPixmap(QSize(size, size) * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor(theme.current().text_muted), 1))
    painter.setBrush(colour)
    painter.drawEllipse(QRectF(1.5, 1.5, size - 3, size - 3))
    painter.end()
    return QIcon(pixmap)


def _dot(width: float) -> QIcon:
    """A dot as wide as a line of *width* (at least 3 px, so the finest still shows)."""
    size, ratio = 16, 2
    pixmap = QPixmap(QSize(size, size) * ratio)
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(theme.current().text))
    across = max(3.0, width * 1.4)
    painter.drawEllipse(QPointF(size / 2, size / 2), across / 2, across / 2)
    painter.end()
    return QIcon(pixmap)


class ScribbleDialog(QDialog):
    """Once accepted, ``png`` holds the drawing as PNG bytes."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.png = b""
        self.setWindowTitle(_("Drawing"))
        self.canvas = Canvas()
        layout = QVBoxLayout(self)
        layout.addLayout(self._tools())
        layout.addWidget(self.canvas, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.insert_button = buttons.addButton(_("Insert"), QDialogButtonBox.ButtonRole.AcceptRole)
        self.insert_button.setProperty("accent", True)
        buttons.accepted.connect(self._insert)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        QShortcut(QKeySequence.StandardKey.Undo, self, self.canvas.undo)
        QShortcut(QKeySequence.StandardKey.Redo, self, self.canvas.redo)
        self.canvas.changed.connect(self._changed)
        self._restore()
        self._changed()
        place_dialog(self, _PLACE, QSize(860, 620))

    def _tools(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(2)
        self.tool_group = self._group(
            row,
            [
                (tool_button("pen", _("Pen"), checkable=True), PEN),
                (tool_button("highlighter", _("Highlighter"), checkable=True), HIGHLIGHTER),
                (tool_button("eraser", _("Eraser"), checkable=True), ERASER),
            ],
        )
        row.addSpacing(12)
        self.colour_group = self._group(
            row, [(self._swatch_button(code, _(name)), code) for code, name in COLOURS]
        )
        self.more_colours = tool_button("palette", _("More colours…"), self._pick_colour)
        self.more_colours.setCheckable(True)
        self.colour_group.addButton(self.more_colours)
        row.addWidget(self.more_colours)
        row.addSpacing(12)
        self.width_group = self._group(
            row, [(self._width_button(width, _(name)), width) for width, name in WIDTHS]
        )
        row.addStretch(1)
        self.undo_button = tool_button("undo", _("Undo (Ctrl+Z)"), self.canvas.undo)
        self.redo_button = tool_button("redo", _("Redo (Ctrl+Y)"), self.canvas.redo)
        self.clear_button = tool_button("delete", _("Clear the drawing"), self.canvas.clear)
        for button in (self.undo_button, self.redo_button, self.clear_button):
            row.addWidget(button)
        self.tool_group.buttonClicked.connect(self._pick)
        self.colour_group.buttonClicked.connect(self._pick)
        self.width_group.buttonClicked.connect(self._pick)
        return row

    def _group(self, row: QHBoxLayout, buttons: list[tuple[QToolButton, object]]) -> QButtonGroup:
        group = QButtonGroup(self)
        for button, value in buttons:
            button.setCheckable(True)
            button.setProperty("value", value)
            group.addButton(button)
            row.addWidget(button)
        return group

    def _swatch_button(self, code: str, name: str) -> QToolButton:
        button = QToolButton()
        button.setIcon(_swatch(QColor(code)))
        button.setToolTip(name)
        button.setAccessibleName(name)
        return button

    def _width_button(self, width: float, name: str) -> QToolButton:
        button = QToolButton()
        button.setIcon(_dot(width))
        button.setToolTip(name)
        button.setAccessibleName(name)
        return button

    def _restore(self) -> None:
        """The pen, colour and width chosen last time; never the eraser, on a blank page."""
        tool = settings.get(_TOOL, PEN)
        colour = QColor(str(settings.get(_COLOUR, COLOURS[0][0])))
        width = settings.get(_WIDTH, WIDTHS[1][0])
        self.canvas.tool = tool if tool == HIGHLIGHTER else PEN
        self.canvas.colour = colour if colour.isValid() else QColor(COLOURS[0][0])
        self.canvas.width = width if width in [w for w, _name in WIDTHS] else WIDTHS[1][0]
        self._check(self.tool_group, self.canvas.tool)
        if not self._check(self.colour_group, self.canvas.colour.name()):
            self._show_custom(self.canvas.colour)
        self._check(self.width_group, self.canvas.width)

    @staticmethod
    def _check(group: QButtonGroup, value: object) -> bool:
        for button in group.buttons():
            if button.property("value") == value:
                button.setChecked(True)
                return True
        return False

    def _pick(self, button: QToolButton) -> None:
        value = button.property("value")
        if value is None:  # More colours…, which asks for its colour itself
            return
        group = button.group()
        if group is self.tool_group:
            self.canvas.tool = value
        elif group is self.colour_group:
            self.canvas.colour = QColor(value)
            if self.canvas.tool == ERASER:  # picking a colour is picking up the pen again
                self.canvas.tool = PEN
                self._check(self.tool_group, PEN)
        else:
            self.canvas.width = value

    def _pick_colour(self) -> None:
        picked = QColorDialog.getColor(self.canvas.colour, self, _("Pen colour"))
        if picked.isValid():
            self.canvas.colour = picked
        # Cancelled, the colour in use stays checked: a swatch's, or this button's own.
        if not self._check(self.colour_group, self.canvas.colour.name()):
            self._show_custom(self.canvas.colour)
        if picked.isValid() and self.canvas.tool == ERASER:
            self.canvas.tool = PEN
            self._check(self.tool_group, PEN)

    def _show_custom(self, colour: QColor) -> None:
        self.more_colours.setIcon(_swatch(colour))
        self.more_colours.setChecked(True)

    def _changed(self) -> None:
        self.undo_button.setEnabled(self.canvas.can_undo())
        self.redo_button.setEnabled(self.canvas.can_redo())
        self.clear_button.setEnabled(bool(self.canvas.strokes))
        self.insert_button.setEnabled(self.canvas.has_ink())

    def _insert(self) -> None:
        picture = self.canvas.picture()
        if picture is None:
            return
        self.png = png_bytes(picture)
        self.accept()

    def reject(self) -> None:
        if (
            self.canvas.has_ink()
            and QMessageBox.question(self, _("Drawing"), _("Discard this drawing?"))
            != QMessageBox.StandardButton.Yes
        ):
            return
        super().reject()

    def done(self, result: int) -> None:
        settings.put(_TOOL, self.canvas.tool)
        settings.put(_COLOUR, self.canvas.colour.name())
        settings.put(_WIDTH, self.canvas.width)
        save_dialog_place(self, _PLACE)
        super().done(result)
