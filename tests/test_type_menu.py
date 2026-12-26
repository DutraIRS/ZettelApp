"""The \\ menu of link types in the editor, the underlined unknown ones, and creating them."""

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QTextCharFormat, QTextCursor  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QMenu  # noqa: E402

from tests.test_ui_smoke import window  # noqa: E402, F401
from zettelapp.core.models import LinkType  # noqa: E402
from zettelapp.ui.dialogs import NewLinkTypeDialog  # noqa: E402

WAVE = QTextCharFormat.UnderlineStyle.WaveUnderline


@pytest.fixture
def body(window):  # noqa: F811
    window.vault.create_note("Physics")
    note = window.vault.create_note("Mechanics")
    window.vault_changed_elsewhere()
    window.open_note(note.id)
    window.editor.body.setFocus()
    return window.editor.body


def _rows(body):
    model = body.matches_model
    return [model.index(i, 0).data() for i in range(model.rowCount())]


def _waved(body):
    """The text underlined with a wave."""
    found = ""
    block = body.document().begin()
    while block.isValid():
        for r in block.layout().formats():
            if r.format.underlineStyle() == WAVE:
                found += block.text()[r.start : r.start + r.length]
        block = block.next()
    return found


def _answer(monkeypatch, accept=True, edit=None):
    asked = []

    def answer(dialog):
        asked.append(dialog)
        if edit:
            edit(dialog)
        return accept

    monkeypatch.setattr("zettelapp.ui.editor.run_dialog", answer)
    return asked


def test_picking_a_type_writes_it_and_asks_for_the_note(body, window):  # noqa: F811
    popup = body.completer.popup()
    QTest.keyClicks(body, "\\")
    assert popup.isVisible()
    assert {"Part of", "Contains"} <= set(_rows(body))
    assert not popup.currentIndex().isValid()
    QTest.keyClicks(body, "part")
    assert popup.currentIndex().data() == "Part of"
    QTest.keyClick(popup, Qt.Key.Key_Return)
    assert body.toPlainText() == "part_of::[["
    QTest.qWait(20)
    assert popup.isVisible()
    assert "Physics" in _rows(body)
    QTest.keyClicks(body, "phy")
    QTest.keyClick(popup, Qt.Key.Key_Return)
    assert body.toPlainText() == "part_of::[[Physics]]"
    window.editor.flush()
    assert [l.type for l in window.vault.links_from(window.editor.note.id)] == ["part_of"]


def test_a_click_on_a_type_also_opens_the_list_of_notes(body):
    popup = body.completer.popup()
    QTest.keyClicks(body, "see \\contains")
    rect = popup.visualRect(body.matches_model.index(0, 0))
    QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=rect.center())
    QTest.qWait(20)
    assert body.toPlainText() == "see contains::[["
    assert popup.isVisible()
    assert "Physics" in _rows(body)


@pytest.mark.parametrize(
    ("after", "written"),
    [("[[Physics]]", "part_of::[[Physics]]"), (" [[Physics]] x", "part_of:: [[Physics]] x")],
)
def test_a_link_already_there_takes_the_type(body, window, after, written):  # noqa: F811
    """Not part_of::[[[[Physics]]: the type is for the link the caret is in front of."""
    body.setPlainText(after)
    body.moveCursor(QTextCursor.MoveOperation.Start)
    QTest.keyClicks(body, "\\part")
    QTest.keyClick(body.completer.popup(), Qt.Key.Key_Return)
    QTest.qWait(20)
    assert body.toPlainText() == written
    assert not body.completer.popup().isVisible()
    window.editor.flush()
    assert [l.type for l in window.vault.links_from(window.editor.note.id)] == ["part_of"]


def test_a_backslash_and_enter_is_still_a_line_break(body):
    QTest.keyClicks(body, "one \\")
    QTest.keyClick(body.completer.popup(), Qt.Key.Key_Return)
    assert body.toPlainText() == "one \\\n"
    assert not body.completer.popup().isVisible()


def test_enter_takes_only_a_type_that_starts_with_what_was_typed(body):
    QTest.keyClicks(body, "use \\n")  # Contains and others have an n, none starts with it
    popup = body.completer.popup()
    assert popup.isVisible() and "Contains" in _rows(body)
    assert not popup.currentIndex().isValid()
    QTest.keyClick(popup, Qt.Key.Key_Return)
    assert body.toPlainText() == "use \\n\n"


def test_creating_a_type_of_several_words(body, window, monkeypatch):  # noqa: F811
    _answer(monkeypatch)
    QTest.keyClicks(body, "\\same as")
    popup = body.completer.popup()
    assert _rows(body) == ["Create link type “Same as”…"]
    QTest.keyClick(popup, Qt.Key.Key_Down)
    QTest.keyClick(popup, Qt.Key.Key_Return)
    QTest.qWait(30)
    assert body.toPlainText() == "same_as::[["
    assert window.vault.link_type_map()["same_as"].label == "Same as"


def test_the_arrow_keys_reach_the_list_before_a_letter(body):
    QTest.keyClicks(body, "\\")
    popup = body.completer.popup()
    first = _rows(body)[0]
    QTest.keyClick(popup, Qt.Key.Key_Down)
    assert popup.currentIndex().data() == first


@pytest.mark.parametrize("text", ["\\*", "\\frac{", "C:\\part", "$\\part", "`\\part"])
def test_other_backslashes_are_left_alone(body, text):
    QTest.keyClicks(body, text)
    assert not body.completer.popup().isVisible()
    assert body.toPlainText() == text


