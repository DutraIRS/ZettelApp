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


def _unnamed(root) -> list[str]:
    """The controls under *root* a screen reader can't name, as "Class (parent/…)"."""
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

    def inside(widget, kinds) -> bool:
        parent = widget.parentWidget()
        while parent is not None:
            if isinstance(parent, kinds):
                return True
            parent = parent.parentWidget()
        return False

    def where(widget) -> str:
        names = []
        while widget is not None and len(names) < 4:
            names.append(widget.objectName() or type(widget).__name__)
            widget = widget.parentWidget()
        return "/".join(reversed(names))

    found = []
    for widget in [root, *root.findChildren(QWidget)]:
        if not isinstance(widget, controls) or isinstance(widget, (QScrollBar, QHeaderView)):
            continue
        if widget.isHidden() or inside(widget, parts_of):
            continue  # hidden on purpose, or a part of a control that has the name
        if isinstance(widget, QAbstractButton) and not widget.text() and widget.icon().isNull():
            continue  # an empty button shows nothing: its text comes before it is shown
        name = QAccessible.queryAccessibleInterface(widget).text(QAccessible.Text.Name).strip()
        glyphs = all(0xE000 <= ord(c) <= 0xF8FF for c in name)  # an icon font's private area
        if not name or glyphs:
            found.append(f"{type(widget).__name__} ({where(widget)})")
    return found + _read_out_of_order(root) + _misread(root)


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
    from zettelapp.i18n import _
    from zettelapp.ui.update_notice import UpdateNotice

    notice = UpdateNotice(window, "9.9.9")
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
