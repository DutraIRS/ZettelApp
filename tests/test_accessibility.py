# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""What a screen reader gets: every control on every page and dialog has a name, panes are
read in the order they show, and a choice of several is read as one.

Narrator (UI Automation) and Orca (AT-SPI) both read Qt's accessibility interfaces: a control
without a name is announced as just "button" or "edit", with nothing to say what it is for."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import pump, window  # noqa: F401,E402  (fixtures)
from zettelapp.platforms import Platform  # noqa: E402

_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360f80f0000010101005a4d6e0d0000000049454e44ae426082"
)  # one pixel


def _unnamed(root) -> list[str]:
    """The controls under *root* a screen reader can't name, as "Class (parent/…)", and what
    it would read badly."""
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import (
        QAbstractButton,
        QAbstractItemView,
        QAbstractSlider,
        QAbstractSpinBox,
        QCalendarWidget,
        QComboBox,
        QGraphicsView,
        QHeaderView,
        QLineEdit,
        QMenu,
        QPlainTextEdit,
        QScrollBar,
        QTabBar,
        QTextEdit,
        QWidget,
    )

    controls = (
        QAbstractButton,
        QLineEdit,
        QTextEdit,
        QPlainTextEdit,
        QComboBox,
        QAbstractSpinBox,
        QAbstractSlider,
        QAbstractItemView,
        QTabBar,
        QGraphicsView,
    )
    parts_of = (QComboBox, QAbstractSpinBox, QCalendarWidget, QMenu, QAbstractItemView)

    found = []
    for widget in [root, *root.findChildren(QWidget)]:
        if not isinstance(widget, controls) or isinstance(widget, (QScrollBar, QHeaderView)):
            continue
        if widget.isHidden() or _inside(widget, parts_of):
            continue  # hidden on purpose, or a part of a control that has the name
        if isinstance(widget, QAbstractButton) and not widget.text() and widget.icon().isNull():
            continue  # an empty button shows nothing: its text comes before it is shown
        name = QAccessible.queryAccessibleInterface(widget).text(QAccessible.Text.Name).strip()
        glyphs = all(0xE000 <= ord(c) <= 0xF8FF for c in name)  # an icon font's private area
        if not name or glyphs:
            found.append(f"{type(widget).__name__} ({_where(widget)})")
    return found + _read_out_of_order(root) + _misread(root) + _badly_read(root)


def _inside(widget, kinds) -> bool:
    """True if one of *widget*'s ancestors is one of *kinds*."""
    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, kinds):
            return True
        parent = parent.parentWidget()
    return False


def _where(widget) -> str:
    """Where *widget* is, as up to four names from its ancestor to itself."""
    names = []
    while widget is not None and len(names) < 4:
        names.append(widget.objectName() or type(widget).__name__)
        widget = widget.parentWidget()
    return "/".join(reversed(names))


def _badly_read(root) -> list[str]:
    """What a screen reader reads badly under *root*: a row named over two lines (it says them
    as one run-on name), a description with markup (a rich-text tooltip, read tag by tag),
    and a picture without a name that it doesn't skip (announced as just "image")."""
    import re

    from PySide6.QtGui import QAccessible

    items = (QAccessible.Role.ListItem, QAccessible.Role.TreeItem, QAccessible.Role.Cell)
    markup = re.compile(r"<(b|br|i|p|span|div|table|tr|td|a)\b", re.IGNORECASE)
    found = []

    def walk(iface, depth: int) -> None:
        if iface is None or not iface.isValid() or depth > 40 or iface.state().invisible:
            return  # what a screen reader skips, it skips with everything inside
        name = iface.text(QAccessible.Text.Name)
        if iface.role() in items and "\n" in name:
            found.append(f"a row named over two lines: {name!r}")
        if markup.search(iface.text(QAccessible.Text.Description)):
            found.append(f"markup in the description of {iface.role().name} {name!r}")
        if iface.role() == QAccessible.Role.Graphic and not name.strip():
            owner = iface.object()
            found.append(
                f"a picture without a name ({type(owner).__name__} in "
                f"{type(owner.parent()).__name__})"
            )
        for i in range(iface.childCount()):
            walk(iface.child(i), depth + 1)

    walk(QAccessible.queryAccessibleInterface(root), 0)
    return found


