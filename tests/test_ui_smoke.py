"""Drives the real main window offscreen: pages, editing, suggestions, graph and dialogs."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("ZETTELAPP_SETTINGS_FILE", str(tmp_path / "settings.ini"))
    from PySide6.QtWidgets import QApplication

    from zettelapp.ui import theme
    from zettelapp.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication(["test"])
    theme.apply_theme(app, "light")
    w = MainWindow()
    w.show()
    assert w.open_vault(tmp_path / "vault")
    yield w
    from PySide6.QtCore import QThreadPool

    QThreadPool.globalInstance().waitForDone(20000)
    w.suggestions.pool.waitForDone(20000)
    w.close()
    w.deleteLater()


def pump(ms=300):
    from PySide6.QtCore import QEventLoop, QThreadPool, QTimer

    QThreadPool.globalInstance().waitForDone(20000)
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def wait_until(done, ms=10_000):
    """Pump until *done* says so: a busy computer takes longer than any fixed wait."""
    for _i in range(ms // 50):
        if done():
            return
        pump(50)
    raise AssertionError("nothing happened in time")


def test_full_workflow(window):
    from tools.demo_vault import build_demo

    ids = build_demo(window.vault)
    window.list.refresh()
    window.open_note(ids["Atomic notes"])
    window.suggestions.pool.waitForDone(20000)
    pump()
    assert window.editor.note.title == "Atomic notes"
    assert window.side.suggestions.count() > 0  # Naive Bayes suggestions arrived

    window.new_note()
    window.editor.title.setText("Retrieval and spacing")
    window.editor.body.setPlainText(
        "Testing yourself at spaced intervals. supports:: [[Spaced repetition]]"
    )
    window.editor._edited()
    window.editor.flush()
    note_id = window.current_note_id()
    assert {l.type for l in window.vault.links_from(note_id)} == {"supports"}

    for page in range(5):
        window.show_page(page)
        pump(200)
    window.show_page(1)
    pump(300)
    assert window.graph.view2d.data.ids  # the layout finished and was drawn
    window.graph.color_by.setCurrentIndex(2)  # hierarchical clusters
    window.graph.dim_group.button(1).click()  # 3D
    pump(300)
    assert len(window.graph.view3d.points) == len(window.graph.view3d.data.ids) > 0

    window.trash_note(note_id)
    assert window.vault.get_note(note_id).deleted
    window.restore_note(note_id)


def test_dialogs_construct(window):
    from zettelapp.ui.dialogs import (
        AboutDialog,
        ExportDialog,
        LinkPickerDialog,
        ShortcutsDialog,
    )
    from zettelapp.ui.settings_dialog import PAGES, OptionsDialog

    window.vault.create_note("One", "text")
    AboutDialog(window).close()
    ShortcutsDialog(window).close()
    LinkPickerDialog(window.vault, set(), window).close()
    ExportDialog(window.vault, None, window.resolve_scope, window).close()
    options = OptionsDialog(window)
    assert options.pages.count() == options.nav.count() == len(PAGES)
    options.close()


def test_the_tag_options_menu_opens_the_ontology_and_toggles_related_tags(window, monkeypatch):
    from zettelapp.ui import main_window
    from zettelapp.ui.dialogs import TagOntologyDialog

    opened = []
    monkeypatch.setattr(main_window, "run_dialog", opened.append)
    panel = window.list
    related, manage = panel.tag_options.menu().actions()
    manage.trigger()
    assert isinstance(opened[0], TagOntologyDialog)
    opened[0].deleteLater()

    window.vault.create_note("Near", tags=["near"])
    window.vault.add_tag_relationship("start", "near", "related")
    panel.refresh_tags()
    assert panel.tag_filter.findData("start") < 0  # finds nothing yet
    related.setChecked(True)
    assert panel.tag_filter.findData("start") > 0
    panel.tag_filter.setCurrentIndex(panel.tag_filter.findData("start"))
    assert [row["title"] for row in panel.model.rows] == ["Near"]


def test_the_options_page_holds_the_tag_ontology_panel_itself(window):
    from zettelapp.ui.dialogs import TagOntologyPanel
    from zettelapp.ui.settings_dialog import OptionsDialog

    window.vault.create_note("Near", tags=["near"])
    options = OptionsDialog(window, "Tag ontology")
    panel = options.pages.currentWidget().findChild(TagOntologyPanel)
    assert panel is not None and panel.vault is window.vault
    changes = []
    panel.changed.connect(lambda: changes.append(True))
    panel.source.setEditText("parent")
    panel.target.setEditText("near")
    panel.relation.setCurrentIndex(panel.relation.findData("parent"))
    panel._add()
    assert window.vault.tag_graph().descendants("parent") == {"near"}
    assert changes == [True]  # the main window hears ontology edits made in Options
    panel.graph.nodeActivated.emit("near")
    assert window.list.tag_filter.currentData() == "near"  # the tag gets shown
    options.close()


def test_a_semantic_weight_of_zero_does_not_run_the_model(window):
    from zettelapp import settings

    settings.put(settings.SEARCH_SEMANTIC_ENABLED, True)
    settings.put(settings.SEARCH_SEMANTIC_WEIGHT, 0.0)
    asked = []
    window.list.semanticRequested.connect(asked.append)
    window.list.search.setText("words")
    window.list.refresh()
    assert asked == []


def test_tag_ontology_dialog_edits_relationships(window):
    from PySide6.QtWidgets import QPushButton

    from zettelapp.ui.dialogs import TagOntologyDialog

    window.vault.create_note("Child", tags=["child"])
    dialog = TagOntologyDialog(window.vault, window)
    tabs = dialog.panel.tabs
    assert tabs.tabText(tabs.currentIndex()) == "Graph"  # it opens on the graph
    buttons = dialog.panel.findChildren(QPushButton)
    remove = next(b for b in buttons if b.text() == "Remove selected")
    assert remove.isHidden()  # it acts on the list
    tabs.setCurrentIndex(1)
    assert not remove.isHidden()
    dialog.source.setEditText("parent")
    dialog.target.setEditText("child")
    dialog._add()
    assert window.vault.tag_graph().descendants("parent") == {"child"}
    assert dialog.relationships.count() == 1
    graph = dialog.graph.data
    assert sorted(graph.ids) == ["child", "parent"]
    assert graph.group_of == {"child": 0, "parent": None}  # "parent" is on no note
    assert [(l.src, l.dst, l.type) for l in graph.links] == [("parent", "child", "parent")]
    shown = []
    dialog.tagSelected.connect(shown.append)
    dialog.graph.nodeActivated.emit("child")
    assert shown == ["child"]
    dialog = TagOntologyDialog(window.vault, window)
    dialog.relationships.setCurrentRow(0)
    dialog._remove()
    assert not window.vault.tag_relationships()
    dialog.close()


def test_note_list_search_respects_tag_filters_and_the_trash(window):
    vault, panel = window.vault, window.list
    vault.create_note("Math", "not tagged")
    vault.create_note("Algebra", "groups", tags=["math"])
    gone = vault.create_note("Math in the trash", "gone")
    vault.trash_note(gone.id)
    panel.refresh_tags()

    def titles(text):
        panel.search.setText(text)
        panel.refresh()
        return {row["title"] for row in panel.model.rows}

    assert titles("tag:math") == {"Algebra"}
    assert titles("math") == {"Math", "Algebra"}
    assert titles("zzz") == set()
    panel.trash_button.setChecked(True)
    panel.toggle_trash()
    assert titles("math") == {"Math in the trash"}


def test_search_results_show_the_part_of_the_note_that_matches(window):
    window.vault.create_note("Long", "lorem ipsum " * 40 + "needle at last " + "dolor " * 40)
    panel = window.list
    panel.search.setText("needle")
    panel.refresh()
    assert "needle" in panel.model.rows[0]["snippet"]
    panel.search.setText("")
    panel.refresh()
    assert panel.model.rows[0]["snippet"].startswith("lorem")


def test_adaptive_feedback_is_offered_only_when_on_and_changes_the_ranking(window):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from zettelapp import settings

    vault, panel = window.vault, window.list
    vault.create_note("Note about chess", "chess")
    panel.search.setText("chess")
    panel.refresh()
    position = panel.view.visualRect(panel.model.index(0)).center()

    def menu_entries() -> list[str]:
        entries = []

        def read_and_close():
            menu = QApplication.activePopupWidget()
            entries.extend(action.text() for action in menu.actions())
            menu.close()

        QTimer.singleShot(50, read_and_close)
        panel._menu(position)
        return entries

    assert "Relevant result" not in menu_entries()
    settings.put(settings.SEARCH_ADAPTIVE_ENABLED, True)
    assert {"Relevant result", "Not a relevant result"} <= set(menu_entries())

    note_id = panel.model.rows[0]["id"]
    panel._record_feedback(note_id, True)
    saved = settings.get(settings.SEARCH_ADAPTIVE_STATE)
    assert note_id not in saved and "chess" not in saved
    assert '"lexical": 1.0' in saved


def test_semantic_scores_arrive_later_and_outdated_ones_are_ignored(window):
    from zettelapp import settings

    vault, panel = window.vault, window.list
    settings.put(settings.SEARCH_SEMANTIC_ENABLED, True)
    grocery = vault.create_note("Grocery list", "bread and cheese")
    vault.create_note("Unrelated", "nothing to see")
    asked = []
    panel.semanticRequested.connect(asked.append)

    panel.search.setText("shopping")
    panel.refresh()
    panel.refresh()
    assert asked == ["shopping"]  # the same words aren't asked for again
    assert panel.model.rows == []

    panel.set_semantic_scores("older words", {grocery.id: 0.9})
    assert panel.model.rows == []
    panel.set_semantic_scores("shopping", {grocery.id: 0.9})
    assert [row["title"] for row in panel.model.rows] == ["Grocery list"]

    settings.put(settings.SEARCH_SEMANTIC_ENABLED, False)
    panel.refresh()
    assert panel.model.rows == []


def test_notes_found_only_by_meaning_say_so(window):
    from PySide6.QtCore import Qt

    from zettelapp import settings

    vault, panel = window.vault, window.list
    settings.put(settings.SEARCH_SEMANTIC_ENABLED, True)
    grocery = vault.create_note("Grocery list", "bread and cheese")
    trip = vault.create_note("Saturday", "the shopping trip")
    panel.search.setText("shopping")
    panel.refresh()
    panel.set_semantic_scores("shopping", {grocery.id: 0.9, trip.id: 0.95})
    titles = [row["title"] for row in panel.model.rows]
    rows = dict(zip(titles, panel.model.rows, strict=True))
    assert rows["Grocery list"]["meaning"]  # no word in common: found by meaning alone
    assert not rows["Saturday"]["meaning"]
    tip = panel.model.data(
        panel.model.index(titles.index("Grocery list")), Qt.ItemDataRole.ToolTipRole
    )
    assert "semantic search" in tip
    assert (
        panel.model.data(panel.model.index(titles.index("Saturday")), Qt.ItemDataRole.ToolTipRole)
        is None
    )
    panel.view.viewport().grab()  # the label is drawn without trouble


def test_the_sort_menu_orders_the_list_and_names_the_order(window):
    vault, panel = window.vault, window.list
    for title in ("Banana", "Apple", "Cherry"):
        vault.create_note(title, "text")
    panel.refresh()
    by_title = next(a for a in panel.sort_button.menu().actions() if a.data() == "title")
    by_title.trigger()
    fruit = [r["title"] for r in panel.model.rows if r["title"] in ("Apple", "Banana", "Cherry")]
    assert fruit == ["Apple", "Banana", "Cherry"]
    assert by_title.isChecked() and panel.sort_button.toolTip() == "Sort notes: Title"


def test_a_long_tag_ends_with_an_ellipsis_and_shows_in_full_on_hover():
    from PySide6.QtWidgets import QApplication

    from zettelapp.ui.widgets import ElidedComboBox

    QApplication.instance() or QApplication(["test"])
    combo = ElidedComboBox()
    combo.addItems(["#a-really-long-tag-that-cannot-fit-here  (12)", "#short"])
    combo.resize(120, 30)
    combo.grab()  # paints it
    assert combo.toolTip() == "#a-really-long-tag-that-cannot-fit-here  (12)"
    combo.setCurrentIndex(1)
    combo.grab()
    assert combo.toolTip() == ""


def test_a_new_vault_never_uses_the_previous_ones_semantic_scores(window, tmp_path):
    from zettelapp import settings

    settings.put(settings.SEARCH_SEMANTIC_ENABLED, True)
    panel = window.list
    note = window.vault.create_note("Note", "text")
    panel.search.setText("shopping")
    panel.refresh()
    panel.set_semantic_scores("shopping", {note.id: 0.9})
    assert window.open_vault(tmp_path / "second")
    assert panel._semantic_scores == {} and panel.model.rows == []


def test_notes_changing_schedule_indexing_only_when_semantic_search_is_on(window, monkeypatch):
    from zettelapp import settings
    from zettelapp.ui.window import semantic as semantic_part

    synced = []
    monkeypatch.setattr(window.semantic, "sync", synced.append)
    window.vault.create_note("Note", "text")
    assert window.semantic_timer.isActive()
    window._sync_semantic_index()
    assert synced == []  # off by default: nothing runs, nothing loads

    monkeypatch.setattr(semantic_part, "model_installed", lambda _root: True)
    settings.put(settings.SEARCH_SEMANTIC_ENABLED, True)
    window._sync_semantic_index()
    assert synced == [window.vault.folder]
    settings.put(settings.SEARCH_SEMANTIC_INDEXING, False)
    window._sync_semantic_index()
    assert len(synced) == 1


def test_semantic_search_is_not_used_without_the_model(window, monkeypatch):
    from zettelapp import settings

    settings.put(settings.SEARCH_SEMANTIC_ENABLED, True)
    asked = []
    monkeypatch.setattr(window.semantic, "search", lambda *args: asked.append(args))
    window.list.search.setText("words")
    window.list.refresh()
    assert asked == []


def test_options_offer_the_model_download_only_with_consent(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from zettelapp.ui.settings_dialog import OptionsDialog

    started = []
    monkeypatch.setattr(window.semantic, "download", lambda: started.append(True))
    options = OptionsDialog(window, "Search")
    assert options.semantic_download.isVisibleTo(options)
    assert not options.semantic_on.isVisibleTo(options)
    assert not options.semantic_remove.isVisibleTo(options)

    monkeypatch.setattr(QMessageBox, "question", lambda *_a, **_k: QMessageBox.StandardButton.No)
    options.semantic_download.click()
    assert started == []
    monkeypatch.setattr(QMessageBox, "question", lambda *_a, **_k: QMessageBox.StandardButton.Yes)
    options.semantic_download.click()
    assert started == [True]
    options.close()


def test_options_with_the_model_installed_can_remove_it(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from zettelapp import settings
    from zettelapp.ui import settings_dialog
    from zettelapp.ui.options import search

    monkeypatch.setattr(search, "model_installed", lambda _root: True)
    removed = []
    monkeypatch.setattr(window.semantic, "remove_data", lambda: removed.append(True))
    monkeypatch.setattr(QMessageBox, "question", lambda *_a, **_k: QMessageBox.StandardButton.Yes)
    settings.put(settings.SEARCH_SEMANTIC_ENABLED, True)
    options = settings_dialog.OptionsDialog(window, "Search")
    assert options.semantic_on.isVisibleTo(options) and options.semantic_on.isChecked()
    assert not options.semantic_download.isVisibleTo(options)
    monkeypatch.setattr(search, "model_installed", lambda _root: False)
    options.semantic_remove.click()
    assert removed == [True]
    assert not settings.get(settings.SEARCH_SEMANTIC_ENABLED)
    assert not options.semantic_on.isChecked() and not options.semantic_on.isVisibleTo(options)
    options.close()


def test_options_save_the_search_settings(window):
    from zettelapp import settings
    from zettelapp.ui.settings_dialog import OptionsDialog

    options = OptionsDialog(window, "Search")
    options.w_fuzzy.setValue(0.5)
    options.semantic_threads.setValue(3)
    options.adaptive_on.setChecked(True)
    assert options.apply()
    assert settings.search_weights()["fuzzy"] == 0.5
    assert settings.get(settings.SEARCH_SEMANTIC_THREADS) == 3
    assert settings.get(settings.SEARCH_ADAPTIVE_ENABLED)
    assert window.semantic.threads == 3
    options.close()


def test_the_search_page_rebuilds_the_full_text_index(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from zettelapp.ui.settings_dialog import OptionsDialog

    monkeypatch.setattr(QMessageBox, "information", lambda *_a, **_k: None)
    note = window.vault.create_note("Findable", "needle")
    with window.vault.transaction():
        window.vault.conn.execute("DELETE FROM notes_fts")
    options = OptionsDialog(window, "Search")
    options.rebuild_fts.click()
    assert window.vault.search("needle") == [note.id]
    options.close()


def test_finished_dialogs_are_freed(window):
    from PySide6.QtCore import QCoreApplication, QEvent, QTimer
    from PySide6.QtWidgets import QDialog

    from zettelapp.ui.dialogs import ShortcutsDialog
    from zettelapp.ui.widgets import run_dialog

    before = len(window.findChildren(QDialog))
    dialog = ShortcutsDialog(window)
    QTimer.singleShot(0, dialog.accept)
    assert run_dialog(dialog) == QDialog.DialogCode.Accepted
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    pump(20)
    assert len(window.findChildren(QDialog)) == before


def test_graph_starts_over_when_the_data_changes_during_a_layout(window, monkeypatch):
    from zettelapp.ui import graph_page

    window.vault.create_note("One", "text")
    pending = []
    monkeypatch.setattr(
        graph_page, "run_task", lambda *_args, **kwargs: pending.append(kwargs["on_done"])
    )
    window.show_page(1)
    assert len(pending) == 1 and window.graph.info.text() == "Computing layout…"
    window.graph.invalidate()
    assert len(pending) == 2  # asked again, so the page doesn't stay on "Computing layout…"


def test_the_graph_is_laid_out_again_only_when_what_shapes_it_changes(window, monkeypatch):
    from zettelapp.ui import graph_page

    one = window.vault.create_note("One", "text", tags=["a"])
    two = window.vault.create_note("Two", "text", tags=["a"])
    laid_out = []
    original = graph_page.force_layout
    monkeypatch.setattr(
        graph_page,
        "force_layout",
        lambda *args, **kwargs: laid_out.append(args) or original(*args, **kwargs),
    )
    window.show_page(1)
    pump()
    assert len(laid_out) == 1
    one.body = "other words"
    window.vault.save_note(one)
    window.graph.refresh()
    pump()
    assert len(laid_out) == 1  # the text doesn't move anything
    window.vault.add_link(one.id, two.id, "related")
    window.graph.refresh()
    pump()
    assert len(laid_out) == 2  # a link does


def test_suggestions_are_asked_for_again_when_another_program_changed_the_vault(window):
    window.vault.create_note("One", "text")
    window.suggest_timer.stop()
    window._data_version = -1
    window._check_external_changes()
    assert window.suggest_timer.isActive()


def test_options_page_edits_link_types_and_their_styles(window, monkeypatch):
    from zettelapp.ui.settings_dialog import OptionsDialog

    vault = window.vault
    dialog = OptionsDialog(window, "Link types")
    ids = [lt.id for lt in dialog._types]
    dialog.types_list.setCurrentRow(ids.index("supports"))
    assert not dialog.remove_type_button.isEnabled()  # built-in: restyle, don't remove
    dialog.type_name.setText("Backs")
    dialog.type_name.textEdited.emit("Backs")
    dialog.type_line.setCurrentIndex(dialog.type_line.findData("long_dash"))
    dialog.type_arrow.setCurrentIndex(dialog.type_arrow.findData("diamond"))
    dialog.grab()  # paints the preview and the combo pictures

    dialog._add_type()
    assert dialog.remove_type_button.isEnabled()
    dialog.type_name.setText("Inspired by")
    dialog.type_name.textEdited.emit("Inspired by")
    dialog.type_directed.setChecked(False)
    assert dialog.type_arrow.isHidden() and dialog.type_reverse.isHidden()
    dialog.type_line.setCurrentIndex(dialog.type_line.findData("dotted"))
    assert dialog.apply()

    types = vault.link_type_map()
    backs, inspired = types["supports"], types["inspired_by"]
    assert (backs.label, backs.line_style, backs.arrow, backs.builtin) == (
        "Backs",
        "long_dash",
        "diamond",
        True,
    )
    assert (inspired.line_style, inspired.directed, inspired.tip) == ("dotted", False, None)
    # a directed type may have no tip at all: a bare end on a one-way link
    dialog.types_list.setCurrentRow(ids.index("supports"))
    dialog.type_arrow.setCurrentIndex(dialog.type_arrow.findData("none"))
    assert dialog.apply()
    backs = vault.link_type_map()["supports"]
    assert (backs.arrow, backs.tip) == ("none", None)
    dialog.types_list.setCurrentRow(dialog.types_list.count() - 1)  # back to the new type
    assert dialog._types[-1].id == "inspired_by"  # applying twice doesn't add it again
    assert dialog.apply() and len(vault.link_types()) == len(ids) + 1

    dialog._remove_type()  # the new type is still selected
    warnings = []
    monkeypatch.setattr(
        "zettelapp.ui.settings_dialog.QMessageBox.warning", lambda *a: warnings.append(a[2])
    )
    dialog._add_type()
    dialog.type_name.setText("")
    dialog.type_name.textEdited.emit("")
    assert not dialog.apply() and warnings  # a new type needs a name
    dialog._remove_type()
    assert dialog.apply()
    assert "inspired_by" not in vault.link_type_map()
    dialog.close()


def test_mindmap_editor_blocks_children_beyond_the_storage_limit(window):
    from zettelapp.core.models import MAX_MINDMAP_DEPTH, mindmap_nodes, new_mindmap_node
    from zettelapp.ui.mindmap import MindMapView

    root = new_mindmap_node("Root")
    current = root
    for depth in range(MAX_MINDMAP_DEPTH):
        child = new_mindmap_node(str(depth))
        current["children"].append(child)
        current = child
    view = MindMapView(window)
    view.set_mindmap(root)
    view.select(current["id"])
    before = list(mindmap_nodes(view.root))

    view.add_child()

    assert list(mindmap_nodes(view.root)) == before


def test_mindmap_from_links_stays_within_the_node_limit(window, monkeypatch):
    from zettelapp.core.models import mindmap_nodes

    monkeypatch.setattr("zettelapp.core.models.MAX_MINDMAP_NODES", 7)
    vault = window.vault
    hub = vault.create_note("Hub")
    neighbours = []
    for i in range(3):
        note = vault.create_note(f"Linked {i}")
        vault.add_link(hub.id, note.id, "related")
        neighbours.append(note.id)
        for j in range(4):
            vault.add_link(note.id, vault.create_note(f"Further {i}.{j}").id, "related")
    window.list.refresh()
    window.open_note(hub.id)

    window.editor.mindmap_from_links()
    window.editor.flush()  # saving refuses a map with more nodes than the limit

    nodes = list(mindmap_nodes(vault.get_note(hub.id).mindmap))
    assert len(nodes) == 7  # the root, one link type, 3 linked notes and 2 of their links
    assert sorted(node["note"] for node, depth in nodes if depth == 2) == sorted(neighbours)
    assert window.statusBar().currentMessage().startswith("Left out 10 links")


@pytest.mark.parametrize("servers", [None, [], "invalid"])
def test_mcp_config_rejects_invalid_server_collections(servers):
    from zettelapp.ui.settings_dialog import _merge_mcp_entry

    config = {"mcpServers": servers}
    with pytest.raises(ValueError, match="mcpServers"):
        _merge_mcp_entry(config, {"command": "zettelapp-mcp"})

    assert config == {"mcpServers": servers}


def test_zotero_pdf_lookup_is_dispatched_off_the_gui_thread(window, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QListWidgetItem

    from zettelapp.core.zotero import ZoteroItem
    from zettelapp.ui import zotero_dialog

    tasks = []
    monkeypatch.setattr(
        zotero_dialog,
        "run_task",
        lambda fn, *args, **kwargs: tasks.append((fn, args, kwargs)),
    )
    dialog = zotero_dialog.ZoteroDialog(window)
    item = QListWidgetItem("Paper")
    item.setData(Qt.ItemDataRole.UserRole, ZoteroItem("ABCD1234", "Paper"))
    dialog.results.addItem(item)
    dialog.results.setCurrentItem(item)
    accepted = []
    monkeypatch.setattr(dialog, "accept", lambda: accepted.append(True))

    dialog._finish("note")

    assert len(tasks) == 2
    assert tasks[-1][0] == dialog.client.pdf_attachment
    assert accepted == []
    tasks[-1][2]["on_done"]("PDF12345")
    assert dialog.pdf_key == "PDF12345"
    assert accepted == [True]


def test_review_start_button_click_starts_review(window):
    from zettelapp.ui.widgets import accent_button

    window.vault.create_note("N", "Q: q\nA: a")
    # find the Start review button wired to start_due on the Review page
    button = next(
        w for w in window.review.findChildren(type(accent_button(""))) if w.text() == "Start review"
    )
    button.click()  # Qt passes checked: bool; start_due must not receive it
    assert window.review.stack.currentIndex() == 1  # quiz started, no TypeError raised


def _point_in(body, text):
    """Viewport position of a character inside *text* in the editor."""
    from PySide6.QtGui import QTextCursor

    cursor = QTextCursor(body.document())
    cursor.setPosition(body.toPlainText().index(text) + 2)
    return body.cursorRect(cursor).center()


def test_ctrl_click_follows_links_and_tags(window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    target = window.vault.create_note("Target note", "Hello")
    source = window.vault.create_note("Source", "See [[Target note]] and #idea here.")
    window.list.refresh()
    window.open_note(source.id)
    body = window.editor.body
    pump()
    assert body.link_at(_point_in(body, "Target note")) == ("note", "Target note")
    assert body.link_at(_point_in(body, "#idea")) == ("tag", "idea")
    assert body.link_at(_point_in(body, "See")) is None
    assert "Ctrl+click to open" in body._link_tip("note", "Target note")
    assert "create it" in body._link_tip("note", "Missing note")

    QTest.mouseClick(body.viewport(), Qt.MouseButton.LeftButton, pos=_point_in(body, "Target"))
    assert window.current_note_id() == source.id  # a plain click only places the caret
    QTest.mouseClick(
        body.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.ControlModifier,
        _point_in(body, "Target"),
    )
    assert window.current_note_id() == target.id

    window.open_note(source.id)
    QTest.mouseClick(
        body.viewport(),
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.ControlModifier,
        _point_in(body, "#idea"),
    )
    assert window.list.tag_filter.currentData() == "idea"


def test_hashtags_typed_in_the_text_show_as_tag_chips(window):
    from PySide6.QtWidgets import QToolButton

    note = window.vault.create_note("Tagged", "Plain text", tags=["manual"])
    window.list.refresh()
    window.open_note(note.id)
    window.editor.body.setPlainText("Now with #idea")
    window.editor._refresh_inline_tags()
    pump(50)
    chips = {
        c.text(): bool(c.property("inline"))
        for c in window.editor.tags.findChildren(QToolButton, "Chip")
    }
    assert chips == {"#manual  ✕": False, "#idea": True}
    window.editor.flush()
    assert window.vault.get_note(note.id).tags == ["idea", "manual"]
    assert window.vault.manual_tags(note.id) == ["manual"]


def test_a_new_vault_opens_on_the_start_here_hub(window):
    window._create_welcome_notes()
    note = window.editor.note
    assert note.title == "Welcome to ZettelApp"
    assert window.list.current_id() == note.id
    assert len(window.vault.links_from(note.id)) == 10  # the hub lists every starter note
    title = "One idea per note"
    assert (title, title) in window.editor.body._matches("one idea")  # [[ completes titles
    assert not window.editor.body._matches("welcome")  # but not the open note's own


@pytest.mark.parametrize("dialog", ["new_vault_dialog", "open_vault_dialog"])
def test_dialog_created_vaults_start_with_the_tour(window, tmp_path, monkeypatch, dialog):
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    folder = tmp_path / dialog
    folder.mkdir()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *_args: str(folder))
    monkeypatch.setattr(QMessageBox, "question", lambda *_args: QMessageBox.StandardButton.Yes)
    starts = []
    monkeypatch.setattr(window.quest, "start_up", lambda *a: starts.append(a))

    getattr(window, dialog)()

    assert window.vault.count_notes() == 11
    assert window.editor.note.title == "Welcome to ZettelApp"
    assert len(starts) == 1


def test_failed_default_vault_open_does_not_start_the_quest(window, tmp_path, monkeypatch):
    from zettelapp.ui import main_window

    monkeypatch.setattr(main_window, "default_vault_dir", lambda: tmp_path / "unopenable")
    monkeypatch.setattr(main_window.settings, "get", lambda *_args: "")
    monkeypatch.setattr(window, "open_vault", lambda _folder: False)
    starts = []
    monkeypatch.setattr(window.quest, "start_up", lambda *a: starts.append(a))

    window.open_default_vault()

    assert starts == []


def test_mcp_switch_starts_off_and_closing_the_app_turns_it_off(window, monkeypatch, tmp_path):
    from zettelapp import mcp_switch

    monkeypatch.setattr(mcp_switch, "EVENT_NAME", rf"Local\ZettelApp.UiTest.{os.getpid()}")
    monkeypatch.setattr(mcp_switch, "_lock_file", lambda: tmp_path / "mcp-switch.lock")
    assert not window.mcp_toggle.isChecked() and not mcp_switch.mcp_switched_on()
    assert window.mcp_label.text() == "MCP off"
    window.mcp_toggle.click()
    assert mcp_switch.mcp_switched_on() and window.mcp_label.text() == "MCP on"
    window.mcp_toggle.click()
    assert not mcp_switch.mcp_switched_on()
    window.mcp_toggle.click()
    window.close()  # closing ZettelApp cuts agents off
    assert not mcp_switch.mcp_switched_on() and not window.mcp_toggle.isChecked()


def test_update_notice_is_quiet_and_shown_once_per_version(window, monkeypatch):
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton

    from zettelapp import settings
    from zettelapp.core.updates import Release

    focus = QApplication.focusWidget()
    window._show_update_notice(Release("999.0.0", "Notes <b>open</b> twice as fast."))
    notice = window.update_notice
    said = [w.text() for w in notice.findChildren(QLabel)]
    assert "Notes <b>open</b> twice as fast." in said  # as written, not as markup
    assert notice.height() >= notice.layout().totalHeightForWidth(notice.width())
    for button in notice.findChildren(QPushButton):
        assert button.width() >= button.sizeHint().width()  # no label cut off
    assert notice.isVisible() and QApplication.focusWidget() is focus  # never steals focus
    corner = notice.geometry()
    assert corner.right() < window.width() and corner.bottom() < window.statusBar().y()
    assert corner.right() >= window.width() - 40  # lower right, however wide its buttons are
    assert settings.get(settings.UPDATE_NOTIFIED) == "999.0.0"
    notice.close()
    window._show_update_notice(Release("999.0.0"))  # already announced: nothing new
    assert window.update_notice is notice

    window._show_update_notice(Release("999.1.0"))
    window.update_notice._silence()  # "Don't check for updates"
    assert settings.get(settings.UPDATE_CHECK) is False
    calls = []
    monkeypatch.setattr("zettelapp.ui.window.updates.run_task", lambda *a, **k: calls.append(a))
    window.check_for_updates()
    assert calls == []  # silenced for good


def test_every_screen_paints_with_data(window):
    """Painting runs Python code (charts, graph labels, chips, switches). Grabbing each
    screen with real data makes any error in it fail here instead of in front of users."""
    from tools.demo_vault import build_demo
    from zettelapp.core.updates import Release
    from zettelapp.ui.settings_dialog import PAGES, OptionsDialog

    ids = build_demo(window.vault)
    window.list.refresh()
    window.open_note(ids["Spaced repetition"])
    window.editor.set_view_mode(1)
    for tab in range(3):  # note, mind map, flashcards
        window.editor.tabs.setCurrentIndex(tab)
        pump(50)
        window.grab()
    window.editor.tabs.setCurrentIndex(0)
    for page in range(5):  # notes, graph, insights, review, ask
        window.show_page(page)
        pump(300)
        window.grab()
    window.show_page(1)
    window.graph.view2d.select(ids["Spaced repetition"])  # labelled, fanned-out links
    window.grab()
    window.graph.dim_group.button(1).click()
    window.graph.view3d.focus_node(ids["Spaced repetition"])
    pump(200)
    window.grab()
    window.mcp_toggle.click()
    window._show_update_notice(Release("999.0.0", "A sentence on what changed."))
    window.grab()
    window.mcp_toggle.click()
    dialog = OptionsDialog(window)
    dialog.show()
    for row in range(len(PAGES)):
        dialog.nav.setCurrentRow(row)
        dialog.grab()
    dialog.close()


def test_the_installer_option_downloads_the_model_then_turns_semantic_search_on(
    window, monkeypatch
):
    from zettelapp import settings
    from zettelapp.ui.window import semantic as semantic_part

    started = []
    monkeypatch.setattr(window.semantic, "download", lambda: started.append(True))
    window.set_up_semantic_search()
    assert started == []  # not asked for: nothing is downloaded

    settings.put(settings.SEARCH_SEMANTIC_SET_UP, True)
    window.set_up_semantic_search()
    assert started == [True] and not settings.get(settings.SEARCH_SEMANTIC_ENABLED)

    window._semantic_downloaded("network down")
    assert settings.get(settings.SEARCH_SEMANTIC_SET_UP)  # tried again next time

    monkeypatch.setattr(semantic_part, "model_installed", lambda _root: True)
    window._semantic_downloaded("")
    assert settings.get(settings.SEARCH_SEMANTIC_ENABLED)
    assert not settings.get(settings.SEARCH_SEMANTIC_SET_UP)


def test_graph_filters_hide_link_types_and_tags_and_ungroup_tags(window):
    from PySide6.QtCore import Qt

    from zettelapp import settings

    vault = window.vault
    a = vault.create_note("Alpha", "About alpha. supports::[[Beta]]", ["topic", "todo"])
    b = vault.create_note("Beta", "About beta.", ["topic"])
    c = vault.create_note("Gamma", "About gamma. [[Alpha]]", ["other"])
    vault.save_note(a, touch=False)
    window.show_page(1)
    pump(400)
    graph = window.graph
    assert set(graph.view2d.data.ids) == {a.id, b.id, c.id}

    graph._fill_types()
    item = next(
        graph.types_list.topLevelItem(i)
        for i in range(graph.types_list.topLevelItemCount())
        if graph.types_list.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole) == "supports"
    )
    item.setCheckState(1, Qt.CheckState.Unchecked)
    graph.refresh()
    pump(400)
    assert {l.type for l in graph.view2d.data.links} == {"related"}
    assert settings.get_list(settings.GRAPH_HIDDEN_TYPES) == ["supports"]

    graph._fill_tags()
    rows = {
        graph.tags_tree.topLevelItem(i).data(
            0, Qt.ItemDataRole.UserRole
        ): graph.tags_tree.topLevelItem(i)
        for i in range(graph.tags_tree.topLevelItemCount())
    }
    rows["todo"].setCheckState(2, Qt.CheckState.Unchecked)  # #todo forms no group
    graph.refresh()
    pump(400)
    names = graph.view2d.data.group_names
    assert "#todo" not in names and "#topic" in names

    rows["other"].setCheckState(1, Qt.CheckState.Unchecked)  # hide notes tagged #other
    graph.refresh()
    pump(400)
    assert set(graph.view2d.data.ids) == {a.id, b.id}


def test_undoing_mindmap_to_notes_takes_back_that_run_only(window):
    """The run is a batch of its own: Activity ▸ Undo This Batch used to take back everything
    done since the app opened."""
    from zettelapp.core.models import new_mindmap_node

    earlier = window.vault.create_note("Earlier", "written before", note_id="20260101000001")
    host = window.vault.create_note("Verbs", "", note_id="20260101000002")
    root = new_mindmap_node("Verbs", host.id)
    root["children"] = [new_mindmap_node("Active"), new_mindmap_node("Passive")]
    host.mindmap = root
    window.vault.save_note(host)
    window.open_note(host.id)
    window.editor.mindmap_to_notes()

    run = window.vault.changes(limit=1)[0].batch
    made = [c.target for c in window.vault.changes(batch=run) if c.action == "note.create"]
    assert len(made) == 2 and earlier.id not in made

    window.vault.revert_batch(run)
    assert all(window.vault.get_note(note_id).deleted for note_id in made)
    assert not window.vault.get_note(earlier.id).deleted
    after = window.vault.get_note(host.id)
    assert not after.deleted and not any(idea.get("note") for idea in after.mindmap["children"])


def test_a_mind_map_idea_loses_its_link_icon_when_its_note_goes(window):
    from zettelapp.core.models import new_mindmap_node

    host = window.vault.create_note("Verbs", "", note_id="20260101000001")
    idea = window.vault.create_note("Active", "", note_id="20260101000002")
    root = new_mindmap_node("Verbs", host.id)
    root["children"] = [new_mindmap_node("Active", idea.id)]
    host.mindmap = root
    window.vault.save_note(host)
    window.open_note(host.id)
    node = root["children"][0]["id"]
    assert window.editor.mindmap.node_items[node].node.get("note") == idea.id

    window.trash_notes([idea.id])
    assert not window.editor.mindmap.node_items[node].node.get("note")
    assert not window.editor.mindmap.node_items[node].toolTip()
    window.restore_notes([idea.id])
    assert window.editor.mindmap.node_items[node].node.get("note") == idea.id


def test_a_click_on_a_graph_filter_box_ticks_it(window):
    """The boxes are drawn in the middle of their cells, and only a click at the left edge,
    where nothing shows, used to reach them."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    window.vault.create_note("One", "", ["alpha"], note_id="20260101000001")
    window.resize(1400, 900)
    window.show()
    window.show_page(1)
    pump(400)
    graph = window.graph
    graph.tags_button.menu().popup(window.mapToGlobal(QPoint(300, 100)))
    pump(200)
    tree = graph.tags_tree
    rows = {tree.topLevelItem(i).data(0, Qt.ItemDataRole.UserRole): i for i in range(3)}

    def click(key, column):
        cell = tree.visualRect(tree.indexFromItem(tree.topLevelItem(rows[key]), column))
        QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=cell.center())

    def ticked(key, column):
        return tree.topLevelItem(rows[key]).checkState(column) == Qt.CheckState.Checked

    click("__none__", 1)
    assert ticked("__none__", 1) and not ticked("alpha", 1) and ticked("alpha", 2)
    click("__all__", 1)
    assert ticked("alpha", 1) and not ticked("__none__", 1)
    click("alpha", 2)
    assert not ticked("alpha", 2) and ticked("alpha", 1)
    tree.setCurrentItem(tree.topLevelItem(rows["alpha"]), 2)
    QTest.keyClick(tree, Qt.Key.Key_Space)
    assert ticked("alpha", 2)
    graph.tags_button.menu().close()


