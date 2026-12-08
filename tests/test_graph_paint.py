"""The graph views' faster drawing keeps the picture: see zettelapp/ui/graph_paint.py."""

import math

import pytest


@pytest.fixture
def app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication(["test"])


def _alpha_at(scale: float, *spots: tuple[int, int]) -> list[int]:
    """The alpha at *spots* of two crossing half-faded links drawn at *scale*."""
    from PySide6.QtCore import QPointF, QRectF
    from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath
    from PySide6.QtWidgets import QGraphicsScene

    from zettelapp.ui.graph_paint import LinkLines
    from zettelapp.ui.link_style import link_pen

    paths = []
    for start, end in (((0, 0), (100, 100)), ((0, 100), (100, 0))):
        path = QPainterPath(QPointF(*start))
        path.lineTo(QPointF(*end))
        paths.append(path)
    color = QColor("#2a78d6")
    color.setAlphaF(0.5)
    scene = QGraphicsScene()
    scene.addItem(LinkLines(paths, link_pen(color, 4.0, "solid")))
    side = int(100 * scale)
    image = QImage(side, side, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    scene.render(painter, QRectF(0, 0, side, side), QRectF(0, 0, 100, 100))
    painter.end()
    return [image.pixelColor(x, y).alpha() for x, y in spots]


@pytest.mark.parametrize("scale", [0.2, 1.0, 3.0])  # thinner than a pixel, and wider
def test_links_of_a_type_do_not_darken_where_they_cross(app, scale):
    middle, quarter = int(50 * scale), int(25 * scale)
    crossing, alone = _alpha_at(scale, (middle, middle), (quarter, quarter))
    assert alone > 0
    # Drawn one over the other, the crossing would be about half as strong again.
    assert crossing <= alone * 1.2


def test_a_title_is_drawn_once_and_reused(app):
    from PySide6.QtGui import QColor, QImage, QPainter

    from zettelapp.ui import graph_paint, theme

    image = QImage(200, 40, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(0)
    painter = QPainter(image)
    font = theme.ui_font(9)
    graph_paint._pictures.clear()
    graph_paint.draw_title(painter, 5, 25, "Spacing", font, QColor("black"))
    first = [pixmap.cacheKey() for pixmap, _corner in graph_paint._pictures.values()]
    graph_paint.draw_title(painter, 60, 25, "Spacing", font, QColor("black"), 0.5)
    assert [pixmap.cacheKey() for pixmap, _corner in graph_paint._pictures.values()] == first
    assert len(first) == 2  # the halo and the letters
    assert painter.opacity() == 1.0
    painter.end()
    assert any(image.pixelColor(x, 20).alpha() for x in range(200))


def test_only_so_many_title_pictures_are_kept(app, monkeypatch):
    from PySide6.QtGui import QColor, QImage, QPainter

    from zettelapp.ui import graph_paint, theme

    monkeypatch.setattr(graph_paint, "PICTURES_KEPT", 6)
    graph_paint._pictures.clear()
    image = QImage(200, 40, QImage.Format.Format_ARGB32_Premultiplied)
    painter = QPainter(image)
    for k in range(10):
        graph_paint.draw_title(painter, 5, 25, f"Note {k}", theme.ui_font(9), QColor("black"))
    painter.end()
    assert len(graph_paint._pictures) == 6


def test_dragging_a_note_redoes_only_its_own_links(app):
    from zettelapp.core.models import Link
    from zettelapp.ui.graph2d import Graph2DView
    from zettelapp.ui.graph_common import GraphData

    ids = ["a", "b", "c", "d"]
    links = [Link("a", "b", "related"), Link("c", "d", "related")]
    data = GraphData(ids, {i: i for i in ids}, links, {i: 1 for i in ids})
    positions = {i: (100 * math.cos(k), 100 * math.sin(k)) for k, i in enumerate(ids)}
    view = Graph2DView()
    view.set_graph(data, positions, show_groups=False, show_labels=False)
    moved, still = view._edge(0), view._edge(1)

    view.node_items["a"].moveBy(30, 0)
    view._rebuild_edges()

    assert view._edge(0) is not moved
    assert view._edge(1) is still
    assert view._edge(0).path.elementAt(0).x == pytest.approx(positions["a"][0] + 30)
