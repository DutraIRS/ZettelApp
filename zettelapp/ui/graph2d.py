"""2D knowledge graph: draggable nodes, typed edges and coloured group regions."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsObject,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsView,
)

from zettelapp.i18n import _
from zettelapp.ui import theme
from zettelapp.ui.graph_common import (
    MAX_GROUP_COLORS,
    EdgeShape,
    GraphData,
    draw_edge_label,
    edge_shape,
    label_point,
    neighbours,
    padded_hull,
    parallel_lanes,
    render_scene,
)
from zettelapp.ui.graph_paint import LinkLines, draw_title
from zettelapp.ui.link_style import link_pen, tip_pen
from zettelapp.ui.widgets import plain

LANE_SPREAD = 20.0  # scene units between links that join the same two notes
IMPLIED_FADE = 0.4  # how strong a link that only follows from others is, next to the rest
GLOW = 9.0  # how far a diffusion's glow reaches past the most influenced note
MAX_LABELS = 400  # labels on screen at once, whatever fits: placing them stays quick


class Taken:
    """The screen areas labels already cover, in cells, so a check looks at its neighbours
    only."""

    CELL = 64.0

    def __init__(self) -> None:
        self._cells: dict[tuple[int, int], list[QRectF]] = {}
        self._count = 0

    def __len__(self) -> int:
        return self._count

    def _keys(self, box: QRectF):
        c = self.CELL
        for x in range(int(box.left() // c), int(box.right() // c) + 1):
            for y in range(int(box.top() // c), int(box.bottom() // c) + 1):
                yield x, y

    def hits(self, box: QRectF) -> bool:
        return any(box.intersects(o) for k in self._keys(box) for o in self._cells.get(k, ()))

    def add(self, box: QRectF) -> None:
        self._count += 1
        for k in self._keys(box):
            self._cells.setdefault(k, []).append(box)


def _step_up(name, named: list[QRectF]) -> None:
    """Move a group's name item up past the names already placed (as the 3D view does)."""
    box = name.sceneBoundingRect()
    for _try in range(6):
        clash = next((r for r in named if r.intersects(box)), None)
        if clash is None:
            break
        name.moveBy(0, clash.top() - 2 - box.bottom())
        box = name.sceneBoundingRect()
    named.append(box)


def node_radius(degree: int) -> float:
    return 7.0 + min(16.0, math.sqrt(degree) * 3.2)


def _tips(shape: EdgeShape) -> list[tuple[QPainterPath, bool]]:
    """A link's tips (start and target) with whether each is filled."""
    return [
        (path, filled)
        for path, filled in ((shape.arrow, shape.filled), (shape.start, shape.start_filled))
        if path is not None
    ]


class EdgeLabel(QGraphicsItem):
    """The type of a highlighted link, on a pill so it stays readable over other links."""

    def __init__(self, center: QPointF, text: str, font):
        super().__init__()
        self.text = text
        self.font = font
        metrics = QFontMetricsF(font)
        self.size = (metrics.horizontalAdvance(text) + 12, metrics.height() + 4)
        self.setPos(center)
        self.setZValue(1.8)  # above links, below notes so titles stay readable

    def boundingRect(self) -> QRectF:  # noqa: N802
        w, h = self.size
        return QRectF(-w / 2, -h / 2, w, h)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw_edge_label(painter, QPointF(0, 0), self.text, self.font)


class NodeLabel(QGraphicsItem):
    """A note's title under its mark, the same size on screen at any zoom (so zooming in
    leaves room for more of them); the view decides which ones show (_place_labels)."""

    def __init__(self, node: NodeItem):
        super().__init__()  # not the note's child: above every note, so none covers it
        self.node = node
        metrics = QFontMetricsF(node.view.label_font)
        self.text = metrics.elidedText(node.title, Qt.TextElideMode.ElideRight, 150)
        self.width = metrics.horizontalAdvance(self.text) + 8
        self.height = metrics.height()
        self.ascent = metrics.ascent()
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.setZValue(3)
        self.follow()
        self.setVisible(False)

    def follow(self) -> None:
        """Just under the note's mark, wherever the note is."""
        self.setPos(self.node.pos() + QPointF(0, self.node.radius + 3))

    def boundingRect(self) -> QRectF:  # noqa: N802
        return QRectF(-self.width / 2 - 2, -2, self.width + 4, self.height + 4)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        t = theme.current()
        view = self.node.view
        note_id = self.node.note_id
        strong = note_id in (view.hovered, view.selected)
        dimmed = view.hover_set is not None and note_id not in view.hover_set
        painter.setOpacity(0.35 if dimmed else 1.0)
        ink = t.q("text") if strong else t.q("text_secondary")
        left = -self.width / 2 + 4
        draw_title(painter, left, self.ascent, self.text, view.label_font, ink)


