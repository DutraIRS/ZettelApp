"""Small reusable widgets."""

from __future__ import annotations

import functools
import html
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import (
    QAbstractListModel,
    QEvent,
    QModelIndex,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAccessible,
    QAccessibleActionInterface,
    QAccessibleAnnouncementEvent,
    QAccessibleInterface,
    QAction,
    QFontDatabase,
    QFontMetrics,
    QIcon,
    QPainter,
    QPalette,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QAccessibleWidget,
    QBoxLayout,
    QComboBox,
    QCompleter,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStatusBar,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetItem,
)

from zettelapp import platforms
from zettelapp.core.textutil import fold, normalize_tag
from zettelapp.i18n import _
from zettelapp.ui import icons, theme


class ToggleSwitch(QAbstractButton):
    """A Windows 11 style on/off switch (checkable; Space toggles it)."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(40, 22)

    def paintEvent(self, event) -> None:  # noqa: N802
        t = theme.current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        h = 18.0
        track = QRectF(2, (self.height() - h) / 2, h * 2, h)
        on = self.isChecked()
        if self.hasFocus():
            painter.setPen(QPen(t.q("text"), 1.5))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(track.adjusted(-2, -2, 2, 2), h / 2 + 2, h / 2 + 2)
        painter.setPen(Qt.PenStyle.NoPen if on else QPen(t.q("text_secondary"), 1))
        painter.setBrush(t.q("accent") if on else Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(track.adjusted(0.5, 0.5, -0.5, -0.5), h / 2, h / 2)
        radius = (5.5 if self.underMouse() else 4.5) if self.isEnabled() else 4.0
        x = track.right() - h / 2 if on else track.left() + h / 2
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(t.q("on_accent") if on else t.q("text_secondary"))
        painter.drawEllipse(QPointF(x, track.center().y()), radius, radius)


_LAST_FOLDER_KEY = "dialogs/lastFolder"


def dialog_start(name: str = "") -> str:
    """Where a file dialog without a folder of its own opens, with *name* proposed.

    Left to itself, such a dialog opens the process's working folder: the install folder
    when ZettelApp starts from its Windows shortcut, the home folder or "/" on Linux. So it
    opens the folder last used here instead, or Documents the first time."""
    from zettelapp import settings
    from zettelapp.paths import documents_dir

    folder = settings.store().value(_LAST_FOLDER_KEY, "")
    if not isinstance(folder, str) or not folder or not Path(folder).is_dir():
        folder = str(documents_dir())
    return str(Path(folder) / name) if name else folder


def remember_folder(path: str) -> None:
    """Note the folder of a file chosen in a dialog that used dialog_start()."""
    if path:
        from zettelapp import settings

        settings.store().setValue(_LAST_FOLDER_KEY, str(Path(path).parent))


def place_dialog(dialog: QDialog, key: str, size: QSize) -> None:
    """Put *dialog* where the user last left it, kept on a screen by Qt; the first time,
    centred on its window at *size*, but never larger than that window's screen.

    Call it once the dialog is built; save_dialog_place() keeps the place when it closes."""
    from zettelapp import settings

    saved = settings.store().value(key)
    if saved and dialog.restoreGeometry(saved):
        return
    parent = dialog.parentWidget()
    window = parent.window() if parent is not None else None
    screen = (window.screen() if window is not None else dialog.screen()).availableGeometry()
    width = min(size.width(), screen.width() - 40)
    height = min(size.height(), screen.height() - 40)
    centre = window.frameGeometry().center() if window is not None else screen.center()
    rect = QRect(0, 0, width, height)
    rect.moveCenter(centre)
    rect.moveLeft(max(screen.left() + 20, min(rect.left(), screen.right() - 20 - width)))
    rect.moveTop(max(screen.top() + 20, min(rect.top(), screen.bottom() - 20 - height)))
    dialog.setGeometry(rect)


def save_dialog_place(dialog: QDialog, key: str) -> None:
    from zettelapp import settings

    settings.put(key, dialog.saveGeometry())


def font_family_box() -> QComboBox:
    """The installed fonts, to choose the note text's from; the first entry, with "" as its
    data, leaves the theme's own. select_font_family() shows the chosen one."""
    box = QComboBox()
    box.setAccessibleName(_("Editor text font"))
    box.addItem(_("Theme default"), "")
    for family in sorted(QFontDatabase.families(), key=str.casefold):
        box.addItem(family, family)
    return box