def _misread(root) -> list[str]:
    """Choices read as check boxes: a checkable button of an exclusive group is one choice of
    several, a radio button or, when it shows a page, a tab, read as on only when it is."""
    from PySide6.QtGui import QAccessible
    from PySide6.QtWidgets import QAbstractButton

    found = []
    for button in root.findChildren(QAbstractButton):
        group = button.group()
        if group is None or not group.exclusive() or not button.isCheckable():
            continue
        iface = QAccessible.queryAccessibleInterface(button)
        role, state = iface.role(), iface.state()
        on = state.selected if role == QAccessible.Role.PageTab else state.checked
        choice = role in (QAccessible.Role.RadioButton, QAccessible.Role.PageTab)
        if not choice or bool(on) != button.isChecked():
            found.append(f"{role.name} {iface.text(QAccessible.Text.Name)!r} ({bool(on)})")
    return found


def _read_out_of_order(root) -> list[str]:
    """Splitters whose panes a screen reader would read in another order than they show:
    it reads a widget's children in their stacking order."""
    from PySide6.QtWidgets import QSplitter

    found = []
    for splitter in root.findChildren(QSplitter):
        panes = [splitter.widget(i) for i in range(splitter.count())]
        read = [child for child in splitter.children() if child in panes]
        if read != panes:
            found.append(f"reading order of {[type(p).__name__ for p in panes]}")
        handles = [splitter.handle(i) for i in range(splitter.count())]
        order = splitter.children()
        if handles and min(order.index(h) for h in handles) < max(map(order.index, panes)):
            found.append(f"handles under the panes of {[type(p).__name__ for p in panes]}")
    return found


def test_every_page_names_its_controls(window):
    from tools.demo_vault import build_demo

    ids = build_demo(window.vault)
    window.list.refresh()
    window.open_note(ids["Atomic notes"])
    pump()
    missing = {}
    for page in range(window.pages.count()):
        window.show_page(page)
        pump(150)
        for mode in (0, 1, 2) if page == 0 else (0,):
            window.editor.set_view_mode(mode)
            missing.update(dict.fromkeys(_unnamed(window)))
    assert not missing, list(missing)


def test_a_note_row_is_named_by_its_title(window):
    """Arrowing through the note list says each title; the rest of the row comes after it."""
    from PySide6.QtGui import QAccessible

    window.vault.create_note("Spaced repetition", "Reviews at growing intervals.", ["memory"])
    window.list.refresh()
    pump()
    row = QAccessible.queryAccessibleInterface(window.list.view).child(0)
    assert row.text(QAccessible.Text.Name) == "Spaced repetition"
    details = row.text(QAccessible.Text.Description)
    assert "Reviews at growing intervals." in details
    assert "#memory" in details
    assert ".." not in details


def test_the_side_panel_reads_well(window):
    """A link row's two lines (the note, the link type) are one name, and a suggestion says why
    in plain words; the note's picture is named, and the panel's light bulb is skipped."""
    from PySide6.QtGui import QAccessible

    from zettelapp.core.suggest import Suggestion
    from zettelapp.i18n import _
    from zettelapp.ui.side_panel import _SuggestionRow

    window.vault.create_note("Beta", "")
    alpha = window.vault.create_note("Alpha", "See [[Beta]].")
    picture = window.vault.add_image(_PNG, "dot.png")
    alpha.image = picture
    window.vault.save_note(alpha)
    window.open_note(alpha.id)
    pump()
    row = QAccessible.queryAccessibleInterface(window.side.outgoing).child(0)
    assert row.text(QAccessible.Text.Name).startswith("Beta, ")
    assert row.text(QAccessible.Text.Description) == _("(from a [[link]] in the text)")
    assert not _badly_read(window)  # the picture is named, the bulb skipped

    s = Suggestion(
        "x", "Gamma", 0.66, [("Shared tags (Jaccard)", 1.11), ("Title (Levenshtein)", -0.12)]
    )
    shown = _SuggestionRow(s, window.side)  # kept: Qt deletes a widget its wrapper drops
    suggestion = QAccessible.queryAccessibleInterface(shown)
    assert suggestion.text(QAccessible.Text.Name) == "Gamma"
    said = suggestion.text(QAccessible.Text.Description)
    assert "Shared tags (Jaccard) +1.11" in said and "Title (Levenshtein) −0.12" in said
    assert "<" not in said
    assert "<table>" in shown.toolTip()  # the eyes keep the table
    shown.deleteLater()