def test_the_graph_filter_popups_have_all_none_and_centered_boxes(window):
    from PySide6.QtCore import Qt

    from zettelapp import settings

    vault = window.vault
    vault.create_note("One", "supports::[[Two]]", ["alpha", "beta"])
    vault.create_note("Two", "", ["beta"])
    window.show_page(1)
    pump(400)
    graph = window.graph

    # Link types: All and None are the first two rows, styled like any other row.
    graph._fill_types()
    rows = {
        graph.types_list.topLevelItem(i).data(
            0, Qt.ItemDataRole.UserRole
        ): graph.types_list.topLevelItem(i)
        for i in range(graph.types_list.topLevelItemCount())
    }
    assert list(rows)[:2] == ["__all__", "__none__"]
    assert rows["__all__"].text(0) == "All" and rows["__none__"].text(0) == "None"
    all_row, none_row = rows["__all__"], rows["__none__"]
    assert all_row.checkState(1) == Qt.CheckState.Checked  # everything starts shown
    assert none_row.checkState(1) == Qt.CheckState.Unchecked
    assert rows["supports"].textAlignment(1) == int(Qt.AlignmentFlag.AlignCenter)
    rows["supports"].setCheckState(1, Qt.CheckState.Unchecked)
    assert all_row.checkState(1) == Qt.CheckState.Unchecked  # one box off unticks All
    none_row.setCheckState(1, Qt.CheckState.Checked)
    assert all(
        rows[key].checkState(1) == Qt.CheckState.Unchecked
        for key in rows
        if not key.startswith("__")
    )
    assert none_row.checkState(1) == Qt.CheckState.Checked
    assert settings.get_list(settings.GRAPH_HIDDEN_TYPES) == sorted(
        key for key in rows if not key.startswith("__")
    )
    all_row.setCheckState(1, Qt.CheckState.Checked)
    assert all(
        rows[key].checkState(1) == Qt.CheckState.Checked for key in rows if not key.startswith("__")
    )
    assert settings.get_list(settings.GRAPH_HIDDEN_TYPES) == []

    # Tags: All and None carry a box for each column, Show and Group.
    graph._fill_tags()
    trows = {
        graph.tags_tree.topLevelItem(i).data(
            0, Qt.ItemDataRole.UserRole
        ): graph.tags_tree.topLevelItem(i)
        for i in range(graph.tags_tree.topLevelItemCount())
    }
    t_all, t_none = trows["__all__"], trows["__none__"]
    assert list(trows)[:2] == ["__all__", "__none__"]
    assert t_all.checkState(1) == Qt.CheckState.Checked
    assert t_all.checkState(2) == Qt.CheckState.Checked
    assert t_none.checkState(1) == Qt.CheckState.Unchecked
    assert t_none.checkState(2) == Qt.CheckState.Unchecked
    for column in (1, 2):
        assert trows["alpha"].textAlignment(column) == int(Qt.AlignmentFlag.AlignCenter)
    trows["beta"].setCheckState(2, Qt.CheckState.Unchecked)
    assert t_all.checkState(2) == Qt.CheckState.Unchecked  # the Group column unticks its All
    t_none.setCheckState(1, Qt.CheckState.Checked)  # None's Show box clears every Show
    assert all(
        trows[key].checkState(1) == Qt.CheckState.Unchecked
        for key in trows
        if not key.startswith("__")
    )
    assert settings.get_list(settings.GRAPH_HIDDEN_TAGS) == ["alpha", "beta"]
    assert settings.get_list(settings.GRAPH_UNGROUPED_TAGS) == ["beta"]  # only Show ran
    t_all.setCheckState(2, Qt.CheckState.Checked)  # All's Group box checks every Group back
    assert all(
        trows[key].checkState(2) == Qt.CheckState.Checked
        for key in trows
        if not key.startswith("__")
    )
    assert settings.get_list(settings.GRAPH_UNGROUPED_TAGS) == []
    assert t_none.checkState(1) == Qt.CheckState.Checked  # Show is still all-unticked
    assert t_none.checkState(2) == Qt.CheckState.Unchecked


