"""Drawing what the graph views draw many times a frame, fast enough to move smoothly.

A note's title on its halo, and the links of one type, each drawn in a way that gives the same
picture as the straightforward one in a small part of its time.
"""

from __future__ import annotations

import math
from collections import OrderedDict

from PySide6.QtCore import QLineF, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QTransform
from PySide6.QtWidgets import QGraphicsItem

from zettelapp.ui import theme

HALO_WIDTH = 3.2  # the stroke of the surface colour around a title's letters
PICTURES_KEPT = 1000  # a view shows at most 400 titles, two pictures each
LAYER_SIDE = 8192  # no layer wider or taller than this; beyond it, links are drawn directly

_pictures: OrderedDict[tuple, tuple[QPixmap, QPointF]] = OrderedDict()
_layer: QImage | None = None  # scratch space for links, kept so it isn't made on every frame


def _picture(
    text: str, font: QFont, color: QColor, halo: bool, ratio: float
) -> tuple[QPixmap, QPointF]:
    """*text*'s letters (or the halo around them) as a picture, and where its corner goes
    from the start of the letters' baseline."""
    key = (text, font.key(), color.rgba(), halo, ratio)
    found = _pictures.get(key)
    if found is not None:
        _pictures.move_to_end(key)
        return found
    path = QPainterPath()
    path.addText(0, 0, font, text)
    reach = HALO_WIDTH / 2 + 1  # half the halo, and a pixel of smoothing
    box = path.boundingRect().adjusted(-reach, -reach, reach, reach).toAlignedRect()
    pixmap = QPixmap(math.ceil(box.width() * ratio), math.ceil(box.height() * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
    painter.translate(-box.x(), -box.y())
    if halo:
        pen = QPen(color, HALO_WIDTH, Qt.PenStyle.SolidLine)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.strokePath(path, pen)
    else:
        painter.fillPath(path, color)
    painter.end()
    found = _pictures[key] = (pixmap, QPointF(box.topLeft()))
    if len(_pictures) > PICTURES_KEPT:
        _pictures.popitem(last=False)
    return found


def draw_title(
    painter: QPainter,
    x: float,
    baseline: float,
    text: str,
    font: QFont,
    ink: QColor,
    ink_alpha: float = 1.0,
) -> None:
    """*text* from (*x*, *baseline*), on a halo of the surface colour that keeps it legible
    across links. The painter's opacity fades both; *ink_alpha* fades the letters only.

    Stroking the letters' outlines takes milliseconds a title, too slow to redo on every
    frame of a pan or a zoom, so halo and letters are drawn once and kept as pictures.
    """
    halo = QColor(theme.current().q("surface"))
    halo.setAlphaF(0.9)
    opacity = painter.opacity()
    ratio = painter.device().devicePixelRatioF()
    at = QPointF(x, baseline)
    for color, is_halo, alpha in ((halo, True, opacity), (ink, False, opacity * ink_alpha)):
        pixmap, corner = _picture(text, font, color, is_halo, ratio)
        painter.setOpacity(alpha)
        painter.drawPixmap(at + corner, pixmap)
    painter.setOpacity(opacity)


def _stroke(painter: QPainter, lines: list[QLineF], curves: list[QPainterPath], pen: QPen) -> None:
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    for line in lines:
        painter.drawLine(line)
    for curve in curves:
        painter.drawPath(curve)


def _scratch(width: int, height: int) -> QImage:
    """A layer at least *width* x *height*, clear in that corner."""
    global _layer
    if _layer is None or _layer.width() < width or _layer.height() < height:
        old = (_layer.width(), _layer.height()) if _layer is not None else (0, 0)
        _layer = QImage(
            max(width, old[0]), max(height, old[1]), QImage.Format.Format_ARGB32_Premultiplied
        )
    painter = QPainter(_layer)
    painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
    painter.fillRect(0, 0, width, height, Qt.GlobalColor.transparent)
    painter.end()
    return _layer


class LinkLines(QGraphicsItem):
    """The links of one type in the 2D graph, as one picture: where they cross, they don't
    darken.

    Qt does that for one path holding them all, quickly while the lines are no wider than a
    pixel. Wider, its time grows far faster than their number, so then each link is drawn on
    its own onto a clear layer, solid, and the whole layer is faded: the same picture, up to
    ten times sooner. Links are not clicked, so the item has no shape and the scene doesn't
    test them on every move of the mouse.
    """

    def __init__(self, paths: list[QPainterPath], pen: QPen):
        super().__init__()
        self.pen = pen
        self.lines: list[QLineF] = []
        self.curves: list[QPainterPath] = []
        self.whole = QPainterPath()
        xs: list[float] = []
        ys: list[float] = []
        for path in paths:
            self.whole.addPath(path)
            box = path.controlPointRect()
            xs += (box.left(), box.right())
            ys += (box.top(), box.bottom())
            if path.elementCount() == 2:  # a straight link: a move and a line
                a, b = path.elementAt(0), path.elementAt(1)
                self.lines.append(QLineF(a.x, a.y, b.x, b.y))
            else:
                self.curves.append(path)
        pad = pen.widthF()
        self._bounds = QRectF()
        if xs:
            self._bounds = QRectF(
                QPointF(min(xs) - pad, min(ys) - pad), QPointF(max(xs) + pad, max(ys) + pad)
            )
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemUsesExtendedStyleOption)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self._bounds

    def shape(self) -> QPainterPath:
        return QPainterPath()

    def _draw_whole(self, painter: QPainter) -> None:
        painter.setPen(self.pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(self.whole)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        transform = painter.worldTransform()
        ratio = painter.device().devicePixelRatioF()
        color = self.pen.color()
        alpha = color.alphaF()
        # Thin, Qt is quick with the one path; opaque, there is nothing to fade.
        if alpha >= 1.0 or self.pen.widthF() * abs(transform.m11()) * ratio <= 1.0:
            self._draw_whole(painter)
            return
        to_pixels = transform * QTransform.fromScale(ratio, ratio)
        exposed = option.exposedRect.intersected(self._bounds)
        area: QRect = to_pixels.mapRect(exposed).toAlignedRect()
        if area.isEmpty():
            return
        if area.width() > LAYER_SIDE or area.height() > LAYER_SIDE:
            self._draw_whole(painter)
            return
        layer = _scratch(area.width(), area.height())
        color.setAlphaF(1.0)
        solid = QPen(self.pen)
        solid.setColor(color)
        onto = QPainter(layer)
        onto.setRenderHints(painter.renderHints())
        onto.setClipRect(0, 0, area.width(), area.height())
        onto.setWorldTransform(to_pixels * QTransform.fromTranslate(-area.x(), -area.y()))
        _stroke(onto, self.lines, self.curves, solid)
        onto.end()
        painter.save()
        painter.resetTransform()
        painter.scale(1 / ratio, 1 / ratio)
        painter.setOpacity(painter.opacity() * alpha)
        painter.drawImage(area.topLeft(), layer, QRect(0, 0, area.width(), area.height()))
        painter.restore()
