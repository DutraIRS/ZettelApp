"""The Lost Prince of the Archive: an optional adventure that teaches ZettelApp.

Ten chapters each point at one feature. The app notices when the reader has really used
it (a note created, a link written, the graph opened, a card reviewed…) by comparing a
snapshot of the vault or window taken when the chapter began with the state after each
change, so there is never an "I did it" button. Solving a chapter reveals the clue that
leads to the next one. Progress lives in settings: the adventure is offered once, when
the first vault is created, and can be resumed or restarted from the Help menu.

Text is translated when shown; the story is kept in short pieces for translators.
Illustrations are optional files in resources/quest (see docs/quest-images.md); without
them the card draws a tinted glyph.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QTabBar, QToolButton

from zettelapp import settings
from zettelapp.core.quest import CHAPTER_KEYS, CHAPTERS, FINALE, PROLOGUE, Chapter, example, lines
from zettelapp.core.starter import QUEST_TITLE
from zettelapp.i18n import _, n_
from zettelapp.ui import icons
from zettelapp.ui.quest_card import CardContent, QuestCard, Spotlight, Target

if TYPE_CHECKING:
    from zettelapp.ui.main_window import MainWindow

OFFER_DELAY_MS = 900

# Pages of the main window's stack, in navigation order.
NOTES_PAGE, GRAPH_PAGE, INSIGHTS_PAGE, REVIEW_PAGE = 0, 1, 2, 3

# --- the pages, which the core's chapters leave to the app ------------------------------


def _page(index: int) -> Callable[[MainWindow], bool]:
    return lambda w: w.pages.currentIndex() == index


# --- where to point -------------------------------------------------------------------------


def _in_note(inner: Callable[[MainWindow], Target | None]) -> Callable[[MainWindow], Target]:
    """Point at *inner* inside the open note, or at how to get there first."""

    def resolve(w: MainWindow) -> Target:
        if w.pages.currentIndex() != NOTES_PAGE:
            return w.nav.buttons[NOTES_PAGE]
        if w.editor.note is None:
            return w.list.view if w.list.model.rows else w.list.new_button
        return inner(w) or w.editor

    return resolve


def _nav(index: int) -> Callable[[MainWindow], Target]:
    return lambda w: w.nav.buttons[index]


def _suggestion_target(w: MainWindow) -> Target | None:
    from zettelapp.ui.side_panel import _SuggestionRow

    for row in w.side.findChildren(_SuggestionRow):
        for button in row.findChildren(QToolButton):
            if button.popupMode() == QToolButton.ToolButtonPopupMode.MenuButtonPopup:
                return button  # the first suggestion's Link button
    return w.side


def _mindmap_target(w: MainWindow) -> Target | None:
    tabs = w.editor.tabs
    if tabs.currentIndex() != 1:
        bar: QTabBar = tabs.tabBar()
        return bar, bar.tabRect(1)
    buttons = tabs.widget(1).findChildren(QToolButton)
    return buttons[0] if buttons else w.editor.mindmap  # Add idea comes first


def _review_target(w: MainWindow) -> Target:
    review = w.review
    if w.pages.currentIndex() != REVIEW_PAGE:
        return w.nav.buttons[REVIEW_PAGE]
    if review.stack.currentIndex() == 1:
        if review.show_button.isVisible():
            return review.show_button
        visible = [b for b in review.grade_buttons if b.isVisible()]
        return visible[2] if len(visible) > 2 else (visible[0] if visible else review)
    return review.due_count.parentWidget()  # the "Due today" card with Start review


# Where each chapter points, in the order of the core's CHAPTERS.
TARGETS: dict[str, Callable[[MainWindow], Target | None]] = {
    "journal": lambda w: w.list.new_button if w.pages.currentIndex() == NOTES_PAGE else _nav(0)(w),
    "thread": _in_note(lambda w: w.editor.body),
    "marks": _in_note(lambda w: w.editor.tags.input),
    "reason": _in_note(lambda w: w.editor.body),
    "whispers": _in_note(_suggestion_target),
    "map": _nav(GRAPH_PAGE),
    "plan": _in_note(_mindmap_target),
    "evidence": _in_note(lambda w: w.editor.body),
    "riddle": _review_target,
    "tower": _nav(INSIGHTS_PAGE),
}
PAGES = {"graph": GRAPH_PAGE, "insights": INSIGHTS_PAGE}


class Quest(QObject):
    """Runs the adventure: shows the card, watches the app and remembers progress."""

    def __init__(self, window: MainWindow):
        super().__init__(window)
        self.window = window
        self.card: QuestCard | None = None
        self.spotlight = Spotlight(window)
        self.spotlight.target_moved = self._target_moved
        self.chapter: Chapter | None = None  # the chapter being played, if any
        self.baseline: Any = None
        self._vault = None
        self.menu_action: QAction | None = None
        self.restart_action: QAction | None = None
        self.check_timer = QTimer(self, singleShot=True, interval=150, timeout=self.check)
        window.pages.currentChanged.connect(lambda *_args: self.check_timer.start())
        window.installEventFilter(self)

    # --- state ------------------------------------------------------------------------

    @staticmethod
    def state() -> str:
        return settings.get(settings.QUEST_STATE) or ""

    def _set_state(self, state: str) -> None:
        settings.put(settings.QUEST_STATE, state)
        if self.menu_action is not None:
            self._update_menu()

    @staticmethod
    def clues() -> list[str]:
        return [k for k in settings.get_list(settings.QUEST_CLUES) if k in CHAPTER_KEYS]

    def current_index(self) -> int:
        key = settings.get(settings.QUEST_CHAPTER) or ""
        return CHAPTER_KEYS.index(key) if key in CHAPTER_KEYS else 0

    def _progress(self, current: int) -> list[str]:
        """A state per chapter for the dots; *current* is the chapter being played."""
        found = set(self.clues())
        return [
            "found"
            if key in found
            else "current"
            if i == current
            else "skipped"
            if i < current
            else "todo"
            for i, key in enumerate(CHAPTER_KEYS)
        ]

    # --- entry points ------------------------------------------------------------------

    def start_up(self) -> None:
        """Offer the adventure once, on the first launch whose quest state is still empty
        (an upgraded user gets it too), or bring back one that was in progress."""
        if not self.state():
            QTimer.singleShot(OFFER_DELAY_MS, self.offer)
        elif self.state() == "active":
            QTimer.singleShot(OFFER_DELAY_MS, self.resume)

    def attach(self, vault) -> None:
        """Watch *vault* (called whenever a vault is opened)."""
        self._vault = vault
        vault.listeners.append(lambda _kind: self.check_timer.start())
        if self.chapter is not None:
            self._begin(CHAPTER_KEYS.index(self.chapter.key))

    def offer(self) -> None:
        """The prologue, with "Begin the adventure" and "Not now"."""
        self._leave_chapter()
        self._show(
            CardContent(
                image="prologue.png",
                glyph="flag",
                kicker=_("An optional adventure · about 10 minutes"),
                title=_(QUEST_TITLE),
                story=lines(PROLOGUE),
                primary=(_("Begin the adventure"), self.begin),
                secondary=(_("Not now"), self.decline),
            ),
            on_close=self.decline,
        )

    def begin(self) -> None:
        settings.put(settings.QUEST_CLUES, [])
        settings.put(settings.QUEST_CHAPTER, CHAPTER_KEYS[0])
        self._set_state("active")
        self._begin(0)

    def resume(self) -> None:
        if self.window.vault is None:
            return
        self._set_state("active")
        self._begin(self.current_index())

    def decline(self) -> None:
        if not self.state():
            self._set_state("declined")
        self.hide()
        self._status(_("You can start the adventure any time from Help ▸ {title}."))

    def pause(self) -> None:
        """✕ on a chapter: hide the card and keep the progress."""
        self._set_state("paused")
        self.hide()
        self._status(_("The adventure is paused. Resume it any time from Help ▸ {title}."))

    def skip(self) -> None:
        """Move on to the next chapter without solving this one."""
        if self.chapter is not None:
            self._advance(CHAPTER_KEYS.index(self.chapter.key), solved=False)

    def play_from_menu(self) -> None:
        if self.state() in ("active", "paused"):
            self.resume()
        else:
            self.offer()

    def restart(self) -> None:
        settings.put(settings.QUEST_CLUES, [])
        settings.put(settings.QUEST_CHAPTER, CHAPTER_KEYS[0])
        self.offer()

    def hide(self) -> None:
        self._leave_chapter()
        if self.card is not None:
            self.card.hide()

    def is_visible(self) -> bool:
        return self.card is not None and self.card.isVisible()

    # --- chapters ------------------------------------------------------------------------

    def _begin(self, index: int) -> None:
        chapter = CHAPTERS[index]
        self.chapter = chapter
        self.baseline = self._probe(chapter)
        self._show_chapter(index)
        self.spotlight.point_at(lambda: self._target(chapter))
        self.check_timer.start()  # it may be solved already (an eager reader)

    def _show_chapter(self, index: int) -> None:
        chapter = CHAPTERS[index]
        self._show(
            CardContent(
                image=f"{chapter.key}.png",
                glyph=chapter.glyph,
                kicker=_("Chapter {n} of {total}").format(n=index + 1, total=len(CHAPTERS)),
                title=_(chapter.title),
                story=lines(chapter.story),
                task=_(chapter.task).format(example=example(chapter.key)),
                hint=_(chapter.hint),
                hint_label=_("Need a hint?"),
                progress=self._progress(index),
                secondary=(_("Skip this step"), self.skip),
            ),
            on_close=self.pause,
        )

    def _leave_chapter(self) -> None:
        self.chapter = None
        self.baseline = None
        self.spotlight.stop()

    def _probe(self, chapter: Chapter) -> Any:
        if self.window.vault is None:
            return None
        try:
            if chapter.probe is None:
                return _page(PAGES[chapter.page])(self.window)
            return chapter.probe(self.window.vault)
        except Exception:  # noqa: BLE001 - the adventure must never break the app
            return None

    def check(self) -> None:
        """Has the reader done what the current chapter asks?"""
        chapter = self.chapter
        if chapter is None or not self.is_visible():
            return
        now = self._probe(chapter)
        if self.baseline is None:
            self.baseline = now
            return
        try:
            solved = now is not None and chapter.solved(self.baseline, now)
        except Exception:  # noqa: BLE001 - the adventure must never break the app
            solved = False
        if solved:
            self._advance(CHAPTER_KEYS.index(chapter.key), solved=True)

    def _advance(self, index: int, solved: bool) -> None:
        chapter = CHAPTERS[index]
        self._leave_chapter()
        if solved:
            settings.put(settings.QUEST_CLUES, [*self.clues(), chapter.key])
        if index + 1 >= len(CHAPTERS):
            self._set_state("finished")
            self._finale()
            return
        nxt = index + 1
        settings.put(settings.QUEST_CHAPTER, CHAPTER_KEYS[nxt])
        if not solved:
            self._begin(nxt)
            return
        # The clue: the next chapter's snapshot is taken now, so what the reader does
        # while reading counts.
        upcoming = CHAPTERS[nxt]
        baseline = self._probe(upcoming)
        self._show(
            CardContent(
                image=f"{chapter.key}.png",
                glyph="star",
                kicker=_("Chapter {n} of {total}").format(n=index + 1, total=len(CHAPTERS)),
                title=_("Clue found!"),
                story=lines(chapter.clue),
                progress=self._progress(index),
                primary=(_("Follow the clue"), lambda: self._continue(nxt, baseline)),
            ),
            on_close=self.pause,
        )

    def _continue(self, index: int, baseline: Any) -> None:
        self._begin(index)
        if baseline is not None:
            self.baseline = baseline
            self.check()

    def _finale(self) -> None:
        found = len(self.clues())
        self._show(
            CardContent(
                image="finale.png",
                glyph="heart",
                kicker=n_(
                    "You found {n} clue of {total}", "You found {n} clues of {total}", found
                ).format(n=found, total=len(CHAPTERS)),
                title=_("The prince is free!"),
                story=lines(FINALE),
                progress=self._progress(len(CHAPTERS)),
                primary=(_("The end"), self.hide),
            ),
            on_close=self.hide,
        )

    # --- the card --------------------------------------------------------------------------

    def _show(self, content: CardContent, on_close: Callable[[], None]) -> None:
        if self.card is None:
            self.card = QuestCard(self.window, lambda: self._on_close(), _("Close"))
        self._close_action = on_close
        self.card.set_content(content)
        self.card.show()
        self.card.reposition(self.spotlight.rect_now)

    def _on_close(self) -> None:
        self._close_action()

    def _target(self, chapter: Chapter) -> Target | None:
        try:
            return TARGETS[chapter.key](self.window)
        except Exception:  # noqa: BLE001
            return None

    def _target_moved(self, rect) -> None:
        if self.is_visible():
            self.card.reposition(rect)

    def _status(self, text: str) -> None:
        self.window.statusBar().showMessage(text.format(title=_(QUEST_TITLE)), 10000)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.window and event.type() == QEvent.Type.Resize:
            self.spotlight.setGeometry(self.window.rect())
            if self.is_visible():
                self.card.reposition()
        return False

    # --- menu ----------------------------------------------------------------------------------

    def add_menu_actions(self, menu: QMenu) -> None:
        """Help ▸ <the adventure> (begin or resume) and Restart the Adventure."""
        title = _(QUEST_TITLE).replace("&", "&&")
        self.menu_action = QAction(icons.icon("flag"), title, menu)
        self.menu_action.triggered.connect(lambda *_args: self.play_from_menu())
        self.restart_action = QAction(_("Restart the Adventure"), menu)
        self.restart_action.triggered.connect(lambda *_args: self.restart())
        menu.addAction(self.menu_action)
        menu.addAction(self.restart_action)
        menu.aboutToShow.connect(self._update_menu)
        self._update_menu()

    def _update_menu(self) -> None:
        playing = self.state() in ("active", "paused")
        self.menu_action.setStatusTip(
            _("Resume the adventure where you left it")
            if playing
            else _("A short adventure through ZettelApp's features")
        )
        self.restart_action.setEnabled(playing or self.state() == "finished")
