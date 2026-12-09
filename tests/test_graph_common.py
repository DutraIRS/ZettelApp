"""Geometry shared by the 2D and 3D graph: parallel links fan out and share one label."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtGui")

from PySide6.QtCore import QPointF  # noqa: E402

from zettelapp.core.models import DEFAULT_LINK_TYPES, Link  # noqa: E402
from zettelapp.ui.graph_common import (  # noqa: E402
    GraphData,
    edge_shape,
    label_point,
    parallel_lanes,
)


def _link(src, dst, kind="related"):
    return Link(src, dst, kind)


def test_links_between_the_same_notes_get_separate_lanes():
    links = [
        _link("a", "b"),
        _link("a", "b", "supports"),
        _link("b", "a", "extends"),
        _link("a", "c"),
    ]
    assert parallel_lanes(links) == [-1.0, 0.0, 1.0, 0.0]
    assert parallel_lanes(links[:2]) == [-0.5, 0.5]


def test_opposite_links_in_different_lanes_bow_to_different_sides():
    a, b = QPointF(0, 0), QPointF(100, 0)
    there = edge_shape(_link("a", "b"), a, b, -10, 8, directed=True)
    back = edge_shape(_link("b", "a"), b, a, 10, 8, directed=True)
    top = there.path.boundingRect()
    bottom = back.path.boundingRect()
    assert top.top() < -9 and top.bottom() <= 0.5  # bows to one side ...
    assert bottom.bottom() > 9 and bottom.top() >= -0.5  # ... and the other to the other
    assert there.arrow is not None and back.arrow is not None
    straight = edge_shape(_link("a", "c"), a, b, 0, 8, directed=False)
    assert straight.arrow is None and straight.path.boundingRect().height() == 0


def test_neighbour_labels_read_from_the_focused_note():
    types = {lt.id: lt for lt in DEFAULT_LINK_TYPES}
    data = GraphData(
        ["a", "b", "c"],
        {},
        [_link("a", "b", "supports"), _link("b", "a", "supports"), _link("c", "a")],
        {},
        types=types,
    )
    assert data.neighbour_labels("a") == {"b": "Supports · Supported by", "c": "Related to"}
    assert data.neighbour_labels("b") == {"a": "Supported by · Supports"}
    point = label_point(QPointF(0, 0), QPointF(100, 0))
    assert 50 < point.x() < 70  # past the middle, towards the neighbour


@pytest.mark.parametrize("arrow", ["triangle", "open", "diamond", "circle", "bar"])
@pytest.mark.parametrize("bend", [0.0, 25.0])
def test_tips_touch_the_target_circle_and_follow_curves(arrow, bend):
    import math

    a, b, radius = QPointF(0, 0), QPointF(200, 0), 12
    shape = edge_shape(_link("a", "b"), a, b, bend, radius, directed=True, arrow=arrow)
    tip = shape.arrow.boundingRect()
    nearest = min(
        math.hypot(p.x() - b.x(), p.y() - b.y())
        for p in (shape.arrow.pointAtPercent(i / 50) for i in range(51))
    )
    assert radius + 2 < nearest < radius + 4  # just outside the note's circle
    assert shape.filled == (arrow in ("triangle", "diamond", "circle"))
    end = shape.path.currentPosition()
    assert math.hypot(end.x() - b.x(), end.y() - b.y()) >= radius + 2.5  # the line stops short
    if bend:
        # On a curve the tip turns with the curve: it sits below the straight line, on
        # the side the curve bows to, instead of on the chord.
        side = 1 if shape.path.boundingRect().bottom() > 1 else -1
        assert (tip.center().y() * side) > 0.5


def _styled_graph():
    from zettelapp.core.models import ARROW_TIPS, LINE_STYLES, LinkType

    types = {}
    for i, style in enumerate(LINE_STYLES):
        for j, tip in enumerate((None, *ARROW_TIPS)):
            lt = LinkType(f"t{i}{j}", f"T{i}{j}", f"R{i}{j}", "#2A78D6", tip is not None)
            lt.line_style, lt.arrow = style, tip or "triangle"
            types[lt.id] = lt
    ids = [f"n{i}" for i in range(8)]
    links = [
        Link(ids[k % 8], ids[(k * 3 + 1) % 8], type_id)
        for k, type_id in enumerate(types)
        if ids[k % 8] != ids[(k * 3 + 1) % 8]
    ]
    links += [Link("n0", "n1", type_id) for type_id in list(types)[:4]]  # curved lanes
    degree = {i: sum(i in (l.src, l.dst) for l in links) for i in ids}
    return GraphData(ids, {i: i.upper() for i in ids}, links, degree, types=types)


def test_both_graph_views_paint_every_line_style_and_tip():
    """Painting runs Python code; grabbing turns a painting error into a test failure."""
    import math

    from PySide6.QtWidgets import QApplication

    from zettelapp.ui.graph2d import Graph2DView
    from zettelapp.ui.graph3d import Graph3DView

    QApplication.instance() or QApplication(["test"])
    data = _styled_graph()
    flat = {i: (200 * math.cos(k), 200 * math.sin(k)) for k, i in enumerate(data.ids)}
    deep = {i: (*xy, 50.0 * (k % 3)) for k, (i, xy) in enumerate(flat.items())}
    view2d, view3d = Graph2DView(), Graph3DView()
    for view, positions in ((view2d, flat), (view3d, deep)):
        view.resize(640, 480)
        view.set_graph(data, positions, show_groups=True, show_labels=True)
        assert not view.grab().isNull()
        view.select(data.ids[0]) if view is view2d else view.focus_node(data.ids[0])
        assert not view.grab().isNull()
    assert not view2d.render_image().isNull()


def test_3d_group_hulls_are_depth_aware_and_survive_rotation_and_single_member_groups():
    """The 3D group hulls must shrink/fade with distance (not look like flat 2D stickers)."""
    import math

    from PySide6.QtWidgets import QApplication

    from zettelapp.ui.graph3d import Graph3DView

    QApplication.instance() or QApplication(["test"])
    data = _styled_graph()
    # Spread members across distinct depths, including a lone-member group (hull fallback).
    deep = {
        i: (200 * math.cos(k), 200 * math.sin(k), 300.0 * (k % 4 - 1.5))
        for k, i in enumerate(data.ids)
    }
    data.group_of = {i: k % 3 for k, i in enumerate(data.ids)}
    data.group_of[data.ids[-1]] = 3  # a group of exactly one note
    data.group_names = ["Alpha", "Beta", "Gamma", "Lone"]

    view = Graph3DView()
    view.resize(640, 480)
    view.set_graph(data, deep, show_groups=True, show_labels=True)
    assert not view.grab().isNull()
    for yaw in (0.3, 1.1, 2.4, -0.8):
        view.yaw = yaw
        view.pitch = 0.2
        assert not view.grab().isNull()  # no exception while rotating through every angle


def _right_click(widget, pos):
    from PySide6.QtGui import QContextMenuEvent
    from PySide6.QtWidgets import QApplication

    event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, pos, widget.mapToGlobal(pos))
    QApplication.sendEvent(widget, event)


def test_clicking_a_group_area_selects_it_and_dragging_moves_all_its_notes():
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from zettelapp.ui.graph2d import Graph2DView

    QApplication.instance() or QApplication(["test"])
    data = _styled_graph()
    members = data.ids[:2]
    data.group_of = {i: (0 if i in members else 1) for i in data.ids}
    data.group_names = ["Near", "Far"]
    positions = {i: (1000.0 + 300 * k, 1000.0) for k, i in enumerate(data.ids)}
    positions[members[0]], positions[members[1]] = (0.0, 0.0), (60.0, 0.0)
    view = Graph2DView()
    view.resize(800, 600)
    view.show()
    view.set_graph(data, positions, show_groups=True, show_labels=False)
    QApplication.processEvents()  # a resize while fitted fits again: let it happen first
    view.zoom(1.0)  # as if the reader had zoomed, so nothing fits it again
    view.resetTransform()
    view.centerOn(30, 0)
    QApplication.processEvents()

    blob = view.mapFromScene(30, 28)  # inside the padded area, between the two notes
    assert view._group_at(blob) == 0
    before = {m: view.positions[m] for m in data.ids}
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=blob)
    assert view.selected_group == 0
    QTest.mouseMove(view.viewport(), blob + QPoint(40, 25))
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=blob + QPoint(40, 25))

    for m in members:
        assert view.positions[m] == (before[m][0] + 40, before[m][1] + 25)
    for other in data.ids[2:]:
        assert view.positions[other] == before[other]  # other groups stay put

    # A left click only picks the area; the right button opens its menu.
    menus = []
    view.groupMenu.connect(lambda group, _where: menus.append(group))
    moved = blob + QPoint(40, 25)
    QTest.qWait(60)  # the areas follow their notes on a timer
    view.selected_group = None
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=moved)
    assert view.selected_group == 0 and menus == []
    view.selected_group = None
    _right_click(view.viewport(), moved)
    assert view.selected_group == 0 and menus == [0]
    _right_click(view.viewport(), view.mapFromScene(*view.positions[members[0]]))
    assert menus == [0]  # on a note, its own menu


def test_dragging_a_3d_group_area_moves_only_its_notes():
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from zettelapp.ui.graph3d import Graph3DView

    QApplication.instance() or QApplication(["test"])
    data = _styled_graph()
    members = data.ids[:2]
    data.group_of = {i: (0 if i in members else 1) for i in data.ids}
    data.group_names = ["Near", "Far"]
    positions = {i: (5.0 + k, 5.0, 0.0) for k, i in enumerate(data.ids)}
    positions[members[0]], positions[members[1]] = (-0.2, 0.0, 0.0), (0.2, 0.0, 0.0)
    view = Graph3DView()
    view.resize(800, 600)
    view.show()
    view.set_graph(data, positions, show_groups=True, show_labels=False)
    QApplication.processEvents()
    view.grab()  # populate projected positions and scales

    region = next(region for group, _idx, _depth, region in view._group_regions() if group == 0)
    bounds = region.boundingRect().toAlignedRect()
    blob = next(
        QPoint(x, y)
        for y in range(bounds.top(), bounds.bottom() + 1, 4)
        for x in range(bounds.left(), bounds.right() + 1, 4)
        if view._group_at(QPointF(x, y)) == 0 and view._node_at(QPointF(x, y)) is None
    )
    before = view.points.copy()
    QTest.mousePress(view, Qt.MouseButton.LeftButton, pos=blob)
    QTest.mouseMove(view, blob + QPoint(40, 25))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, pos=blob + QPoint(40, 25))

    moved = [view._index[m] for m in members]
    still = [view._index[m] for m in data.ids[2:]]
    assert np.any(view.points[moved] != before[moved])
    assert np.array_equal(view.points[still], before[still])

    # A left click only picks the area; the right button opens its menu.
    menus = []
    view.groupMenu.connect(lambda group, _where: menus.append(group))
    view.grab()
    blob = next(
        QPoint(x, y)
        for y in range(0, view.height(), 4)
        for x in range(0, view.width(), 4)
        if view._group_at(QPointF(x, y)) == 0 and view._node_at(QPointF(x, y)) is None
    )
    view.selected_group = None
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=blob)
    assert view.selected_group == 0 and menus == []
    view.selected_group = None
    _right_click(view, blob)
    assert view.selected_group == 0 and menus == [0]
    assert not view.grab().isNull()  # drawn as the chosen one
    QTest.mouseClick(view, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
    assert view.selected_group is None


def test_ctrl_dragging_a_3d_note_moves_only_that_note_and_plain_dragging_orbits():
    import numpy as np
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from zettelapp.ui.graph3d import Graph3DView

    QApplication.instance() or QApplication(["test"])
    data = _styled_graph()
    positions = {i: (0.4 * k - 0.4, 0.1 * k, 0.0) for k, i in enumerate(data.ids)}
    view = Graph3DView()
    view.resize(800, 600)
    view.show()
    view.set_graph(data, positions, show_groups=False, show_labels=False)
    QApplication.processEvents()
    view.grab()  # populate projected positions and scales

    target = data.ids[0]
    start = QPoint(*map(int, view._screen[view._index[target]]))
    before = view.points.copy()
    ctrl = Qt.KeyboardModifier.ControlModifier
    QTest.mousePress(view, Qt.MouseButton.LeftButton, ctrl, start)
    QTest.mouseMove(view, start + QPoint(60, 30))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, ctrl, start + QPoint(60, 30))
    view.grab()

    others = [view._index[i] for i in data.ids[1:]]
    assert not np.array_equal(view.points[view._index[target]], before[view._index[target]])
    assert np.array_equal(view.points[others], before[others])
    landed = view._screen[view._index[target]]
    assert abs(landed[0] - (start.x() + 60)) < 6 and abs(landed[1] - (start.y() + 30)) < 6

    yaw = view.yaw
    QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    QTest.mouseMove(view, start + QPoint(60, 0))
    QTest.mouseRelease(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    assert view.yaw != yaw  # a plain drag still orbits, even from a note


def test_a_click_on_empty_space_clears_the_selection_but_a_pan_does_not():
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from zettelapp.ui.graph2d import Graph2DView

    QApplication.instance() or QApplication(["test"])
    data = _styled_graph()
    positions = {i: (300.0 * k, 0.0) for k, i in enumerate(data.ids)}
    view = Graph2DView()
    view.resize(800, 600)
    view.show()
    view.set_graph(data, positions, show_groups=False, show_labels=False)
    view.resetTransform()
    view.centerOn(0, 0)
    QApplication.processEvents()
    empty = view.mapFromScene(150, 250)

    view.select(data.ids[0])
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=empty)
    QTest.mouseMove(view.viewport(), empty + QPoint(60, 40))
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=empty + QPoint(60, 40))
    assert view.selected == data.ids[0]  # dragging pans and keeps the selection

    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=empty)
    assert view.selected is None


def test_an_undirected_link_both_notes_write_is_drawn_once():
    from zettelapp.core.graph import merge_reciprocal

    links = [
        Link("a", "b", "related"),
        Link("b", "a", "related"),
        Link("a", "b", "supports"),
        Link("b", "a", "supports"),  # directed: two different relations
    ]
    kept = merge_reciprocal(links, {"related"})
    assert kept == [links[0], links[2], links[3]]


def test_groups_of_and_members_cover_overlapping_clusters():
    from zettelapp.ui.graph_common import MAX_GROUP_COLORS, GraphData

    data = GraphData(
        ["a", "b", "c", "d"],
        {i: i for i in "abcd"},
        [],
        {},
        group_of={"a": 0, "b": 0, "c": 1, "d": None},
        group_names=["Grammar", "Latin"],
        extra_groups={"a": {1}},  # a note of the grammar cluster is also Latin
    )
    assert data.groups_of("a") == [0, 1]  # its colour stays its own cluster
    assert data.groups_of("b") == [0] and data.groups_of("d") == []
    members = data.members()
    assert members == {0: ["a", "b"], 1: ["a", "c"]}  # the note is in both hulls
    assert max(members) < MAX_GROUP_COLORS