def select_font_family(box: QComboBox, family: str) -> None:
    box.setCurrentIndex(max(0, box.findData(family)))


def run_dialog(dialog: QDialog) -> int:
    """Show a modal dialog, then free it: it would otherwise last as long as its parent.
    The caller can still read its answers until returning to the event loop."""
    result = dialog.exec()
    dialog.deleteLater()
    return result


def plain(text: str) -> str:
    """*text* for a tooltip or a message box, where Qt takes anything with a tag in it for HTML:
    a note called <img src=…> would have its picture loaded, from another computer too."""
    if "<" not in text and "&" not in text:
        return text
    return f'<p style="white-space:pre-wrap">{html.escape(text)}</p>'


def label(text: str = "", role: str | None = None, wrap: bool = False) -> QLabel:
    """A label that shows *text* as it is written, never as HTML (see plain)."""
    w = QLabel()
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setText(text)
    if role:
        w.setProperty("role", role)
    w.setWordWrap(wrap)
    return w


def tool_button(
    icon_name: str,
    tooltip: str,
    on_click: Callable | None = None,
    checkable: bool = False,
    text: str = "",
) -> QToolButton:
    b = QToolButton()
    b.setIcon(icons.icon(icon_name))
    b.setIconSize(QSize(16, 16))
    b.setToolTip(tooltip)
    b.setAccessibleName(tooltip.split(" (")[0])
    b.setCheckable(checkable)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if text:
        b.setText(text)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    if on_click:
        b.clicked.connect(on_click)
    return b