def test_every_dialog_names_its_controls(window):
    from zettelapp.core.models import Flashcard
    from zettelapp.ui import dialogs
    from zettelapp.ui.history_dialog import NoteHistoryDialog
    from zettelapp.ui.settings_dialog import OptionsDialog

    note = window.vault.create_note("One", "text")
    made = [
        dialogs.AboutDialog(window),
        dialogs.ShortcutsDialog(window),
        dialogs.LinkPickerDialog(window.vault, set(), window),
        dialogs.ExportDialog(window.vault, None, window.resolve_scope, window),
        dialogs.TagOntologyDialog(window.vault, window),
        dialogs.FormulaDialog(window, "a+b"),
        dialogs.AlarmDialog(window),
        dialogs.TextPromptDialog("Add a web link", "Web address", "", window),
        dialogs.CardDialog(Flashcard(id=None, note_id=note.id, front="f", back="b"), window),
        NoteHistoryDialog(window, window.vault, note.id),
        OptionsDialog(window),
    ]
    missing = {}
    for dialog in made:
        dialog.show()
        pages = getattr(dialog, "pages", None)
        for i in range(pages.count() if pages is not None else 1):
            if pages is not None:
                dialog.nav.setCurrentRow(i)
            missing.update(dict.fromkeys(_unnamed(dialog)))
        dialog.close()
        dialog.deleteLater()
    assert not missing, list(missing)


def test_the_zotero_dialog_names_its_controls(window, monkeypatch):
    from zettelapp.ui import zotero_dialog

    monkeypatch.setattr(zotero_dialog.ZoteroDialog, "_run_search", lambda self: None)
    dialog = zotero_dialog.ZoteroDialog(window)
    dialog.show()
    assert not _unnamed(dialog)
    dialog.close()
    dialog.deleteLater()


@pytest.fixture
def announcements(monkeypatch):
    """Record what announce() posts, instead of letting a screen reader hear it."""
    from PySide6.QtGui import QAccessible, QAccessibleAnnouncementEvent

    seen: list = []

    def record(event) -> None:
        if isinstance(event, QAccessibleAnnouncementEvent):
            seen.append(event)

    monkeypatch.setattr(QAccessible, "updateAccessibility", record)
    return seen


def test_the_info_bar_is_announced(window, announcements):
    from PySide6.QtGui import QAccessible

    window.info.show_message("Synced just now.")
    assert [(e.message(), e.politeness()) for e in announcements] == [
        ("Synced just now.", QAccessible.AnnouncementPoliteness.Polite)
    ]
    window.info.show_message("The vault file is locked.", kind="error")
    assert announcements[-1].politeness() == QAccessible.AnnouncementPoliteness.Assertive


def test_a_toast_announces_itself(window, announcements):
    from zettelapp.core.updates import Release
    from zettelapp.i18n import _
    from zettelapp.ui.update_notice import UpdateNotice

    notice = UpdateNotice(window, Release("9.9.9"))
    assert announcements[-1].message() == _("ZettelApp {version} is available").format(
        version="9.9.9"
    )
    notice.close()
    notice.deleteLater()


def test_the_quest_card_announces_its_title(window, announcements):
    from zettelapp.ui.quest_card import CardContent, QuestCard

    card = QuestCard(window, lambda: None, "Close")
    card.set_content(
        CardContent(image="", glyph="sparkle", kicker="Tip", title="Links make structure", story="")
    )
    assert announcements[-1].message() == "Links make structure"
    card.deleteLater()


def test_the_mind_map_announces_the_picked_idea(window, announcements):
    from PySide6.QtCore import Qt

    from zettelapp.ui.mindmap import MindMapView, new_mindmap_node

    view = MindMapView()
    root = new_mindmap_node("Central idea")
    root["children"] = [new_mindmap_node("First"), new_mindmap_node("Second")]
    view.set_mindmap(root)
    view._navigate(Qt.Key.Key_Right)  # the first arrow picks the central idea
    assert announcements[-1].message() == "Central idea"
    view._navigate(Qt.Key.Key_Right)  # the next one moves to its first child
    assert announcements[-1].message() == "First"
    view.deleteLater()


def test_the_review_answer_is_announced(window, announcements):
    from zettelapp.core.quiz import Question

    page = window.review
    page.questions = [
        Question(
            kind="choice",
            prompt="Why?",
            answer="Because it converges.",
            note_id="n",
            note_title="T",
        )
    ]
    page.position = 0
    page._reveal()
    assert announcements[-1].message() == "Because it converges."