def test_creating_a_type_from_the_menu(body, window, monkeypatch):  # noqa: F811
    asked = _answer(monkeypatch)
    QTest.keyClicks(body, "\\equivalent")
    popup = body.completer.popup()
    assert _rows(body) == ["Create link type “Equivalent”…"]
    assert not popup.currentIndex().isValid()  # Enter would not create one by accident
    QTest.keyClick(popup, Qt.Key.Key_Down)
    QTest.keyClick(popup, Qt.Key.Key_Return)
    QTest.qWait(30)
    assert len(asked) == 1
    assert body.toPlainText() == "equivalent::[["
    assert "equivalent" in window.vault.link_type_map()


def test_an_unknown_type_is_underlined_until_it_exists(body, window):  # noqa: F811
    body.setPlainText(
        "equivalent_to::[[Physics]] supports::[[Physics]]\n```\nfoo::[[Nowhere]]\n```"
    )
    assert _waved(body) == "equivalent_to"
    window.editor.flush()
    window._refresh_side()
    row = window.side.outgoing.item(0).text() + window.side.outgoing.item(1).text()
    assert "unknown type “equivalent_to”" in row
    window.vault.save_link_type(LinkType("", "Equivalent to", "", "#123456", directed=False))
    window.link_types_changed()
    assert _waved(body) == ""
    assert "unknown" not in window.side.outgoing.item(0).text()
    assert not window.editor._dirty  # only the colours changed


def _menu(body, text):
    cursor = QTextCursor(body.document())
    cursor.setPosition(body.toPlainText().index(text) + 2)
    menu = QMenu()
    body._add_type_actions(menu, cursor)
    return menu, {a.text(): a for a in menu.actions() if a.text()}


def test_the_menu_at_a_place_is_about_the_name_there(body):
    body.setPlainText("see suports::[[Physics]] and more")
    cursor = QTextCursor(body.document())
    cursor.setPosition(7)
    on_name = body.cursorRect(cursor).center()
    cursor.setPosition(30)
    elsewhere = body.cursorRect(cursor).center()
    texts = [a.text() for a in body.context_menu(on_name).actions()]
    assert texts[:2] == ["Change to “Supports”", "Create link type “Suports”…"]
    assert "Change to “Supports”" not in [a.text() for a in body.context_menu(elsewhere).actions()]
    body.setTextCursor(QTextCursor(body.document()))  # the menu key asks about the caret
    assert "Change to “Supports”" not in [
        a.text() for a in body.context_menu(on_name, True).actions()
    ]


def test_right_click_creates_the_type(body, window, monkeypatch):  # noqa: F811
    _answer(monkeypatch)
    body.setPlainText("equivalent_to::[[Physics]]")
    window.editor.flush()
    menu, actions = _menu(body, "equivalent_to")
    assert list(actions) == ["Create link type “Equivalent to”…"]
    actions["Create link type “Equivalent to”…"].trigger()
    assert body.toPlainText() == "equivalent_to::[[Physics]]"
    assert [l.type for l in window.vault.links_from(window.editor.note.id)] == ["equivalent_to"]
    assert "Equivalent to" in window.side.outgoing.item(0).text()


def test_a_type_created_with_another_name_is_written_over_the_old_one(body, monkeypatch):
    _answer(monkeypatch, edit=lambda d: d.name.setText("Same as"))
    body.setPlainText("a equivalent_to::[[Physics]]")
    _menu_, actions = _menu(body, "equivalent_to")
    actions["Create link type “Equivalent to”…"].trigger()
    assert body.toPlainText() == "a same_as::[[Physics]]"


def test_right_click_corrects_a_slip(body):
    body.setPlainText("x suports::[[Physics]]")
    _menu_, actions = _menu(body, "suports")
    assert list(actions)[0] == "Change to “Supports”"
    actions["Change to “Supports”"].trigger()
    assert body.toPlainText() == "x supports::[[Physics]]"
    assert _menu(body, "supports")[1] == {}


def test_cancelling_changes_nothing(body, window, monkeypatch):  # noqa: F811
    _answer(monkeypatch, accept=False)
    before = set(window.vault.link_type_map())
    body.setPlainText("equivalent_to::[[Physics]]")
    _menu_, actions = _menu(body, "equivalent_to")
    actions["Create link type “Equivalent to”…"].trigger()
    assert body.toPlainText() == "equivalent_to::[[Physics]]"
    assert set(window.vault.link_type_map()) == before


def test_the_window_refuses_a_name_already_taken(window):  # noqa: F811
    types = window.vault.link_types()
    dialog = NewLinkTypeDialog("Supports", types, window)
    assert not dialog._ok.isEnabled()
    dialog.name.setText("Backs up")
    assert dialog._ok.isEnabled()
    dialog.directed.setChecked(False)
    dialog.transitive.setChecked(True)
    lt = dialog.link_type()
    assert (lt.label, lt.directed, lt.transitive) == ("Backs up", False, True)
    dialog.deleteLater()


def test_the_tip_says_the_type_is_unknown(body):
    body.setPlainText("equivalent_to::[[Physics]]")
    cursor = QTextCursor(body.document())
    cursor.setPosition(4)
    at = body.cursorRect(cursor).center() + QPoint(2, 0)
    assert "equivalent_to" in body._tip_at(at)
