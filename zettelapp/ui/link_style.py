"""How link types look: line patterns, arrow tips and small pictures of both.

The graph, the side panel, the legend and Options all draw links with these helpers, so
a link type looks the same everywhere.
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

from zettelapp.core.models import (
    LinkType,
    default_reverse_name,
    least_used_line_style,
    stroke_dashes,
)
from zettelapp.i18n import N_, _
from zettelapp.ui import theme

LINE_STYLE_NAMES = {
    "solid": N_("Solid"),
    "dashed": N_("Dashed"),
    "dotted": N_("Dotted"),
    "dash_dot": N_("Dash-dot"),
    "dash_dot_dot": N_("Dash-dot-dot"),
    "long_dash": N_("Long dash"),
}
ARROW_TIP_NAMES = {
    "triangle": N_("Filled triangle"),
    "triangle_hollow": N_("Hollow triangle"),
    "diamond": N_("Filled diamond"),
    "diamond_hollow": N_("Hollow diamond"),
    "open": N_("Open arrow"),
    "circle": N_("Circle"),
    "bar": N_("Bar"),
}
ARROW_SIZE = 7.0  # length of a triangle tip, in the same units as the line
LIST_ICON = QSize(36, 16)  # wide enough to show a whole dash pattern
MENU_ICON = QSize(16, 16)


def link_pen(color: QColor, width: float, line_style: str, scale: float = 1.0) -> QPen:
    """A pen for links of *line_style*; *scale* shortens dashes for small pictures."""
    pen = QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    dashes = stroke_dashes(line_style, scale)
    if dashes:
        pen.setDashPattern(dashes)
    return pen


@dataclass
class Tip:
    path: QPainterPath
    filled: bool
    length: float  # how far back from its point the tip reaches; the line stops there


def tip_shape(point: QPointF, ux: float, uy: float, arrow: str, size: float = ARROW_SIZE) -> Tip:
    """An arrow tip with its point at *point*, facing along the unit vector (ux, uy)."""

    def at(back: float, side: float) -> QPointF:  # *back* along the link, *side* across it
        return QPointF(point.x() - ux * back - uy * side, point.y() - uy * back + ux * side)

    path = QPainterPath()
    if arrow == "open":
        path.moveTo(at(size, size * 0.55))
        path.lineTo(point)
        path.lineTo(at(size, -size * 0.55))
        return Tip(path, False, 0.0)
    if arrow == "bar":
        path.moveTo(at(0, size * 0.65))
        path.lineTo(at(0, -size * 0.65))
        return Tip(path, False, 0.0)
    if arrow == "circle":
        radius = size * 0.45
        path.addEllipse(at(radius, 0), radius, radius)
        return Tip(path, True, radius * 2)
    if arrow.startswith("diamond"):  # filled (composition) or hollow (aggregation)
        corners = [
            point,
            at(size * 0.8, size * 0.5),
            at(size * 1.6, 0),
            at(size * 0.8, -size * 0.5),
        ]
        length = size * 1.6
        path.moveTo(corners[0])
        for corner in corners[1:]:
            path.lineTo(corner)
        path.closeSubpath()
        return Tip(path, arrow == "diamond", length)
    # triangle, filled or hollow (generalisation is the hollow one in UML)
    corners = [point, at(size, size * 0.55), at(size, -size * 0.55)]
    length = size
    path.moveTo(corners[0])
    for corner in corners[1:]:
        path.lineTo(corner)
    path.closeSubpath()
    return Tip(path, arrow == "triangle", length)


def tip_pen(color: QColor, width: float, filled: bool) -> QPen:
    """Tips are drawn solid, whatever the line style; a thin outline rounds filled ones."""
    pen = QPen(color, min(width, 1.2) if filled else width, Qt.PenStyle.SolidLine)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def draw_tip(painter: QPainter, tip: QPainterPath, color: QColor, width: float, filled: bool):
    painter.setPen(tip_pen(color, width, filled))
    painter.setBrush(color if filled else Qt.BrushStyle.NoBrush)
    painter.drawPath(tip)
    painter.setBrush(Qt.BrushStyle.NoBrush)


def draw_sample(
    painter: QPainter,
    start: QPointF,
    end: QPointF,
    color: QColor,
    line_style: str,
    arrow: str | None,
    width: float = 1.8,
    size: float = ARROW_SIZE,
    scale: float = 1.0,
    start_arrow: str | None = None,
) -> None:
    """A straight link from *start* to *end* with its tips (if any) touching the ends."""
    dx, dy = end.x() - start.x(), end.y() - start.y()
    length = (dx * dx + dy * dy) ** 0.5 or 1.0
    ux, uy = dx / length, dy / length
    tip = tip_shape(end, ux, uy, arrow, size) if arrow else None
    back = tip_shape(start, -ux, -uy, start_arrow, size) if start_arrow else None
    stop = tip.length if tip else 0.0
    begin = back.length if back else 0.0
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(link_pen(color, width, line_style, scale))
    painter.drawLine(
        QPointF(start.x() + ux * begin, start.y() + uy * begin),
        QPointF(end.x() - ux * stop, end.y() - uy * stop),
    )
    for shape in (tip, back):
        if shape is not None:
            draw_tip(painter, shape.path, color, width, shape.filled)


def sample_icon(
    color: QColor,
    line_style: str,
    arrow: str | None,
    size: QSize = LIST_ICON,
    start_arrow: str | None = None,
    selected: QColor | None = None,
) -> QIcon:
    """A small picture of a line. On a selected row it is drawn in *selected*, if given: a red
    line doesn't show on a red highlight."""
    icon = QIcon(_sample(color, line_style, arrow, size, start_arrow))
    if selected is not None:
        picture = _sample(selected, line_style, arrow, size, start_arrow)
        icon.addPixmap(picture, QIcon.Mode.Selected)
    return icon


def _sample(
    color: QColor, line_style: str, arrow: str | None, size: QSize, start_arrow: str | None
) -> QPixmap:
    """The picture of a line, drawn at twice the size for sharp high-DPI screens."""
    w, h = size.width(), size.height()
    px = QPixmap(w * 2, h * 2)
    px.setDevicePixelRatio(2)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    y = h / 2
    small = w < 30  # menus: a shorter pattern still shows its rhythm
    draw_sample(
        p,
        QPointF(2, y),
        QPointF(w - 2, y),
        color,
        line_style,
        arrow,
        width=1.6 if small else 1.8,
        size=min(ARROW_SIZE, h * 0.42) * (0.8 if small else 1.0),
        scale=0.55 if small else 1.0,
        start_arrow=start_arrow,
    )
    p.end()
    return px


def new_link_type(name: str, types: list[LinkType]) -> LinkType:
    """A link type that isn't among *types* yet, in a colour and line few of them have."""
    used = [lt.color.lower() for lt in types]
    return LinkType(
        "",
        name,
        default_reverse_name(name),
        min(theme.CATEGORICAL_LIGHT, key=used.count),
        line_style=least_used_line_style(types),
    )


def transitive_text(directed: bool) -> str:
    """What the Transitive box says: followed one way, or both ways."""
    arrow = " → " if directed else " – "
    return _("Transitive: {chain} means {link}").format(
        chain=arrow.join("ABC"), link=arrow.join("AC")
    )


def type_color(lt: LinkType) -> QColor:
    return theme.current().entity(lt.color)


def type_icon(lt: LinkType, size: QSize = LIST_ICON, selected: QColor | None = None) -> QIcon:
    """The link type's colour, line style and (if directed) arrow tip (see sample_icon)."""
    return sample_icon(type_color(lt), lt.line_style, lt.tip, size, lt.start_tip, selected)
