"""A ring around the control the keyboard moved to, as Windows draws its focus visuals.

Moving the focus with Tab, Ctrl+Tab, F6 or an access key turns the ring on; it follows the focus
from then on and goes at the next click, so the mouse never brings it up. Nor does Qt, which moves
the focus "by Tab" itself when a dialog opens or the focused control is hidden or disabled (as on
a change of page): only a key press counts. A window behind a dialog is not ringed. It is drawn in
the theme's text colour, which every background of the theme contrasts with, with a line of the
window's colour inside it that keeps it apart from the control's own border (Windows' two-tone
focus visual: one of the two always stands out).
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QMenuBar, QWidget
from shiboken6 import isValid

from zettelapp.ui import theme
from zettelapp.ui.widgets import decorative

WIDTH = 2.0  # the ring
LINING = 1.0  # the window-coloured line inside it
RADIUS = 7.0  # a control's 4 px corner, 3 px out
MARGIN = 3  # how far the ring stands out of the control: the ring and its lining

_MOVING_KEYS = (Qt.Key.Key_Tab, Qt.Key.Key_Backtab, Qt.Key.Key_F6)
_CLICKS = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick, QEvent.Type.TouchBegin)
_AWAY = (Qt.FocusReason.ActiveWindowFocusReason, Qt.FocusReason.PopupFocusReason)
_PLACE = (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide)


class FocusRing(QWidget):
    """The ring of one window: a child on top of the others that lets every click through."""

    def __init__(self, window: QWidget):
        super().__init__(window)
        self.setObjectName("FocusRing")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        decorative(self)  # no control: a screen reader says where the focus is by itself
        self.hide()

    def paintEvent(self, _event) -> None:  # noqa: N802 - Qt API
        t = theme.current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box = QRectF(self.rect())
        half = WIDTH / 2
        painter.setPen(QPen(t.q("text"), WIDTH))
        painter.drawRoundedRect(box.adjusted(half, half, -half, -half), RADIUS, RADIUS)
        inset = WIDTH + LINING / 2
        inner = RADIUS - WIDTH
        painter.setPen(QPen(t.q("window"), LINING))
        painter.drawRoundedRect(box.adjusted(inset, inset, -inset, -inset), inner, inner)


class FocusRings(QObject):
    """Watches the application for the keyboard moving the focus, and rings the focus then."""

    def __init__(self, app: QApplication):
        super().__init__(app)
        self.on = False  # the keyboard moved the focus since the last click
        self.target: QWidget | None = None
        self._keying = False  # a key that moves the focus is being handled
        self._placing = QTimer(self, singleShot=True, interval=0, timeout=self.place)
        app.installEventFilter(self)

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        kind = event.type()
        if kind == QEvent.Type.KeyPress:
            if event.key() in _MOVING_KEYS and not self._keying:
                self._keying = True  # until the key is handled, the focus moves by keyboard
                QTimer.singleShot(0, self._key_handled)
        elif kind == QEvent.Type.FocusIn and isinstance(obj, QWidget):
            self._focused(obj, event.reason())
        elif kind == QEvent.Type.FocusOut and event.reason() in _AWAY:
            self._hide_all()  # another window, or a menu, has the keyboard now
        elif kind in _CLICKS:
            if self.on:
                self.on = False
                self._hide_all()
        elif kind in _PLACE and isinstance(obj, QWidget) and self._moves_target(obj):
            self._placing.start()
        return False

    def _focused(self, widget: QWidget, reason: Qt.FocusReason) -> None:
        """*widget* took the focus: by keyboard the ring shows, by mouse it goes away."""
        if self._keying or reason == Qt.FocusReason.ShortcutFocusReason:
            self.on = True
        elif reason == Qt.FocusReason.MouseFocusReason:
            self.on = False
        self.target = _ringed(widget)
        self.place()

    def _key_handled(self) -> None:
        self._keying = False

    def _moves_target(self, widget: QWidget) -> bool:
        target = self.target
        if target is None or not isValid(target):
            return False
        return widget is target or widget.isAncestorOf(target)

    def place(self) -> None:
        """Put the ring around the focus, or take it away when it has nothing to ring."""
        target = self.target
        if not (self.on and target is not None and isValid(target) and _ringable(target)):
            self._hide_all()
            return
        window = QWidget.window(target)  # pages keep their main window as .window
        rect = _visible_rect(target, window)
        if rect.isEmpty():
            self._hide_all()
            return
        ring = _ring_of(window) or FocusRing(window)
        self._hide_all(but=ring)
        # Out of the control by the margin, but inside the window: at its edge, the ring overlaps
        # the control instead of being cut off.
        ring.setGeometry(rect.adjusted(-MARGIN, -MARGIN, MARGIN, MARGIN) & window.rect())
        ring.raise_()
        ring.show()
        ring.update()

    def _hide_all(self, but: FocusRing | None = None) -> None:
        for window in QApplication.topLevelWidgets():
            ring = _ring_of(window)
            if ring is not None and ring is not but and ring.isVisible():
                ring.hide()


def _ring_of(window: QWidget) -> FocusRing | None:
    return window.findChild(FocusRing, "FocusRing", Qt.FindChildOption.FindDirectChildrenOnly)


def _ringed(widget: QWidget) -> QWidget:
    """The control to ring for *widget*: a spin box rather than the field inside it."""
    parent = widget.parentWidget()
    while parent is not None and parent.focusProxy() is widget:
        widget, parent = parent, parent.parentWidget()
    return widget


def _ringable(widget: QWidget) -> bool:
    """Shown in the active window and not a menu, nor in a pop-up (a menu, a list that drops
    down): those show where the keyboard is themselves."""
    if not widget.isVisible() or isinstance(widget, (QMenu, QMenuBar, FocusRing)):
        return False
    window = QWidget.window(widget)  # not widget.window: pages keep the main window there
    popup = window.windowType() in (Qt.WindowType.Popup, Qt.WindowType.ToolTip)
    return not popup and window.isActiveWindow() and not _behind_a_dialog(window)


def _behind_a_dialog(window: QWidget) -> bool:
    """A modal dialog is up and *window* is neither it nor one of its own windows."""
    modal = QApplication.activeModalWidget()
    while window is not None and window is not modal:
        window = window.parentWidget()
    return modal is not None and window is None


def _visible_rect(widget: QWidget, window: QWidget) -> QRect:
    """The part of *widget* its parents show (a scrolled pane shows part of what it holds), in
    the window's coordinates."""
    rect = QRect(widget.mapTo(window, QPoint(0, 0)), widget.size())
    parent = widget.parentWidget()
    while parent is not None and parent is not window:
        rect &= QRect(parent.mapTo(window, QPoint(0, 0)), parent.size())
        parent = parent.parentWidget()
    return rect


def install(app: QApplication) -> FocusRings:
    """Ring the focus in every window of *app* once the keyboard moves it."""
    rings = app.findChild(FocusRings)
    return rings if rings is not None else FocusRings(app)
