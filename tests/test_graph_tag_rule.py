# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""The graph tag filter's rule: a note vanishes when ANY of its tags is unticked,
even though other tags of the note are still ticked (the rule the popup explains)."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import pump, wait_until, window  # noqa: F401  (fixtures)


def _tree_item(graph, tag):
    from PySide6.QtCore import Qt

    for i in range(graph.tags_tree.topLevelItemCount()):
        item = graph.tags_tree.topLevelItem(i)
        if item.data(0, Qt.ItemDataRole.UserRole) == tag:
            return item
    return None


def test_unticking_one_tag_hides_notes_that_have_other_tags(window, tmp_path):
    from PySide6.QtCore import Qt

    window.vault.create_note("Marx meets Bourdieu", "society", tags=["livro", "sociologia"])
    window.vault.create_note("Only livro", "x", tags=["livro"])
    window.vault.create_note("Untagged", "y")
    window.show_page(1)
    pump(400)
    graph = window.graph
    assert len(graph._ids) == 3
    graph._fill_tags()  # the popup fills its rows when it opens

    item = _tree_item(graph, "livro")
    assert item is not None
    item.setCheckState(1, Qt.CheckState.Unchecked)  # the Show column
    pump(400)  # the filter timer restarts the layout
    assert "livro" in graph.hidden_tags
    titles = [window.vault.get_note(i).title for i in graph._ids]
    assert "Marx meets Bourdieu" not in titles  # it had sociologia still ticked
    assert "Only livro" not in titles
    assert "Untagged" in titles

    item.setCheckState(1, Qt.CheckState.Checked)
    pump(400)
    titles = [window.vault.get_note(i).title for i in graph._ids]
    assert "Marx meets Bourdieu" in titles


def test_all_tags_hidden_rule(window):
    from PySide6.QtCore import Qt

    window.vault.create_note("Multi", "m", tags=["livro", "sociologia"])
    window.vault.create_note("Single", "s", tags=["livro"])
    window.show_page(1)
    pump(400)
    graph = window.graph
    graph._fill_tags()
    item = _tree_item(graph, "livro")
    item.setCheckState(1, Qt.CheckState.Unchecked)
    pump(400)
    titles = [window.vault.get_note(i).title for i in graph._ids]
    assert "Multi" not in titles and "Single" not in titles  # the default rule

    graph.any_tag_box.setChecked(False)  # hide only when EVERY tag of the note is
    pump(400)
    titles = [window.vault.get_note(i).title for i in graph._ids]
    assert "Multi" in titles  # sociologia is still shown
    assert "Single" not in titles  # its only tag is hidden


def test_ontology_synonyms_and_children_share_a_graph_group(window):
    window.vault.create_note("Root note", "r", tags=["parent"])
    window.vault.create_note("Child note", "c", tags=["near"])
    window.vault.create_note("Alias note", "a", tags=["close"])
    window.vault.add_tag_relationship("parent", "near", "parent")
    window.vault.add_tag_relationship("parent", "close", "synonym")
    window.show_page(1)
    pump(400)
    graph = window.graph
    assert graph.color_by.currentData() == "tag"
    groups = {
        title: graph.view2d.data.group_of.get(nid)
        for nid, title in graph.view2d.data.titles.items()
    }
    assert groups["Child note"] == groups["Root note"] == groups["Alias note"]
    assert "Tags related as synonyms" in graph.quality.text()


def test_a_parent_tag_unticked_under_group_gathers_no_child_tags(window):
    from PySide6.QtCore import Qt

    window.vault.create_note("Rosa", "r", tags=["idiomas", "latim"])
    window.vault.create_note("Logos", "l", tags=["idiomas", "grego"])
    window.vault.create_note("Esperanto", "e", tags=["idiomas"])
    window.vault.add_tag_relationship("idiomas", "latim", "parent")
    window.vault.add_tag_relationship("idiomas", "grego", "parent")
    window.show_page(1)
    pump(400)
    graph = window.graph
    assert graph.view2d.data.group_names == ["#idiomas"]
    graph._fill_tags()
    drawn = graph.view2d.data
    _tree_item(graph, "idiomas").setCheckState(2, Qt.CheckState.Unchecked)  # the Group column
    wait_until(lambda: graph.view2d.data is not drawn)
    data = graph.view2d.data
    assert sorted(data.group_names) == ["#grego", "#latim"]
    groups = {title: data.group_of.get(nid) for nid, title in data.titles.items()}
    assert groups["Esperanto"] is None
    assert None not in (groups["Rosa"], groups["Logos"]) and groups["Rosa"] != groups["Logos"]
    assert "Tags related as synonyms" not in graph.quality.text()  # nothing is gathered now