def test_note_list_orders_by_closeness_to_the_open_note(window):
    from zettelapp import settings

    vault = window.vault
    cats = vault.create_note(
        "Cats", "Cats purr, chase mice and sleep in the sun. Cats and kittens."
    )
    vault.create_note("Stocks", "Bonds, stocks and dividends in a market portfolio.")
    kittens = vault.create_note("Kittens", "Kittens are young cats that purr and chase mice.")
    bourse = vault.create_note("Market", "A market portfolio of stocks, bonds and dividends.")
    vault.create_note("Linked", f"See [[{bourse.id}]].")
    assert settings.get(settings.NOTES_SORT) == "meaning"  # the default order
    window.list.refresh()
    window.open_note(cats.id)

    def first_two() -> list[str]:
        return [row["id"] for row in window.list.model.rows][:2]

    for _attempt in range(100):  # the meaning index is built in the background (slow CI too)
        pump(100)
        if first_two() == [cats.id, kittens.id]:
            break
    assert first_two() == [cats.id, kittens.id]

    distance = next(a for a in window.list.sort_button.menu().actions() if a.data() == "distance")
    distance.trigger()
    window.open_note(bourse.id)

    def titles():
        return [vault.get_note(row["id"]).title for row in window.list.model.rows]

    for _attempt in range(100):  # the reorder follows the open note a moment later (slow CI too)
        pump(100)
        if titles()[:2] == ["Market", "Linked"]:
            break
    assert titles()[:2] == ["Market", "Linked"]
    assert settings.get(settings.NOTES_SORT) == "distance"


