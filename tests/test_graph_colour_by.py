# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""Choosing what the graph is coloured by redraws it at once."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import pump, window  # noqa: F401,E402  (fixtures)


def test_colour_by_redraws_the_graph(window):
    for title, body, tag in (
        ("Spaced repetition", "Reviews at growing intervals beat cramming.", "memory"),
        ("Forgetting curve", "Memories fade fast unless they are reviewed.", "memory"),
        ("Deep work", "Long focused sessions without distraction.", "focus"),
        ("Flow state", "Absorbed in a task that is hard enough.", "focus"),
    ):
        window.vault.create_note(title, body, tags=[tag])
    window.show_page(1)
    pump(400)
    graph = window.graph
    assert graph.legend_title.text() == "Tags"

    graph.color_by.setCurrentIndex(graph.color_by.findData("kmeans"))
    pump(400)
    assert graph.k.isEnabled()
    assert graph.legend_title.text() == "Clusters"
    assert graph.legend.item(0).text().startswith("Cluster 1")

    graph.color_by.setCurrentIndex(graph.color_by.findData("tag"))
    pump(400)
    assert not graph.k.isEnabled()
    assert graph.legend_title.text() == "Tags"