class NodeItem(QGraphicsObject):
    def __init__(self, view: Graph2DView, note_id: str):
        super().__init__()
        self.view = view
        self.note_id = note_id
        data = view.data
        self.radius = node_radius(data.degree.get(note_id, 0))
        self.title = data.titles.get(note_id) or "Untitled"
        self.pixmap: QPixmap | None = None
        if note_id in data.images:
            px = QPixmap(str(data.images[note_id]))
            if not px.isNull():
                size = int(self.radius * 4)
                self.pixmap = px.scaled(
                    size,
                    size,
                    Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                    Qt.TransformationMode.SmoothTransformation,
                )
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(plain(self.title))
        self.setZValue(2)
        self.label = NodeLabel(self)

    def boundingRect(self) -> QRectF:  # noqa: N802
        r = self.radius + 4 + GLOW  # room for the selection ring and a diffusion's glow
        return QRectF(-r, -r, 2 * r, 2 * r)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addEllipse(
            QPointF(0, 0), self.radius + 4, self.radius + 4
        )  # hit target larger than the mark
        return path

    def paint(self, painter: QPainter, option, widget=None) -> None:
        t = theme.current()
        view = self.view
        heat = view.data.heat_of(self.note_id)
        dimmed = view.hover_set is not None and self.note_id not in view.hover_set
        painter.setOpacity(0.25 if dimmed else 0.45 if heat == 0 else 1.0)
        r = self.radius
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = view.data.node_color(self.note_id)
        if heat:  # a glow that grows with the note's share of the influence
            glow = QColor(color)
            glow.setAlphaF(0.35)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(QPointF(0, 0), r + 2 + GLOW * heat**0.5, r + 2 + GLOW * heat**0.5)
        painter.setPen(QPen(t.q("surface"), 2))  # surface ring keeps overlapping marks legible
        painter.setBrush(color)
        painter.drawEllipse(QPointF(0, 0), r, r)
        if self.pixmap is not None:
            clip = QPainterPath()
            clip.addEllipse(QPointF(0, 0), r - 1.5, r - 1.5)
            painter.save()
            painter.setClipPath(clip)
            painter.drawPixmap(
                QRectF(-r, -r, 2 * r, 2 * r), self.pixmap, QRectF(self.pixmap.rect())
            )
            painter.restore()
        if self.note_id in (view.selected, view.data.focus):
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(t.q("text"), 2))
            painter.drawEllipse(QPointF(0, 0), r + 4, r + 4)

    def itemChange(self, change, value):  # noqa: N802
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            self.view.positions[self.note_id] = (self.pos().x(), self.pos().y())
            self.label.follow()
            self.view.schedule_edges()
        return super().itemChange(change, value)

    def hoverEnterEvent(self, event) -> None:  # noqa: N802
        self.view.set_hover(self.note_id)

    def hoverLeaveEvent(self, event) -> None:  # noqa: N802
        self.view.set_hover(None)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.view.select(self.note_id)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        self.view.nodeActivated.emit(self.note_id)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        self.view.nodeMenu.emit(self.note_id, event.screenPos())