def test_a_new_link_types_reverse_follows_its_name_until_named(window):
    from PySide6.QtTest import QTest

    from zettelapp.ui.settings_dialog import OptionsDialog

    options = OptionsDialog(window, "Link types")
    options._add_type()
    options.type_directed.setChecked(True)
    options.type_name.selectAll()
    QTest.keyClicks(options.type_name, "Nameon")
    assert options.type_reverse.text() == "Reverse Nameon"
    assert "reverse_nameon::[[…]]" in options.type_hint.text()
    options.type_reverse.selectAll()
    QTest.keyClicks(options.type_reverse, "Named by")
    QTest.keyClicks(options.type_name, "s")
    assert options.type_reverse.text() == "Named by"  # named: no longer follows
    options.reject()


def test_ctrl_f_finds_in_the_note_from_its_text_and_in_all_notes_otherwise(window):
    from PySide6.QtWidgets import QApplication

    note = window.vault.create_note("Rosa", "rosa rosae rosam")
    window.list.refresh()
    window.open_note(note.id)
    window.editor.body.setFocus()
    QApplication.processEvents()
    window._focus_search()
    bar = window.editor.find_bar
    assert bar.isVisible() and bar.find.hasFocus()
    bar.find.setText("rosa")
    assert len(bar.matches()) == 3
    window._focus_search()  # Ctrl+F again, from the find bar: search every note
    assert window.list.search.hasFocus()
    window.editor.show_find(replace=True)  # Ctrl+H
    assert bar.replace_row.isVisible()