def test_a_ring_shows_where_the_keyboard_moved_the_focus_until_a_click(window):
    """Tab or F6 turns the focus ring on, around the control the focus is on, and it follows
    the focus; a click takes it away, so the mouse never brings it up. Screen readers skip it."""
    from PySide6.QtCore import QPoint, QRect, Qt
    from PySide6.QtGui import QAccessible
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    from zettelapp.ui import focus_ring

    app = QApplication.instance()
    rings = focus_ring.install(app)
    try:
        note = window.vault.create_note("A note", "text")
        window.list.refresh()
        window.open_note(note.id)
        pump(50)

        def ring_around() -> QRect | None:
            ring = window.findChild(focus_ring.FocusRing, "FocusRing")
            return ring.geometry() if ring is not None and ring.isVisible() else None

        def around(widget) -> QRect:
            box = QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())
            m = focus_ring.MARGIN
            return box.adjusted(-m, -m, m, m) & window.rect()

        QTest.mouseClick(window.editor.title, Qt.MouseButton.LeftButton)
        assert window.editor.title.hasFocus() and ring_around() is None  # not by the mouse
        QTest.keyClick(window.editor.title, Qt.Key.Key_Tab)
        pump(10)
        assert ring_around() == around(QApplication.focusWidget())
        QTest.keyClick(QApplication.focusWidget(), Qt.Key.Key_F6)
        pump(10)
        assert ring_around() == around(QApplication.focusWidget())  # it follows the focus
        ring = window.findChild(focus_ring.FocusRing, "FocusRing")
        assert QAccessible.queryAccessibleInterface(ring).state().invisible
        QTest.mouseClick(window.list.view.viewport(), Qt.MouseButton.LeftButton)
        assert ring_around() is None
    finally:
        app.removeEventFilter(rings)
        rings.deleteLater()


def test_the_ring_stays_away_when_qt_moves_the_focus_by_itself(window):
    """Qt moves the focus "by Tab" when a dialog opens or the focused control goes away, as on a
    change of page: none of that is the keyboard. A window behind a dialog is not ringed."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialog, QPushButton, QVBoxLayout

    from zettelapp.ui import focus_ring
    from zettelapp.ui.settings_dialog import OptionsDialog

    app = QApplication.instance()
    rings = focus_ring.install(app)
    try:

        def ringed(top) -> bool:
            ring = top.findChild(
                focus_ring.FocusRing, "FocusRing", Qt.FindChildOption.FindDirectChildrenOnly
            )
            return ring is not None and ring.isVisible()

        dialog = OptionsDialog(window)
        dialog.show()
        dialog.activateWindow()
        pump(50)
        assert QApplication.focusWidget() is not None and not ringed(dialog)
        dialog.close()
        window.activateWindow()
        pump(50)

        box = QDialog(window)
        first, second = QPushButton("One", box), QPushButton("Two", box)
        layout = QVBoxLayout(box)
        layout.addWidget(first)
        layout.addWidget(second)
        box.show()
        box.activateWindow()
        pump(50)
        first.setFocus()
        first.hide()  # Qt hands the focus on, "by Tab"
        pump(10)
        assert second.hasFocus() and not ringed(box)
        first.show()
        QTest.keyClick(second, Qt.Key.Key_Tab)
        pump(10)
        assert ringed(box)  # the keyboard did move it
        box.close()

        QTest.keyClick(window.list.view, Qt.Key.Key_F6)
        modal = QDialog(window)
        modal.setModal(True)
        modal.show()
        window.activateWindow()  # as a native file picker leaves it
        window.list.view.setFocus(Qt.FocusReason.ShortcutFocusReason)
        pump(10)
        assert not ringed(window)
        modal.close()
    finally:
        app.removeEventFilter(rings)
        rings.deleteLater()


def test_a_suggested_note_opens_from_the_keyboard(window):
    """A suggested note's title is a link Tab reaches and Enter opens (only a click opened it),
    read as a link a screen reader can press."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QAccessible, QAccessibleActionInterface
    from PySide6.QtTest import QTest

    from zettelapp.core.suggest import Suggestion
    from zettelapp.ui.side_panel import _SuggestionRow
    from zettelapp.ui.widgets import ElidedLink

    gamma = window.vault.create_note("Gamma", "")
    shown = _SuggestionRow(Suggestion(gamma.id, "Gamma", 0.66, []), window.side)  # kept alive
    title = shown.findChild(ElidedLink)
    assert title.focusPolicy() == Qt.FocusPolicy.TabFocus
    QTest.keyClick(title, Qt.Key.Key_Return)
    assert window.current_note_id() == gamma.id
    link = QAccessible.queryAccessibleInterface(title)
    assert link.role() == QAccessible.Role.Link
    assert link.text(QAccessible.Text.Name) == "Gamma"
    assert QAccessibleActionInterface.pressAction() in link.actionInterface().actionNames()
    shown.deleteLater()