class Graph2DView(QGraphicsView):
    nodeActivated = Signal(str)
    nodeSelected = Signal(str)
    nodeMenu = Signal(str, object)
    groupMenu = Signal(object, object)  # a group's area right-clicked: group, where

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.BoundingRectViewportUpdate)
        self.setAccessibleName(_("Knowledge graph"))
        self.data = GraphData([], {}, [], {})
        self.positions: dict[str, tuple[float, float]] = {}
        self.node_items: dict[str, NodeItem] = {}
        self.edge_items: list[QGraphicsItem] = []
        self.hull_items: list[QGraphicsItem] = []
        self.overlay_items: list[QGraphicsItem] = []
        self._lanes: list[float] = []
        # Each link's shape with the ends it was made for: a drag redoes the moved ones only.
        self._shapes: dict[int, tuple[tuple, EdgeShape]] = {}
        self.hovered: str | None = None
        self.selected: str | None = None
        self.selected_group: object = None  # a group picked by clicking its area
        self._group_drag: tuple[object, QPointF] | None = None  # group, last scene point
        self._void_press: QPointF | None = None  # a press on empty space, to tell a click
        self.hover_set: set[str] | None = None
        self.show_groups = True
        self.show_labels = True
        self.label_font = theme.ui_font(8.5)
        self._neighbors: dict[str, set[str]] = {}
        self._edge_timer = QTimer(self, singleShot=True, interval=16, timeout=self._rebuild_edges)
        self._label_timer = QTimer(self, singleShot=True, interval=30, timeout=self._place_labels)
        self._by_degree: list[str] = []
        self._fitted = False
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)

    def set_graph(
        self,
        data: GraphData,
        positions: dict[str, tuple[float, ...]],
        show_groups: bool,
        show_labels: bool,
    ) -> None:
        self.data = data
        shown = set(data.ids)
        self.positions = {k: (v[0], v[1]) for k, v in positions.items() if k in shown}
        self.show_groups = show_groups
        self.selected_group, self._group_drag = None, None
        self.show_labels = show_labels
        self._neighbors = neighbours(data.links)
        self._lanes = parallel_lanes(data.links)
        self._shapes = {}
        scene = self.scene()
        scene.clear()
        self.node_items.clear()
        self.edge_items, self.hull_items, self.overlay_items = [], [], []
        t = theme.current()
        self.setBackgroundBrush(t.q("surface"))
        self._by_degree = sorted(data.ids, key=lambda i: -data.degree.get(i, 0))
        for note_id in data.ids:
            item = NodeItem(self, note_id)
            item.setPos(*self.positions.get(note_id, (0.0, 0.0)))
            scene.addItem(item)
            scene.addItem(item.label)
            self.node_items[note_id] = item
        self._rebuild_edges()
        self.fit()

    # --- labels: as many as fit on screen, the most linked notes first ----------------

    def schedule_labels(self) -> None:
        if not self._label_timer.isActive():
            self._label_timer.start()

    def _place_labels(self) -> None:
        """Show the labels that fit in the view without covering one another: the hovered
        and selected notes' always, then the hovered note's neighbours, then by links.
        Labels keep their size on screen, so zooming in makes room for more."""
        if not self.node_items:
            return
        shown = self.mapToScene(self.viewport().rect()).boundingRect()
        scale = self.transform().m11()
        forced = [n for n in (self.hovered, self.selected) if n in self.node_items]
        near = self.hover_set or set()
        order = forced + [n for n in self._by_degree if n in near] + self._by_degree
        taken = Taken()
        done: set[str] = set()
        for note_id in order:
            if note_id in done:
                continue
            done.add(note_id)
            item = self.node_items[note_id]
            label = item.label
            show = False
            if (self.show_labels or note_id in forced) and shown.contains(item.pos()):
                at = self.mapFromScene(item.pos())
                box = QRectF(
                    at.x() - label.width / 2,
                    at.y() + (item.radius + 3) * scale,
                    label.width,
                    label.height,
                )
                if note_id in forced or (len(taken) < MAX_LABELS and not taken.hits(box)):
                    taken.add(box)
                    show = True
            label.setVisible(show)

    def scrollContentsBy(self, dx: int, dy: int) -> None:  # noqa: N802
        super().scrollContentsBy(dx, dy)
        self.schedule_labels()

    def resizeEvent(self, event) -> None:  # noqa: N802
        # The graph is laid out before its area has its final size (and the area changes
        # with the window and the side panels): keep it fitted to the area, not the window.
        super().resizeEvent(event)
        if self._fitted:
            self.fit()
        self.schedule_labels()

    def schedule_edges(self) -> None:
        # Restarting the timer on every move would postpone the redraw until the drop.
        if not self._edge_timer.isActive():
            self._edge_timer.start()

    def _rebuild_edges(self) -> None:
        scene = self.scene()
        for item in self.edge_items + self.hull_items:
            scene.removeItem(item)
        self.edge_items, self.hull_items = [], []
        t = theme.current()
        # One item for the lines of each link type and one for their tips, which are
        # drawn solid (and filled) whatever the line style. Implied links are fainter.
        lines: dict[tuple[str, bool], list[QPainterPath]] = {}  # (type, implied) -> its lines
        tips: dict[tuple[str, bool, bool], QPainterPath] = {}  # and whether the tip is filled
        for i, link in enumerate(self.data.links):
            shape = self._edge(i)
            if shape is None:
                continue
            kind = (link.type, link.implied)
            lines.setdefault(kind, []).append(shape.path)
            for tip, filled in _tips(shape):
                tips.setdefault((*kind, filled), QPainterPath()).addPath(tip)
        for (type_id, implied), paths in lines.items():
            own = [(p, f) for (*kind, f), p in tips.items() if kind == [type_id, implied]]
            alpha = IMPLIED_FADE if implied else 1.0
            self.edge_items += self._edge_items(type_id, paths, own, 1.6, 0.55 * alpha, 1)
        if self.show_groups:
            self._add_group_hulls(scene, t)
        self._update_overlay()
        self.schedule_labels()

    def _add_group_hulls(self, scene, t) -> None:
        """Each group's shaded area around its notes, with its name above it."""
        named: list[QRectF] = []  # the group names placed, so that none covers another
        for group, members in self.data.members().items():
            pts = [self.positions[m] for m in members if m in self.positions]
            if not pts:
                continue
            region = padded_hull(pts, 34.0)
            fill = QColor(self.data.group_color(group))
            fill.setAlphaF(0.10)  # a wash, never a saturated block
            stroke = QColor(self.data.group_color(group))
            stroke.setAlphaF(0.35)
            hull = QGraphicsPathItem(region)
            hull.setData(0, ("group", group))
            hull.setBrush(QBrush(fill))
            chosen = group == self.selected_group
            stroke.setAlphaF(0.9 if chosen else 0.35)
            hull.setPen(QPen(stroke, 2.4 if chosen else 1))
            hull.setZValue(0)
            if self.data.heat is not None:  # a diffusion plays: the groups step back
                hull.setOpacity(0.35)
            scene.addItem(hull)
            self.hull_items.append(hull)
            top = region.boundingRect()
            text = scene.addSimpleText(
                self.data.group_label(group), theme.ui_font(9, theme.QFont.Weight.DemiBold)
            )
            text.setBrush(t.q("text_secondary"))
            text.setPos(top.center().x() - text.boundingRect().width() / 2, top.top() - 20)
            _step_up(text, named)
            text.setZValue(0)
            self.hull_items.append(text)

    def _edge(self, i: int) -> EdgeShape | None:
        link = self.data.links[i]
        if link.src not in self.positions or link.dst not in self.positions:
            return None
        ends = (self.positions[link.src], self.positions[link.dst])
        kept = self._shapes.get(i)
        if kept is None or kept[0] != ends:
            kept = self._shapes[i] = (ends, self._shape(i, *ends))
        return kept[1]

    def _shape(self, i: int, start: tuple, end: tuple) -> EdgeShape:
        link = self.data.links[i]
        tip = self.data.link_tip(link)
        return edge_shape(
            link,
            QPointF(*start),
            QPointF(*end),
            self._lanes[i] * LANE_SPREAD,
            node_radius(self.data.degree.get(link.dst, 0)),
            tip is not None,
            tip or "triangle",
            start_arrow=self.data.link_start_tip(link),
            source_radius=node_radius(self.data.degree.get(link.src, 0)),
        )

    def _edge_items(
        self,
        type_id: str,
        lines: list[QPainterPath],
        tips: list[tuple[QPainterPath, bool]],
        width: float,
        alpha: float,
        z: float,
    ) -> list[QGraphicsItem]:
        """Scene items drawing *lines* (and their *tips*) in the link type's style."""
        lt = self.data.types.get(type_id)
        t = theme.current()
        color = QColor(t.entity(lt.color) if lt else t.q("text_muted"))
        color.setAlphaF(alpha)
        items: list[QGraphicsItem] = [
            LinkLines(lines, link_pen(color, width, lt.line_style if lt else "solid"))
        ]
        for path, filled in tips:
            tip = QGraphicsPathItem(path)
            tip.setPen(tip_pen(color, width, filled))
            tip.setBrush(color if filled else Qt.BrushStyle.NoBrush)
            items.append(tip)
        for item in items:
            item.setZValue(z)
            self.scene().addItem(item)
        return items

    def set_hover(self, note_id: str | None) -> None:
        self.hovered = note_id
        self.hover_set = (
            None if note_id is None else {note_id} | self._neighbors.get(note_id, set())
        )
        self._update_overlay()
        self.schedule_labels()
        self.scene().update()

    def _update_overlay(self) -> None:
        """Isolate the hovered (or selected) note's links: dim the rest, draw its own links
        on top in their type colours, and label each with its type."""
        scene = self.scene()
        for item in self.overlay_items:
            scene.removeItem(item)
        self.overlay_items = []
        focus = self.hovered or self.selected
        active = focus is not None and focus in self.positions
        for item in self.edge_items:
            item.setOpacity(0.3 if active else 1.0)
        if not active:
            return
        for i, link in enumerate(self.data.links):
            if focus not in (link.src, link.dst):
                continue
            shape = self._edge(i)
            if shape is None:
                continue
            self.overlay_items += self._edge_items(
                link.type, [shape.path], _tips(shape), 2.6, 0.6 if link.implied else 1.0, 1.5
            )
        font = theme.ui_font(8)
        here = QPointF(*self.positions[focus])
        for other, text in self.data.neighbour_labels(focus).items():
            if other in self.positions:
                label = EdgeLabel(label_point(here, QPointF(*self.positions[other])), text, font)
                scene.addItem(label)
                self.overlay_items.append(label)

    # --- groups: click an area to select it, drag to move its notes, right-click ------

    def _group_at(self, pos) -> object:
        for item in self.items(pos):
            if isinstance(item, NodeItem):
                return None  # a note on top of the area wins
            tag = item.data(0)
            if isinstance(tag, tuple) and tag[0] == "group":
                return tag[1]
        return None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        group = (
            self._group_at(event.position().toPoint())
            if self.show_groups and event.button() == Qt.MouseButton.LeftButton
            else None
        )
        if group is None:
            left = event.button() == Qt.MouseButton.LeftButton
            if left and self.selected_group is not None:
                self.selected_group = None
                self.schedule_edges()
            on_node = any(isinstance(i, NodeItem) for i in self.items(event.position().toPoint()))
            self._void_press = event.position() if left and not on_node else None
            super().mousePressEvent(event)
            return
        self._pick_group(group)
        self._group_drag = (group, self.mapToScene(event.position().toPoint()))
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        event.accept()

    def _pick_group(self, group: object) -> None:
        self.selected_group = group
        if self.selected is not None:  # picking an area is clicking off the note
            self.hover_set = None
            self.select(None)
        self.schedule_edges()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        group = self._group_at(event.pos()) if self.show_groups else None
        if group is None:  # a note shows its own menu
            super().contextMenuEvent(event)
            return
        self._pick_group(group)
        event.accept()
        self.groupMenu.emit(group, event.globalPos())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._group_drag is None:
            super().mouseMoveEvent(event)
            return
        group, last = self._group_drag
        here = self.mapToScene(event.position().toPoint())
        delta = here - last
        for note_id in self.data.ids:
            item = self.node_items.get(note_id)
            if group in self.data.groups_of(note_id) and item is not None:
                item.moveBy(delta.x(), delta.y())  # itemChange updates positions and edges
        self._group_drag = (group, here)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._group_drag is None:
            press, self._void_press = self._void_press, None
            super().mouseReleaseEvent(event)
            # A click on empty space (not a drag to pan) clears the selection.
            if press is not None and (event.position() - press).manhattanLength() < 5:
                self.hover_set = None
                self.select(None)
            elif press is not None:
                self._fitted = False  # the reader panned
            return
        self._group_drag = None
        self.unsetCursor()
        event.accept()

    def select(self, note_id: str | None) -> None:
        self.selected = note_id
        self._update_overlay()
        self.schedule_labels()
        self.scene().update()
        if note_id:
            self.nodeSelected.emit(note_id)

    def focus_node(self, note_id: str) -> None:
        item = self.node_items.get(note_id)
        if item:
            self.select(note_id)
            self.centerOn(item)

    def fit(self) -> None:
        rect = self.scene().itemsBoundingRect()
        if rect.isEmpty():
            return
        self.fitInView(rect.adjusted(-40, -40, 40, 40), Qt.AspectRatioMode.KeepAspectRatio)
        if self.transform().m11() > 1.6:
            self.resetTransform()
            self.scale(1.6, 1.6)
            self.centerOn(rect.center())
        self._fitted = True  # until the reader zooms or pans, a resize fits it again
        self.schedule_labels()

    def zoom(self, factor: float) -> None:
        self.scale(factor, factor)
        self._fitted = False
        self.schedule_labels()

    def wheelEvent(self, event) -> None:  # noqa: N802
        self.zoom(1.15 if event.angleDelta().y() > 0 else 1 / 1.15)

    def render_image(self, scale: float = 2.0) -> QImage:
        return render_scene(self.scene(), 30, scale)


__all__ = ["Graph2DView", "MAX_GROUP_COLORS", "node_radius"]