def test_an_undirected_link_type_has_no_reverse_name(window):
    from zettelapp.core.models import LinkType
    from zettelapp.ui.settings_dialog import OptionsDialog

    options = OptionsDialog(window, "Link types")
    options.show()
    options._add_type()
    options.type_directed.setChecked(False)
    assert not options.type_reverse.isVisible()
    options.type_directed.setChecked(True)
    assert options.type_reverse.isVisible()
    options.reject()
    saved = window.vault.save_link_type(
        LinkType("", "Linkoso", "Linkoso (reverse)", "#123456", False)
    )
    assert saved.inverse_label == "Linkoso"


def test_graph_diffusion_loops_five_frames_from_the_selected_note_and_stops(window):
    vault = window.vault
    a = vault.create_note("Alpha", "Memory and recall. [[Beta]]", [])
    b = vault.create_note("Beta", "Recall and memory. [[Gamma]]", [])
    c = vault.create_note("Gamma", "Cooking pasta.", [])
    vault.create_note("Delta", "Alone.", [])
    vault.save_note(a, touch=False)
    vault.save_note(b, touch=False)
    window.show_page(1)
    pump(400)
    graph = window.graph
    view = graph.view2d
    messages = []
    graph.status.connect(messages.append)

    view.select(None)
    graph.focus_id = None
    graph.diffuse_button.click()  # no note to start from
    pump(100)
    assert not graph.diffuse_button.isChecked() and view.data.heat is None
    assert "Select a note" in messages[-1]

    view.select(a.id)
    graph.diffuse_button.click()
    pump(200)
    assert graph.diffuse_button.isChecked()
    assert len(graph._diffusion) == 5
    assert graph._diffusion[0] == {a.id: 1.0}
    assert set(graph._diffusion[-1]) == {a.id, b.id, c.id}  # Delta is never reached
    assert view.data.heat is not None and "Alpha" in graph.legend_title.text()
    graph._show_diffusion_legend("Welcome to ZettelApp, a long title")  # wraps, isn't cut off
    assert graph.legend_title.minimumSizeHint().width() <= graph.legend_title.parentWidget().width()
    seen = {frozenset(view.data.heat)}
    for _step in range(5):
        graph._next_diffusion_frame()
        seen.add(frozenset(view.data.heat))
    assert len(seen) > 1  # it moves, and loops back to the start

    graph.diffuse_measure.setCurrentIndex(1)  # restarts, weighted by similarity
    pump(400)
    last = graph._diffusion[-1]
    assert last[a.id] == 1.0 and last[b.id] > last.get(c.id, 0)

    graph.diffuse_button.click()  # stop
    assert view.data.heat is None and not graph._diffusion_timer.isActive()
    assert "Alpha" not in graph.legend_title.text()

    graph.diffuse_button.click()
    pump(200)
    graph.refresh()  # redrawing the graph ends it
    assert not graph.diffuse_button.isChecked() and not graph._diffusion_timer.isActive()


