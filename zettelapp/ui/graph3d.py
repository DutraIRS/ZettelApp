"""3D knowledge graph rendered with QPainter: orbit, zoom, depth cues and group halos."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from zettelapp.i18n import _
from zettelapp.ui import theme
from zettelapp.ui.graph2d import LANE_SPREAD, MAX_LABELS, Taken, node_radius
from zettelapp.ui.graph_common import (
    GraphData,
    draw_edge_label,
    edge_shape,
    label_point,
    padded_hull,
    parallel_lanes,
)
from zettelapp.ui.graph_paint import draw_title
from zettelapp.ui.link_style import draw_tip, link_pen


class Graph3DView(QWidget):
    nodeActivated = Signal(str)
    nodeSelected = Signal(str)
    nodeMenu = Signal(str, object)
    groupMenu = Signal(object, object)  # a group's area right-clicked: group, where

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAccessibleName(_("Knowledge graph in 3D"))
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.data = GraphData([], {}, [], {})
        self.points = np.zeros((0, 3))
        self.yaw, self.pitch, self.zoom_level = 0.6, -0.35, 1.0
        self.show_groups = True
        self.show_labels = True
        self.hovered: str | None = None
        self.selected: str | None = None
        self.selected_group: object = None  # a group picked by clicking its area
        self._screen = np.zeros((0, 2))
        self._scale = np.zeros(0)
        self._drag_from: QPointF | None = None
        self._dragged = False
        self._group_drag: tuple[object, QPointF] | None = None  # group, last screen point
        self._node_drag: tuple[int, QPointF] | None = None  # note index, last screen point
        self._neighbors: dict[str, set[str]] = {}
        self._lanes: list[float] = []
        self._index: dict[str, int] = {}
        self._label_texts: dict[str, tuple[str, float]] = {}  # elided title, width
        self._auto_rotate = False
        self.rotate_timer = QTimer(self, interval=33, timeout=self._spin)

    def set_graph(
        self,
        data: GraphData,
        positions: dict[str, tuple[float, ...]],
        show_groups: bool,
        show_labels: bool,
    ) -> None:
        self.data = data
        self.show_groups = show_groups
        self.selected_group = None
        self.show_labels = show_labels
        pts = np.array(
            [positions.get(i, (0.0, 0.0, 0.0))[:3] for i in data.ids], dtype=float
        ).reshape(-1, 3)
        if len(pts):
            # Centred on the middle of its extent, not on the mean: a dense group would
            # pull the mean, and the graph would sit off the middle of its area.
            pts -= (pts.min(axis=0) + pts.max(axis=0)) / 2
            radius = np.linalg.norm(pts, axis=1).max()
            pts /= radius if radius > 0 else 1.0
        self.points = pts
        self._index = {node: i for i, node in enumerate(data.ids)}
        self._neighbors = {}
        for l in data.links:
            self._neighbors.setdefault(l.src, set()).add(l.dst)
            self._neighbors.setdefault(l.dst, set()).add(l.src)
        self._lanes = parallel_lanes(data.links)
        self._label_texts = {}
        self.update()

    def set_auto_rotate(self, on: bool) -> None:
        self._auto_rotate = on
        if on and self.isVisible():
            self.rotate_timer.start()
        else:
            self.rotate_timer.stop()

    def hideEvent(self, event) -> None:  # noqa: N802
        self.rotate_timer.stop()
        super().hideEvent(event)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self._auto_rotate:
            self.rotate_timer.start()

    def _spin(self) -> None:
        self.yaw += 0.008
        self.update()

    def fit(self) -> None:
        self.zoom_level = 1.0
        self.update()

    def zoom(self, factor: float) -> None:
        self.zoom_level = float(np.clip(self.zoom_level * factor, 0.3, 8.0))
        self.update()

    def focus_node(self, note_id: str) -> None:
        self.selected = note_id
        i = self._index.get(note_id)
        if i is not None:  # turn the camera so the node faces the viewer
            x, y, z = self.points[i]
            self.yaw = -math.atan2(x, z) if (x or z) else self.yaw
            self.pitch = math.atan2(y, math.hypot(x, z))
        self.update()

    # --- projection -----------------------------------------------------------

    def _rotation(self) -> np.ndarray:
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        rot_y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        rot_x = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
        return rot_x @ rot_y

    def _project(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        q = self.points @ self._rotation().T
        camera = 3.2
        f = min(self.width(), self.height()) * 0.36 * self.zoom_level
        scale = f * camera / (camera - q[:, 2])
        screen = np.column_stack(
            [self.width() / 2 + q[:, 0] * scale, self.height() / 2 - q[:, 1] * scale]
        )
        depth = (q[:, 2] + 1) / 2  # 0 = far, 1 = near
        return screen, scale, np.clip(depth, 0, 1)

    def paintEvent(self, event) -> None:  # noqa: N802
        t = theme.current()
        painter = QPainter(self)
        painter.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
        )
        painter.fillRect(self.rect(), t.q("surface"))
        if not len(self.points):
            painter.setPen(t.q("text_muted"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, _("No notes to show"))
            return
        screen, scale, depth = self._project()
        self._screen = screen
        self._scale = scale
        if self.show_groups:
            self._paint_groups(painter, t, screen, depth)
        focus = self.hovered or self.selected
        neighbors = self._neighbors.get(focus, set()) if focus else set()
        self._paint_links(painter, screen, depth, focus)
        candidates = self._paint_nodes(painter, t, screen, depth, focus, neighbors)
        self._paint_labels(painter, t, candidates)
        self._paint_edge_labels(painter, screen, focus)
        self._paint_hint(painter, t)

    def _paint_groups(self, painter: QPainter, t, screen, depth) -> None:
        """Each group's region with its name, names stepped up past one another."""
        label_font = theme.ui_font(9, theme.QFont.Weight.DemiBold)
        label_metrics = QFontMetricsF(label_font)
        taken: list[QRectF] = []  # group names already placed, so none covers another
        for group, _idx, _depth, region in self._group_regions(screen, depth):
            diffusing = self.data.heat is not None  # then the groups step back
            fill = QColor(self.data.group_color(group))
            fill.setAlphaF(0.06 if diffusing else 0.18)
            stroke = QColor(self.data.group_color(group))
            chosen = group == self.selected_group
            stroke.setAlphaF(0.95 if chosen else 0.2 if diffusing else 0.55)
            painter.setPen(QPen(stroke, 2.8 if chosen else 1.4))
            painter.setBrush(fill)
            painter.drawPath(region)
            top = region.boundingRect()
            label = self.data.group_label(group)
            width = label_metrics.horizontalAdvance(label)
            box = QRectF(
                top.center().x() - width / 2,
                top.top() - 8 - label_metrics.ascent(),
                width,
                label_metrics.height(),
            )
            for _try in range(6):  # step up past names already there
                clash = next((r for r in taken if r.intersects(box)), None)
                if clash is None:
                    break
                box.moveBottom(clash.top() - 2)
            taken.append(box)
            painter.setFont(label_font)
            painter.setPen(t.q("text_secondary"))
            painter.drawText(QPointF(box.left(), box.top() + label_metrics.ascent()), label)

    def _paint_links(self, painter: QPainter, screen, depth, focus) -> None:
        """The links, farthest first."""
        edges = []
        for i, link in enumerate(self.data.links):
            a, b = self._index.get(link.src), self._index.get(link.dst)
            if a is not None and b is not None:
                edges.append(((depth[a] + depth[b]) / 2, a, b, i, link))
        edges.sort(key=lambda e: e[0])
        spread = LANE_SPREAD * 0.7 * min(1.6, self.zoom_level**0.5)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for d, a, b, i, link in edges:
            # The focused note's links keep their type colour and get arrows and labels;
            # every other link fades so overlapping links don't hide them.
            highlighted = focus is not None and focus in (link.src, link.dst)
            color = QColor(self.data.link_color(link))
            alpha = 0.95 if highlighted else 0.12 + 0.45 * d
            color.setAlphaF(alpha * (0.35 if focus is not None and not highlighted else 1.0))
            width = 2.4 if highlighted else 1.0 + d
            painter.setPen(link_pen(color, width, self.data.link_style(link)))
            if not highlighted and not self._lanes[i]:  # straight and without tips: a line
                painter.drawLine(QPointF(*screen[a]), QPointF(*screen[b]))
                continue
            radius = node_radius(self.data.degree.get(link.dst, 0)) * (0.55 + 0.6 * depth[b])
            tip = self.data.link_tip(link) if highlighted else None
            start = self.data.link_start_tip(link) if highlighted else None
            shape = edge_shape(
                link,
                QPointF(*screen[a]),
                QPointF(*screen[b]),
                self._lanes[i] * spread,
                radius,
                tip is not None,
                tip or "triangle",
                start_arrow=start,
                source_radius=node_radius(self.data.degree.get(link.src, 0))
                * (0.55 + 0.6 * depth[a]),
            )
            painter.drawPath(shape.path)
            if shape.arrow is not None:
                draw_tip(painter, shape.arrow, color, width, shape.filled)
            if shape.start is not None:
                draw_tip(painter, shape.start, color, width, shape.start_filled)

    def _paint_nodes(self, painter: QPainter, t, screen, depth, focus, neighbors) -> list:
        """The notes, farthest first; returns those that may get a label."""
        order = np.argsort(depth)
        area = QRectF(self.rect())
        painter.setFont(theme.ui_font(8.5))
        candidates: list[tuple[bool, float, str, QPointF, float]] = []
        for i in order:
            node = self.data.ids[i]
            d = depth[i]
            r = (
                node_radius(self.data.degree.get(node, 0))
                * (0.55 + 0.6 * d)
                * min(1.6, self.zoom_level**0.5)
            )
            color = QColor(self.data.node_color(node))
            heat = self.data.heat_of(node)
            dim = (focus is not None and node != focus and node not in neighbors) or heat == 0
            alpha = 0.9 + 0.1 * d if heat else 0.35 + 0.65 * d  # reached notes stay vivid
            color.setAlphaF(alpha * (0.3 if dim else 1.0))
            p = QPointF(*screen[i])
            if heat:  # a glow that grows with the note's share of the influence
                glow = QColor(color)
                glow.setAlphaF(0.35 * (0.35 + 0.65 * d))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(glow)
                reach = r + 2 + 9.0 * heat**0.5
                painter.drawEllipse(p, reach, reach)
            painter.setPen(QPen(t.q("surface"), 1.5))
            # Lit from the upper left, so each note reads as a sphere, not a flat disc.
            shade = QRadialGradient(p.x() - r * 0.35, p.y() - r * 0.4, r * 1.35)
            shade.setColorAt(0.0, color.lighter(165))
            shade.setColorAt(0.55, color)
            shade.setColorAt(1.0, color.darker(150))
            painter.setBrush(shade)
            painter.drawEllipse(p, r, r)
            if node in (self.selected, self.data.focus):
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(t.q("text"), 1.8))
                painter.drawEllipse(p, r + 4, r + 4)
            if (
                node in (focus,)
                or node in neighbors
                or (self.show_labels and d > 0.25 and area.contains(p))
            ):
                candidates.append((node == focus, d, node, p, r))
        return candidates

    def _paint_labels(self, painter: QPainter, t, candidates) -> None:
        font = theme.ui_font(8.5)
        metrics = QFontMetricsF(font)
        # Labels are drawn after every node, so no node covers a label. As many as fit
        # without covering one another: the focused note's first, then by links (nearer
        # ones first among equals), so zooming in shows more.
        taken = Taken()
        degree = self.data.degree

        def rank(c):
            is_focus, d, node, _p, _r = c
            return (not is_focus, -(degree.get(node, 0) + 1) * (0.5 + d))

        for is_focus, d, node, p, r in sorted(candidates, key=rank):
            if node not in self._label_texts:  # measured once: the view repaints as it turns
                text = metrics.elidedText(
                    self.data.titles.get(node) or "Untitled", Qt.TextElideMode.ElideRight, 150
                )
                self._label_texts[node] = (text, metrics.horizontalAdvance(text) + 8)
            text, width = self._label_texts[node]
            box = QRectF(p.x() - width / 2, p.y() + r + 3, width, metrics.height())
            if not is_focus and (len(taken) >= MAX_LABELS or taken.hits(box)):
                continue
            taken.add(box)
            ink = t.q("text") if is_focus else t.q("text_secondary")
            alpha = 1.0 if is_focus else 0.55 + 0.45 * d
            baseline = box.top() + metrics.ascent()
            draw_title(painter, box.left() + 4, baseline, text, font, ink, alpha)

    def _paint_edge_labels(self, painter: QPainter, screen, focus) -> None:
        """The focused note's link names, beside its links."""
        if focus is not None and focus in self._index:
            label_font = theme.ui_font(8)
            here = QPointF(*screen[self._index[focus]])
            for other, text in self.data.neighbour_labels(focus).items():
                if other in self._index:
                    there = QPointF(*screen[self._index[other]])
                    draw_edge_label(painter, label_point(here, there), text, label_font)

    def _paint_hint(self, painter: QPainter, t) -> None:
        painter.setFont(theme.ui_font(8.5))
        painter.setPen(t.q("text_muted"))
        painter.drawText(
            QRectF(10, self.height() - 24, self.width() - 20, 18),
            Qt.AlignmentFlag.AlignLeft,
            _(
                "Drag to orbit · Ctrl+drag a note to move it · wheel to zoom · "
                "double-click a note to open it"
            ),
        )

    # --- interaction ----------------------------------------------------------

    def _node_at(self, pos: QPointF) -> str | None:
        if not len(self._screen):
            return None
        d = np.hypot(self._screen[:, 0] - pos.x(), self._screen[:, 1] - pos.y())
        i = int(np.argmin(d))
        return self.data.ids[i] if d[i] <= 14 + 6 * self.zoom_level**0.5 else None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self._drag_from = event.position()
        self._dragged = False
        if event.button() != Qt.MouseButton.LeftButton:
            return
        node = self._node_at(event.position())
        if node is not None and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._node_drag = (self._index[node], self._drag_from)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif node is None and self.show_groups:
            group = self._group_at(event.position())
            if group is not None:
                self._pick_group(group)
                self._group_drag = (group, self._drag_from)
                self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def _pick_group(self, group: object) -> None:
        self.selected_group = group
        self.selected = None  # picking an area is clicking off the note
        self.update()

    def _group_regions(self, screen=None, depth=None):
        """Group indices and projected hulls, farthest first for painting."""
        if screen is None or depth is None:
            screen, _, depth = self._project()
        groups = []
        for group, members in self.data.members().items():
            idx = [self._index[m] for m in members if m in self._index]
            if idx:
                groups.append((group, idx, float(np.mean(depth[idx]))))
        groups.sort(key=lambda g: g[2])
        base = min(self.width(), self.height()) * 0.36 * self.zoom_level
        for group, idx, d in groups:
            node_r = max(
                node_radius(self.data.degree.get(self.data.ids[i], 0)) * (0.55 + 0.6 * depth[i])
                for i in idx
            )
            region = padded_hull(
                [tuple(screen[i]) for i in idx], (node_r + base * 0.16) * (0.55 + 0.6 * d)
            )
            yield group, idx, d, region

    def _group_at(self, pos: QPointF) -> object | None:
        if not len(self.points):
            return None
        for group, _idx, _depth, region in reversed(list(self._group_regions())):
            if region.contains(pos):
                return group
        return None

    def _move(self, idx: list[int], delta: QPointF) -> None:
        """Move notes parallel to the screen so they track the cursor: the screen delta
        becomes a world offset by undoing the camera rotation and their mean depth scale."""
        if not idx or not (delta.x() or delta.y()):
            return
        s = float(np.mean(self._scale[idx])) if len(self._scale) == len(self.points) else 1.0
        self.points[idx] += self._rotation().T @ np.array([delta.x() / s, -delta.y() / s, 0.0])
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        here = event.position()
        if self._node_drag is not None:
            i, last = self._node_drag
            self._move([i], here - last)
            self._node_drag = (i, here)
            return
        if self._group_drag is not None:
            group, last = self._group_drag
            if self._drag_from is not None:
                moved = here - self._drag_from
                self._dragged = self._dragged or abs(moved.x()) + abs(moved.y()) > 4
            members = self.data.members().get(group, ())
            self._move([self._index[m] for m in members if m in self._index], here - last)
            self._group_drag = (group, here)
            return
        if self._drag_from is not None and event.buttons() & Qt.MouseButton.LeftButton:
            delta = event.position() - self._drag_from
            if abs(delta.x()) + abs(delta.y()) > 2:
                self._dragged = True
            self.yaw += delta.x() * 0.01
            self.pitch = float(np.clip(self.pitch + delta.y() * 0.01, -1.5, 1.5))
            self._drag_from = event.position()
            self.update()
            return
        node = self._node_at(event.position())
        if node != self.hovered:
            self.hovered = node
            self.setToolTip(self.data.titles.get(node, "") if node else "")
            self.setCursor(
                Qt.CursorShape.PointingHandCursor if node else Qt.CursorShape.OpenHandCursor
            )
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._group_drag is not None or self._node_drag is not None:
            self._group_drag = self._node_drag = None
            self._drag_from = None
            self.unsetCursor()
            return
        if not self._dragged and event.button() == Qt.MouseButton.LeftButton:
            node = self._node_at(event.position())
            self.selected, self.selected_group = node, None
            if node:
                self.nodeSelected.emit(node)
            self.update()
        self._drag_from = None

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        node = self._node_at(event.position())
        if node:
            self.nodeActivated.emit(node)

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        pos = QPointF(event.pos())
        node = self._node_at(pos)
        if node:
            self.nodeMenu.emit(node, event.globalPos())
            return
        group = self._group_at(pos) if self.show_groups else None
        if group is not None:
            self._pick_group(group)
            self.groupMenu.emit(group, event.globalPos())

    def wheelEvent(self, event) -> None:  # noqa: N802
        self.zoom(1.12 if event.angleDelta().y() > 0 else 1 / 1.12)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.hovered = None
        self.update()

    def render_image(self):
        return self.grab().toImage()