def accent_button(
    text: str, on_click: Callable | None = None, icon_name: str | None = None
) -> QPushButton:
    b = QPushButton(text)
    b.setProperty("accent", True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if icon_name:
        b.setIcon(icons.icon(icon_name, theme.current().on_accent))
    if on_click:
        b.clicked.connect(on_click)
    return b


def link_button(text: str, on_click: Callable | None = None) -> QPushButton:
    b = QPushButton(text)
    b.setProperty("flat", True)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if on_click:
        b.clicked.connect(on_click)
    return b


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, margins: int = 16, spacing: int = 10):
        super().__init__(parent)
        self.setObjectName("Card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(margins, margins, margins, margins)
        self.body.setSpacing(spacing)


class FlowLayout(QLayout):
    """Lays children out in reading order (right to left in Arabic), wrapping like text."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6):
        super().__init__(parent)
        self._items: list = []
        self._spacing = spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item) -> None:  # noqa: N802 - Qt API
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def insertWidget(self, index: int, widget: QWidget) -> None:  # noqa: N802
        self.addChildWidget(widget)
        self._items.insert(index, QWidgetItem(widget))
        self.invalidate()

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._layout(QRect(0, 0, width, 0), dry=True)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._layout(rect, dry=False)

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _layout(self, rect: QRect, dry: bool) -> int:
        owner = self.parentWidget()
        rtl = owner.isRightToLeft() if owner is not None else False
        x, y, line = rect.x(), rect.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            if x + hint.width() > rect.right() and line > 0:
                x, y = rect.x(), y + line + self._spacing
                line = 0
            if not dry:
                left = rect.x() + rect.right() + 1 - x - hint.width() if rtl else x  # mirrored
                item.setGeometry(QRect(QPoint(left, y), hint))
            x += hint.width() + self._spacing
            line = max(line, hint.height())
        return y + line - rect.y()


class ReflowRow(QWidget):
    """Widgets side by side while they fit, one under another when they don't, so a page
    still works in half a screen. Its minimum width is the widest child's, not their sum."""

    def __init__(self, spacing: int = 12, parent: QWidget | None = None):
        super().__init__(parent)
        self._box = QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        self._box.setContentsMargins(0, 0, 0, 0)
        self._box.setSpacing(spacing)

    def addWidget(self, widget: QWidget, stretch: int = 0) -> None:  # noqa: N802 - as Qt's
        self._box.addWidget(widget, stretch)

    def _children(self) -> list[QWidget]:
        items = (self._box.itemAt(i).widget() for i in range(self._box.count()))
        return [w for w in items if w is not None and not w.isHidden()]

    def _side_by_side(self) -> int:
        kids = self._children()
        widths = sum(w.minimumSizeHint().expandedTo(w.minimumSize()).width() for w in kids)
        return widths + self._box.spacing() * max(0, len(kids) - 1)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        kids = self._children()
        width = max(
            (w.minimumSizeHint().expandedTo(w.minimumSize()).width() for w in kids), default=0
        )
        return QSize(width, self._box.minimumSize().height())

    def resizeEvent(self, event) -> None:  # noqa: N802
        fits = event.size().width() >= self._side_by_side()
        direction = QBoxLayout.Direction.LeftToRight if fits else QBoxLayout.Direction.TopToBottom
        if self._box.direction() != direction:
            self._box.setDirection(direction)
            self.updateGeometry()
        super().resizeEvent(event)


class FoldedTags(QAbstractListModel):
    """The tag list behind TagCompleter: the display text is the tag itself, while the
    completion role carries it folded, so matching needs no accents."""

    FoldedRole = Qt.ItemDataRole.UserRole + 1

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._tags: list[str] = []

    def set_tags(self, tags: list[str]) -> None:
        self.beginResetModel()
        self._tags = list(tags)
        self.endResetModel()

    def rowCount(self, parent: QModelIndex | None = None) -> int:  # noqa: N802 - Qt API
        return 0 if parent is not None and parent.isValid() else len(self._tags)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802 - Qt API
        if not index.isValid():
            return None
        tag = self._tags[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return tag
        if role == self.FoldedRole:
            return fold(tag)
        return None


class TagCompleter(QCompleter):
    """Completes tags ignoring accents: what was typed and the candidates are compared
    folded, so “acao” finds “Ação” and “ação” finds it too."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setModel(FoldedTags(self))
        self.setCompletionRole(FoldedTags.FoldedRole)  # after setModel, which resets the role
        self.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.setFilterMode(Qt.MatchFlag.MatchContains)

    def set_tags(self, tags: list[str]) -> None:
        self.model().set_tags(tags)

    def splitPath(self, path: str) -> list[str]:  # noqa: N802 - Qt API
        return [fold(path)]


class TagEditor(QWidget):
    """Tag chips plus an inline field with completion. Emits the new tag list.

    Tags written as #tag in the note text are shown as outlined chips that can't be
    removed here: they come and go with the text.
    """

    tagsChanged = Signal(list)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._tags: list[str] = []
        self._inline: list[str] = []
        self.flow = FlowLayout(self)
        self.input = QLineEdit()
        self.input.setPlaceholderText(_("Add tag"))
        self.input.setAccessibleName(_("Add tag"))
        self.input.setFixedWidth(120)
        self.input.setStyleSheet(
            "QLineEdit { border: none; background: transparent; padding: 2px 4px; }"
        )
        self.input.returnPressed.connect(self._commit)
        self.completer = TagCompleter(self)
        self.input.setCompleter(self.completer)
        self.completer.activated.connect(lambda _unused: QTimer.singleShot(0, self._commit))
        self.flow.addWidget(self.input)

    def set_known_tags(self, tags: list[str]) -> None:
        self.completer.set_tags(tags)

    def set_tags(self, tags: list[str], inline: list[str] | None = None) -> None:
        self._tags = list(tags)
        self._inline = [t for t in inline or [] if t not in self._tags]
        self.input.clear()  # a tag typed but not entered belongs to the note it was typed on
        self._rebuild()

    def set_inline_tags(self, inline: list[str]) -> None:
        inline = [t for t in inline if t not in self._tags]
        if inline != self._inline:
            self._inline = inline
            self._rebuild()

    def tags(self) -> list[str]:
        """The tags added here (not the ones written in the text)."""
        return list(self._tags)

    def _rebuild(self) -> None:
        while self.flow.count() > 1:
            item = self.flow.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for i, tag in enumerate(self._tags):
            chip = QToolButton()
            chip.setObjectName("Chip")
            chip.setText(f"#{tag}  ✕")
            chip.setToolTip(_("Remove tag “{tag}”").format(tag=tag))
            chip.setAccessibleName(_("Tag {tag}, press to remove").format(tag=tag))
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _unused=False, t=tag: self._remove(t))
            self.flow.insertWidget(i, chip)
        for i, tag in enumerate(self._inline, start=len(self._tags)):
            chip = QToolButton()
            chip.setObjectName("Chip")
            chip.setProperty("inline", True)
            chip.setText(f"#{tag}")
            chip.setToolTip(
                _("Written in the note text. Delete “#{tag}” there to remove this tag.").format(
                    tag=tag
                )
            )
            chip.setAccessibleName(_("Tag {tag}, from the note text").format(tag=tag))
            chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            self.flow.insertWidget(i, chip)
        self.updateGeometry()

    def _commit(self) -> None:
        tag = normalize_tag(self.input.text())
        self.input.clear()
        if tag and tag not in self._tags:
            self._tags.append(tag)
            self._inline = [t for t in self._inline if t != tag]
            self._rebuild()
            self.tagsChanged.emit(self.tags())

    def _remove(self, tag: str) -> None:
        if tag in self._tags:
            self._tags.remove(tag)
            self._rebuild()
            self.tagsChanged.emit(self.tags())


CLEAR_ACTION = "_q_qlineeditclearaction"
"""The name Qt gives the action behind a line edit's clear button."""


def clear_button(edit: QLineEdit) -> None:
    """Give a line edit its clear button, named: Qt leaves the name blank, and a screen reader
    then announces a button without saying what it does. The button is named, not its action:
    a change to the action shows the button even while the field is empty."""
    edit.setClearButtonEnabled(True)
    action = edit.findChild(QAction, CLEAR_ACTION)
    for button in edit.findChildren(QToolButton):
        if action is not None and button.defaultAction() is action:
            button.setAccessibleName(_("Clear"))
            button.setToolTip(_("Clear"))


def count_unit(spin: QSpinBox, form: Callable[[int], str]) -> None:
    """Write a count's unit around a spin box's number, in the plural form the number takes.
    *form* gives the text for a count with {n} where the number goes, as
    ``lambda n: n_("{n} note", "{n} notes", n)``. A form that spells its number out (Arabic
    says "one note" and "two notes" in words) gives way to the form for many: the spin box
    shows the number in figures."""

    def update(value: int) -> None:
        text = form(value)
        if "{n}" not in text:
            text = form(100)
        before, _gap, after = text.partition("{n}")
        spin.setPrefix(before)
        spin.setSuffix(after)

    spin.valueChanged.connect(update)
    update(spin.value())


ROLE_PROPERTY = "accessibleRole"
"""The widget property read_as() keeps the role in."""
DECORATIVE_PROPERTY = "accessibleDecorative"
"""The widget property decorative() marks a picture with."""


class _ReadAs(QAccessibleWidget):
    """A widget as a screen reader gets it under the role read_as() gave it. A button keeps
    what Qt's own interface gives it: its name, its checked state and its press action."""

    def text(self, kind: QAccessible.Text) -> str:
        widget = self.widget()
        if kind == QAccessible.Text.Name and isinstance(widget, QAbstractButton):
            mnemonic_free = widget.text().replace("&&", "\0").replace("&", "").replace("\0", "&")
            return widget.accessibleName() or mnemonic_free
        return super().text(kind)

    def state(self) -> QAccessible.State:
        state = super().state()
        widget = self.widget()
        if isinstance(widget, QAbstractButton) and widget.isCheckable():
            if self.role() == QAccessible.Role.PageTab:  # a tab is selected, not checked
                state.selectable = True
                state.selected = widget.isChecked()
            else:
                state.checkable = True
                state.checked = widget.isChecked()
        return state

    def actionNames(self) -> list[str]:  # noqa: N802 - Qt API
        names = super().actionNames()
        if isinstance(self.widget(), (QAbstractButton, ElidedLink)):
            names = [QAccessibleActionInterface.pressAction(), *names]
        return names

    def doAction(self, name: str) -> None:  # noqa: N802 - Qt API
        widget = self.widget()
        if name != QAccessibleActionInterface.pressAction():
            super().doAction(name)
        elif isinstance(widget, QAbstractButton):
            widget.click()
        elif isinstance(widget, ElidedLink):
            widget.activated.emit()


class _Decorative(QAccessibleWidget):
    """A picture that only decorates, as screen readers get it: invisible, which Narrator and
    Orca skip (Qt leaves invisible elements out of the tree it gives UI Automation)."""

    def state(self) -> QAccessible.State:
        state = super().state()
        state.invisible = True
        return state


def _read_as_factory(_class_name: str, obj: QObject) -> QAccessibleInterface | None:
    if obj is None or not obj.isWidgetType():
        return None
    if obj.property(DECORATIVE_PROPERTY):
        return _Decorative(obj, QAccessible.Role.Graphic)
    role = obj.property(ROLE_PROPERTY)
    return _ReadAs(obj, QAccessible.Role(role)) if role else None


@functools.cache
def _install_read_as() -> None:
    QAccessible.installFactory(_read_as_factory)


def read_as(widget: QWidget, role: QAccessible.Role) -> None:
    """Have screen readers read *widget* as *role*; call it before the widget is first shown.
    Qt reads every checkable button as a check box, even one of an exclusive group, where only
    one can be on: give those QAccessible.Role.RadioButton, or PageTab when the button shows
    one of several pages."""
    _install_read_as()
    widget.setProperty(ROLE_PROPERTY, role.value)


def read_on_one_line(item: QListWidgetItem) -> QListWidgetItem:
    """Have a screen reader read a row shown on two lines as one name, the lines in the order
    they show with a comma between them: it reads a line break as nothing, so the end of one
    line would run into the start of the next."""
    item.setData(Qt.ItemDataRole.AccessibleTextRole, ", ".join(item.text().splitlines()))
    return item


def decorative(widget: QWidget) -> QWidget:
    """Leave *widget*, an icon beside text that already says what it means, out of what screen
    readers read, as the web's ``alt=""`` does: a picture without a name is otherwise announced
    as just "image". Call it before the widget is first shown."""
    _install_read_as()
    widget.setProperty(DECORATIVE_PROPERTY, True)
    return widget


def readable_ms(timeout_ms: int) -> int:
    """How long a message that goes away by itself stays: *timeout_ms*, or the system's own
    notification time if that is longer (Windows' *Dismiss notifications after*, raised by
    people who read slowly). 0 stays 0: the message stays until replaced."""
    if not timeout_ms:
        return 0
    return max(timeout_ms, round(platforms.current().message_seconds() * 1000))


class StatusBar(QStatusBar):
    """The window's status bar. Its messages are spoken by the screen reader (they appear
    without taking focus, so otherwise they are only seen) and stay at least as long as the
    system's own notifications."""

    def showMessage(self, text: str, timeout: int = 0) -> None:  # noqa: N802 - Qt API
        super().showMessage(text, readable_ms(timeout))
        if text:
            announce(self, text)


def announce(widget: QWidget, text: str, assertive: bool = False) -> None:
    """Have the screen reader speak *text* while the focus stays put: what appears without
    taking focus (an info bar, a toast, a picked idea, a revealed answer) is otherwise only
    seen, never heard. Polite announcements wait for the reader to fall silent; assertive
    ones (errors) interrupt it."""
    event = QAccessibleAnnouncementEvent(widget, text)
    event.setPoliteness(
        QAccessible.AnnouncementPoliteness.Assertive
        if assertive
        else QAccessible.AnnouncementPoliteness.Polite
    )
    QAccessible.updateAccessibility(event)


class Splitter(QSplitter):
    """A QSplitter whose panes a screen reader reads in the order they show. QSplitter lowers
    each pane it takes under its handles, which leaves its children, the order Narrator and
    Orca read, the reverse of the panes'. The panes are put back in order, under the handles
    still (a thin handle overlaps its neighbours to be easier to grab)."""

    def addWidget(self, widget: QWidget) -> None:  # noqa: N802 - Qt API
        super().addWidget(widget)
        self._read_in_order()

    def insertWidget(self, index: int, widget: QWidget) -> None:  # noqa: N802 - Qt API
        super().insertWidget(index, widget)
        self._read_in_order()

    def _read_in_order(self) -> None:
        for i in range(self.count()):
            self.widget(i).raise_()
        for i in range(self.count()):
            self.handle(i).raise_()


class IconLineEdit(QLineEdit):
    """A line edit with an icon at its start, painted as Qt places a leading action's icon. An
    icon added as an action becomes a button with no name that does nothing, which a screen
    reader still announces."""

    ICON = 16
    ROOM = 26  # Qt's leading action: a 22-pixel button, 4 pixels in from the edge

    def __init__(self, icon_name: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._icon_name = icon_name
        self._fit_margins()

    def _fit_margins(self) -> None:
        if self.isRightToLeft():
            self.setTextMargins(0, 0, self.ROOM, 0)
        else:
            self.setTextMargins(self.ROOM, 0, 0, 0)

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.type() == QEvent.Type.LayoutDirectionChange:
            self._fit_margins()
        super().changeEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().paintEvent(event)
        size = self.ICON
        x = self.width() - 7 - size if self.isRightToLeft() else 7
        mode = QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled
        icon = icons.icon(self._icon_name, theme.current().text_muted, size)
        painter = QPainter(self)
        icon.paint(painter, QRect(x, (self.height() - size) // 2, size, size), mode=mode)


class SearchBox(IconLineEdit):
    def __init__(self, placeholder: str = "Search", parent: QWidget | None = None):
        super().__init__("search", parent)
        self.setObjectName("Search")
        self.setPlaceholderText(placeholder)
        self.setAccessibleName(placeholder)
        clear_button(self)
        self.setStyleSheet("QLineEdit#Search { padding-left: 4px; }")


class ElidedLabel(QLabel):
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        metrics = QFontMetrics(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        text = metrics.elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width())
        painter.drawText(self.rect(), int(self.alignment()), text)


class ElidedLink(ElidedLabel):
    """A title that opens what it names, ended with "…" when it is too long for its room: a
    click opens it, and so do Enter and Space once Tab reaches it. Read as a link."""

    activated = Signal()

    def __init__(self, text: str, parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setAccessibleName(text)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        read_as(self, QAccessible.Role.Link)

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit()
        else:
            super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit()
        else:
            super().keyPressEvent(event)


class ElidedComboBox(QComboBox):
    """A combo box that ends text too long for it with "…" instead of cutting it off, and
    shows the whole text when hovered."""

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QStylePainter(self)
        painter.setPen(self.palette().color(QPalette.ColorRole.Text))
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        field = self.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, option, QStyle.SubControl.SC_ComboBoxEditField, self
        )
        room = field.width() - (0 if option.currentIcon.isNull() else option.iconSize.width() + 4)
        full = option.currentText
        option.currentText = self.fontMetrics().elidedText(full, Qt.TextElideMode.ElideRight, room)
        tip = full if option.currentText != full else ""
        if self.toolTip() != tip:
            self.setToolTip(tip)
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)


class InfoBar(QFrame):
    """A dismissible message strip (the Windows "InfoBar" pattern)."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setVisible(False)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 6, 6)
        self.icon = decorative(QLabel())
        self.text = label(wrap=True)
        self.action = link_button("")
        self.close_button = tool_button("cancel", _("Dismiss"), self.hide)
        row.addWidget(self.icon)
        row.addWidget(self.text, 1)
        row.addWidget(self.action)
        row.addWidget(self.close_button)
        self._timer = QTimer(self, singleShot=True, timeout=self.hide)
        self._callback: Callable | None = None
        self._kind = "info"
        self.action.clicked.connect(self._run)

    def show_message(
        self,
        text: str,
        kind: str = "info",
        action: str | None = None,
        callback: Callable | None = None,
        timeout_ms: int = 8000,
    ) -> None:
        self._kind = kind
        self.refresh_style()
        self.text.setText(text)
        announce(self, text, assertive=kind == "error")
        self.action.setVisible(bool(action))
        self.action.setText(action or "")
        self._callback = callback
        self.show()
        self._timer.stop()
        if timeout_ms:
            self._timer.start(readable_ms(timeout_ms))

    def refresh_style(self) -> None:
        """Colour the strip from the current theme (again after a theme switch)."""
        t = theme.current()
        kind = self._kind
        color = {"info": t.accent, "success": t.success, "error": t.danger}.get(kind, t.accent)
        self.setStyleSheet(
            f"InfoBar {{ background: {t.surface}; border: 1px solid {t.border};"
            f" border-left: 4px solid {color}; border-radius: 6px; }}"
        )
        glyph = {"info": "info", "success": "check", "error": "info"}.get(kind, "info")
        self.icon.setPixmap(icons.icon(glyph, color).pixmap(18, 18))

    def _run(self) -> None:
        if self._callback:
            self._callback()
        self.hide()


class ScopePicker(QWidget):
    """Choose a set of notes: the whole vault, a note's neighbourhood or a tag."""

    changed = Signal()

    def __init__(self, parent: QWidget | None = None, allow_current: bool = True):
        super().__init__(parent)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.mode = QComboBox()
        self.mode.setAccessibleName(_("Scope"))
        self.mode.addItem(_("Entire collection"), "all")
        if allow_current:
            self.mode.addItem(_("Current note and linked notes"), "subgraph")
        self.mode.addItem(_("Notes with tag"), "tag")
        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(1, 6)
        self.depth_spin.setValue(2)
        self.depth_spin.setPrefix(_("Depth "))
        self.depth_spin.setAccessibleName(_("Depth ").strip())
        self.depth_spin.setToolTip(_("How many links away from the current note to include"))
        self.tag = QComboBox()
        self.tag.setAccessibleName(_("Tag"))
        self.tag.setMinimumWidth(140)
        row.addWidget(self.mode)
        row.addWidget(self.depth_spin)
        row.addWidget(self.tag)
        row.addStretch(1)
        self.mode.currentIndexChanged.connect(self._update)
        self.depth_spin.valueChanged.connect(self.changed)
        self.tag.currentIndexChanged.connect(self.changed)
        self._update()

    def set_tags(self, tags: list[tuple[str, int]]) -> None:
        current = self.tag.currentData()
        self.tag.blockSignals(True)
        self.tag.clear()
        for name, count in tags:
            self.tag.addItem(f"#{name} ({count})", name)
        index = self.tag.findData(current)
        self.tag.setCurrentIndex(max(0, index))
        self.tag.blockSignals(False)

    def set_mode(self, mode: str) -> None:
        index = self.mode.findData(mode)
        if index >= 0:
            self.mode.setCurrentIndex(index)

    def _update(self) -> None:
        mode = self.mode.currentData()
        self.depth_spin.setVisible(mode == "subgraph")
        self.tag.setVisible(mode == "tag")
        self.changed.emit()

    def value(self) -> tuple[str, int, str | None]:
        return self.mode.currentData(), self.depth_spin.value(), self.tag.currentData()
