"""Implied links in the window: the links panel, the options and the graph."""

import pytest

pytest.importorskip("PySide6")

from tests.test_ui_smoke import pump, wait_until, window  # noqa: E402, F401
from zettelapp import settings  # noqa: E402


def _chain(vault, transitive=True):
    part = vault.link_type_map()["part_of"]
    part.transitive = transitive
    vault.save_link_type(part)
    a, b, c = (vault.create_note(t, "") for t in ("Wheel", "Car", "Fleet"))
    vault.add_link(a.id, b.id, "part_of")
    vault.add_link(b.id, c.id, "part_of")
    return a, b, c


def test_the_links_panel_lists_them_apart_and_opens_them(window):  # noqa: F811
    from PySide6.QtCore import Qt

    a, b, c = _chain(window.vault)
    side = window.side
    window.open_note(b.id)
    pump(100)
    assert side.implied.isHidden() and side.implied_head.isHidden()  # linked to both itself
    window.open_note(a.id)
    pump(100)
    assert side.outgoing.count() == 1 and side.implied.count() == 1
    assert not side.implied.isHidden() and side.implied_note.isHidden()
    row = side.implied.item(0)
    assert row.text() == "Fleet\nPart of · via Car"
    assert row.data(Qt.ItemDataRole.UserRole)[1] == c.id
    side.implied.itemActivated.emit(row)
    pump(100)
    assert window.current_note_id() == c.id
    assert side.implied.item(0).text() == "Wheel\nContains · via Car"


def test_an_implied_link_has_nothing_of_its_own_to_change(window, monkeypatch):  # noqa: F811
    from PySide6.QtWidgets import QMenu

    from zettelapp.ui import side_panel

    a, _b, _c = _chain(window.vault)
    window.open_note(a.id)
    pump(100)
    shown = []

    class Menu(QMenu):
        def exec(self, *_args):
            shown.append([action.text() for action in self.actions()])

    monkeypatch.setattr(side_panel, "QMenu", Menu)
    for widget in (window.side.implied, window.side.outgoing):
        window.side._link_menu(widget, widget.visualItemRect(widget.item(0)).center())
    assert shown[0] == ["Open note"] and len(shown[1]) > 1


def test_the_options_make_a_type_transitive(window):  # noqa: F811
    from zettelapp.ui.settings_dialog import OptionsDialog

    a, _b, _c = _chain(window.vault, transitive=False)
    window.open_note(a.id)
    dialog = OptionsDialog(window, "Link types")
    ids = [lt.id for lt in dialog._types]
    dialog.types_list.setCurrentRow(ids.index("part_of"))
    assert not dialog.type_transitive.isChecked()
    assert dialog.type_transitive.text() == "Transitive: A → B → C means A → C"
    dialog.type_directed.setChecked(False)
    assert dialog.type_transitive.text() == "Transitive: A – B – C means A – C"
    dialog.type_directed.setChecked(True)
    dialog.type_transitive.setChecked(True)
    dialog.types_list.setCurrentRow(ids.index("supports"))  # another type has its own setting
    assert not dialog.type_transitive.isChecked()
    assert dialog.apply()
    dialog.close()
    pump(100)
    assert [lt.id for lt in window.vault.link_types() if lt.transitive] == ["part_of"]
    assert window.side.implied.count() == 1  # the open note shows them at once


def test_the_graph_draws_them_only_when_asked_and_moves_no_note(window):  # noqa: F811
    a, _b, c = _chain(window.vault, transitive=False)
    window.show_page(1)
    pump(400)
    graph = window.graph
    graph._fill_types()
    assert graph.implied_box.isHidden()  # no type is transitive: nothing to show

    part = window.vault.link_type_map()["part_of"]
    part.transitive = True
    window.vault.save_link_type(part)
    graph._fill_types()
    assert not graph.implied_box.isHidden() and not graph.implied_box.isChecked()
    graph.refresh()
    pump(400)
    data = graph.view2d.data
    assert len(data.links) == 2
    where = {i: tuple(p) for i, p in graph.view2d.positions.items()}
    said = graph.info.text()

    graph.implied_box.setChecked(True)
    wait_until(lambda: graph.view2d.data is not data)
    data = graph.view2d.data
    assert settings.get(settings.GRAPH_IMPLIED, False)
    assert [(l.src, l.dst) for l in data.links if l.implied] == [(a.id, c.id)]
    assert len(data.own_links) == 2 and graph.info.text() == said
    assert {i: tuple(p) for i, p in graph.view2d.positions.items()} == where
    graph.view2d.grab()

    graph.hidden_types.add("part_of")
    graph.refresh()
    pump(400)
    assert not graph.view2d.data.links