def test_tab_can_move_on_from_the_note_text_and_the_mind_map(window):
    """Options ▸ Accessibility ▸ Tab moves to the next control: Tab then leaves the note text and
    the mind map like any other control, and Insert adds an idea to the map."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from zettelapp import settings

    note = window.vault.create_note("Mapped", "text")
    window.list.refresh()
    window.open_note(note.id)
    body, tabs, view = window.editor.body, window.editor.tabs, window.editor.mindmap
    settings.put(settings.TAB_MOVES_FOCUS, True)
    window.settings_changed()
    body.setFocus()
    pump(20)
    QTest.keyClick(body, Qt.Key.Key_Tab)
    pump(20)
    assert not body.hasFocus() and body.toPlainText() == "text"

    tabs.setCurrentIndex(1)
    view.ensure_root("Mapped")
    view.select(view.root["id"])
    view.setFocus()
    pump(20)
    QTest.keyClick(view, Qt.Key.Key_Insert)
    assert view._count() == 2
    view.setFocus()  # leaving the new idea's name box keeps the name
    pump(20)
    assert view._editor is None
    QTest.keyClick(view, Qt.Key.Key_Tab)
    pump(20)
    assert not view.hasFocus() and view._count() == 2

    settings.put(settings.TAB_MOVES_FOCUS, False)
    window.settings_changed()
    tabs.setCurrentIndex(0)
    body.setFocus()
    QTest.keyClick(body, Qt.Key.Key_Tab)
    assert body.hasFocus()  # Tab is the editor's own again


class _SlowReader(Platform):
    """A system whose notifications stay half a minute (Windows' Dismiss notifications after)."""

    def message_seconds(self) -> float:
        return 30.0


def test_messages_stay_as_long_as_the_systems_notifications(monkeypatch):
    from zettelapp import platforms
    from zettelapp.ui.widgets import readable_ms

    monkeypatch.setattr(platforms, "current", _SlowReader)
    assert readable_ms(5000) == 30000
    assert readable_ms(60000) == 60000  # a longer message keeps its own time
    assert readable_ms(0) == 0  # one that stays until replaced still does
    monkeypatch.setattr(platforms, "current", Platform)
    assert readable_ms(5000) == 5000


def test_status_messages_are_announced_and_kept_up(window, announcements, monkeypatch):
    from PySide6.QtWidgets import QStatusBar

    from zettelapp import platforms
    from zettelapp.ui.widgets import StatusBar

    shown = []

    def record(_bar, text, ms=0):
        shown.append((text, ms))

    monkeypatch.setattr(QStatusBar, "showMessage", record)
    monkeypatch.setattr(platforms, "current", _SlowReader)
    assert isinstance(window.statusBar(), StatusBar)
    window.statusBar().showMessage("Linked.", 4000)
    assert shown == [("Linked.", 30000)]
    assert announcements[-1].message() == "Linked."


def test_the_adventure_outline_does_not_pulse_when_the_system_asks_for_less_motion(
    window, monkeypatch
):
    from zettelapp.ui import theme
    from zettelapp.ui.quest_card import Spotlight

    spotlight = Spotlight(window)
    spotlight.point_at(lambda: None)
    assert spotlight.pulsing()
    monkeypatch.setattr(theme, "system_prefers_reduced_motion", lambda: True)
    assert not spotlight.pulsing()  # the outline stays, still
    spotlight.stop()


def test_the_focus_ring_copes_with_pages_that_keep_their_main_window_as_window(window):
    """The pages keep the main window in .window, which hides QWidget.window(): placing the
    ring on one raised "'MainWindow' object is not callable" from the event filter."""
    from zettelapp.ui import focus_ring

    page = window.ask  # one of the pages with page.window = the main window
    assert not callable(page.window)
    window.show()
    window.show_page(4)  # Ask
    pump(10)
    assert page.isVisible()  # hidden widgets are turned away before window() is asked
    focus_ring._ringable(page)  # no TypeError