def test_mindmap_starts_with_nothing_selected_and_a_click_on_the_canvas_clears_it(window):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from zettelapp.core.models import new_mindmap_node
    from zettelapp.ui.mindmap import MindMapView

    root = new_mindmap_node("Root")
    child = new_mindmap_node("Child")
    root["children"].append(child)
    view = MindMapView(window)
    view.resize(600, 400)
    view.show()
    view.set_mindmap(root)
    pump(50)
    assert view.selected_id is None  # no idea highlighted when the map opens

    node = view.mapFromScene(view.node_items[child["id"]].sceneBoundingRect().center())
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=node)
    assert view.selected_id == child["id"]
    QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(3, 3))
    assert view.selected_id is None  # the empty canvas lets go, as in the graph

    QTest.keyClick(view, Qt.Key.Key_Right)  # the first arrow picks the central idea
    assert view.selected_id == root["id"]
    QTest.keyClick(view, Qt.Key.Key_Right)
    assert view.selected_id == child["id"]
    view.close()


def test_the_mind_map_has_a_way_out_and_its_menu_by_keyboard(window):
    """Tab adds an idea in the map, so Ctrl+Tab leaves it for the note's next tab (it added an
    idea too); the menu key opens the selected idea's menu, Link to note… and all, which only a
    right-click reached."""
    from PySide6.QtCore import QPoint, Qt, QTimer
    from PySide6.QtGui import QContextMenuEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    note = window.vault.create_note("Mapped", "text")
    window.list.refresh()
    window.open_note(note.id)
    tabs, view = window.editor.tabs, window.editor.mindmap
    tabs.setCurrentIndex(1)
    view.ensure_root("Mapped")
    view.setFocus()
    pump(50)
    QTest.keyClick(view, Qt.Key.Key_Tab, Qt.KeyboardModifier.ControlModifier)
    assert tabs.currentIndex() == 2 and not view.hasFocus()
    assert view._count() == 1  # no idea added on the way out
    tabs.setCurrentIndex(1)
    view.setFocus()
    back = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier
    QTest.keyClick(view, Qt.Key.Key_Backtab, back)
    assert tabs.currentIndex() == 0

    tabs.setCurrentIndex(1)
    view.setFocus()
    view.select(view.root["id"])
    shown = []

    def read_and_close() -> None:
        menu = QApplication.activePopupWidget()
        shown.extend(action.text() for action in menu.actions())
        menu.close()

    QTimer.singleShot(0, read_and_close)
    corner = QPoint(0, 0)  # where the menu key puts the event: no idea there
    key = QContextMenuEvent(QContextMenuEvent.Reason.Keyboard, corner, view.mapToGlobal(corner))
    QApplication.sendEvent(view, key)
    assert "Link to note…" in shown


def test_options_open_where_they_were_left(window):
    from zettelapp import settings
    from zettelapp.ui.settings_dialog import OptionsDialog

    screen = window.screen().availableGeometry()
    first = OptionsDialog(window)
    assert screen.contains(first.geometry().topLeft())  # the first time: on the screen
    first.move(first.x() + 13, first.y() + 17)
    first.reject()
    assert settings.store().value(settings.OPTIONS_GEOMETRY)  # kept for next time
    again = OptionsDialog(window)
    assert screen.contains(again.geometry().topLeft())  # restored, and kept on a screen
    again.reject()


def test_the_status_bar_counts_follow_every_change(window):
    """Notes and links made without the window's doing (an MCP client, a [[link]] typed in a
    note's text) show in the status bar's counts once the burst of changes is over."""
    pump()
    assert window.status_counts.text() == "0 notes  ·  0 links"
    window.vault.create_note("A", "")
    window.vault.create_note("B", "See [[A]].")
    pump(600)
    assert window.status_counts.text() == "2 notes  ·  1 link"


def test_f6_moves_between_the_panes_and_back_to_where_the_focus_was(window):
    """F6 and Shift+F6 go round the page buttons, the note list, the note and the links panel, as
    in other Windows apps, coming back to where the focus was and passing a folded pane over."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    window.resize(1500, 800)  # room for the links panel, which a narrow window folds away
    note = window.vault.create_note("A note", "text")
    window.list.refresh()
    window.open_note(note.id)
    pump(50)
    assert not window.side.isHidden()
    panes = {"rail": window.nav, "list": window.list, "note": window.editor, "links": window.side}

    def press(shift: bool = False) -> str:
        held = Qt.KeyboardModifier.ShiftModifier if shift else Qt.KeyboardModifier.NoModifier
        QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_F6, held)
        focus = QApplication.focusWidget()
        return next(name for name, pane in panes.items() if pane.isAncestorOf(focus))

    window.list.view.setFocus()
    assert [press() for _ in range(4)] == ["note", "links", "rail", "list"]
    assert QApplication.focusWidget() is window.list.view
    assert [press(shift=True) for _ in range(2)] == ["rail", "links"]
    window.editor.title.setFocus()
    press()
    press(shift=True)
    assert QApplication.focusWidget() is window.editor.title  # back where it was in the note
    window.toggle_panel("links", False)
    assert press() == "rail"  # the folded links panel is passed over


def test_a_card_reworded_mid_session_does_not_stop_the_review(window):
    note = window.vault.create_note("N", "Q: one\nA: a\n\nQ: two\nA: b")
    window.review.start_due()
    note.body = "Q: one, reworded\nA: a\n\nQ: two, reworded\nA: b"
    window.vault.save_note(note)
    window.review._reveal()
    window.review._grade("good")
    assert window.review.position == 1


def test_a_review_ends_when_another_vault_opens(window, tmp_path):
    window.vault.create_note("N", "Q: q\nA: a")
    window.review.start_due()
    assert window.open_vault(tmp_path / "other")
    assert window.review.stack.currentIndex() == 0
    assert not window.review.questions


def test_ctrl_and_shift_click_pick_several_notes_in_the_list(window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    for title in ("One", "Two", "Three"):
        window.vault.create_note(title)
    window.vault_changed_elsewhere()
    notes = window.list
    view = notes.view
    ids = [row["id"] for row in notes.model.rows]

    def click(row, modifier=Qt.KeyboardModifier.NoModifier):
        QApplication.processEvents()
        place = view.visualRect(notes.model.index(row)).center()
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, modifier, place)

    click(0)
    click(2, Qt.KeyboardModifier.ControlModifier)
    assert notes.selected_ids() == [ids[0], ids[2]]
    assert window.current_note_id() == ids[2]
    click(1)
    assert notes.selected_ids() == [ids[1]]
    click(2, Qt.KeyboardModifier.ShiftModifier)
    assert notes.selected_ids() == ids[1:3]
    QTest.keyClick(view, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    assert notes.selected_ids() == [ids[1]]
    window.open_note(ids[0])  # from elsewhere: just that note
    assert notes.selected_ids() == [ids[0]]


@pytest.mark.parametrize("lead", ["plain", "\U0001f600\U0001f600 go", "مرحبا"])
def test_editor_commands_count_text_as_qt_does(window, lead):
    """After an emoji (two units to Qt, one character to Python) and in right-to-left text."""
    from PySide6.QtGui import QTextCursor

    body = window.editor.body
    body.set_link_choices((title, title, title) for title in ("Target note", "\U0001f600 smile"))

    def text_with_caret(text):
        body.setPlainText(text)
        body.moveCursor(QTextCursor.MoveOperation.End)

    for typed, title in (("Tar", "Target note"), ("\U0001f600 sm", "\U0001f600 smile")):
        text_with_caret(f"{lead} [[{typed}")
        assert body._link_prefix() == typed
        body._insert_completion(title)
        assert body.toPlainText() == f"{lead} [[{title}]]"

    text_with_caret(f"{lead} word end")
    body.setTextCursor(body.document().find("word"))
    body.toggle_emphasis("**")
    assert body.toPlainText() == f"{lead} **word** end"
    assert body.textCursor().selectedText() == "word"
    body.toggle_emphasis("**")
    assert body.toPlainText() == f"{lead} word end"
    assert body.textCursor().selectedText() == "word"

    text_with_caret(f"{lead} ")
    body.toggle_emphasis("**")
    body.toggle_emphasis("**")  # twice: the empty markers are taken out again
    assert body.toPlainText() == f"{lead} "
    body.toggle_emphasis("**")
    body.insertPlainText("x")
    assert body.toPlainText() == f"{lead} **x**"

    text_with_caret(f"{lead} ")
    body.wrap_selection("`")
    body.insertPlainText("x")
    assert body.toPlainText() == f"{lead} `x`"


@pytest.mark.parametrize("lead", ["plain", "\U0001f600\U0001f600 go", "مرحبا"])
def test_links_are_found_and_marked_where_they_show(window, lead):
    from PySide6.QtCore import QPoint

    body = window.editor.body
    body.setPlainText(f"{lead} [[Target]] #tag and more words")
    body.highlighter.rehighlight()

    def middle(word):
        cursor = body.document().find(word)
        left, right = body.textCursor(), body.textCursor()
        left.setPosition(cursor.selectionStart())
        right.setPosition(cursor.selectionStart() + 1)
        a, b = body.cursorRect(left).center(), body.cursorRect(right).center()
        return QPoint((a.x() + b.x()) // 2, a.y())

    assert body.link_at(middle("Target")) == ("note", "Target")
    assert body.link_at(middle("#tag")) == ("tag", "tag")
    assert body.link_at(middle("words")) is None

    link = body.document().find("[[Target]]")
    marked = [
        (r.start, r.length)
        for r in body.document().firstBlock().layout().formats()
        if r.format.fontUnderline()
    ]
    assert marked == [(link.selectionStart(), link.selectionEnd() - link.selectionStart())]


def test_completion_and_copy_link_work_for_titles_a_link_cannot_name(window):
    from PySide6.QtGui import QGuiApplication, QTextCursor

    target = window.vault.create_note("C# tips")
    reader = window.vault.create_note("Reader")
    window.vault_changed_elsewhere()
    window.open_note(reader.id)
    body = window.editor.body
    body.setPlainText("See [[C")
    body.moveCursor(QTextCursor.MoveOperation.End)
    body._insert_completion(body._matches("C#")[0][1])
    assert body.toPlainText() == f"See [[{target.id}|C# tips]]"
    window.open_note(target.id)
    window.editor._copy_link()
    assert QGuiApplication.clipboard().text() == f"[[{target.id}|C# tips]]"


def test_an_endpoint_that_is_refused_saves_none_of_the_options(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from zettelapp import settings
    from zettelapp.ui.settings_dialog import OptionsDialog

    monkeypatch.setattr(QMessageBox, "warning", lambda *args: None)
    dialog = OptionsDialog(window)
    before = settings.get(settings.AUTOSAVE_MS)
    dialog.autosave.setValue(dialog.autosave.value() + 100)
    dialog.base_url.setText("ftp://nowhere")
    assert dialog.apply() is False
    assert settings.get(settings.AUTOSAVE_MS) == before


def test_the_undo_of_one_vault_is_not_offered_in_the_next(window, tmp_path):
    note = window.vault.create_note("Gone")
    window.trash_notes([note.id])
    assert window.info.isVisible()
    assert window.open_vault(tmp_path / "other")
    assert not window.info.isVisible()


@pytest.mark.parametrize(
    "body, mode, said",
    [
        ("", "flashcards", "There are no flashcards"),
        ("Q: one?\nA: 1", "choice", "at least two flashcards with different answers"),
    ],
)
def test_a_quiz_that_cannot_start_says_why(window, monkeypatch, body, mode, said):
    from PySide6.QtWidgets import QMessageBox

    shown = []
    monkeypatch.setattr(
        QMessageBox, "information", lambda _parent, _title, text: shown.append(text)
    )
    window.vault.create_note("Only", body)
    window.review.mode_combo.setCurrentIndex(window.review.mode_combo.findData(mode))
    window.review.start_quiz()
    assert len(shown) == 1 and said in shown[0]


def test_a_picture_that_would_not_show_is_not_added(window):
    from tests.conftest import tiny_png
    from zettelapp.core.security import UnsafeInputError

    note = window.vault.create_note("Pictures")
    window.open_note(note.id)
    with pytest.raises(UnsafeInputError, match="damaged"):
        window.editor._store_image(b"\x89PNG\r\n\x1a\n" + b"garbage" * 10, "broken.png")
    assert list(window.vault.assets_dir.iterdir()) == []
    assert window.editor._store_image(tiny_png(), "fine.png").endswith(".png")
