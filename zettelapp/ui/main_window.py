"""The main window: navigation, menus, vault lifecycle and wiring between pages."""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import replace
from datetime import date
from pathlib import Path

from PySide6.QtCore import QByteArray, QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAccessible, QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from zettelapp import (
    APP_NAME,
    platforms,
    settings,
)
from zettelapp.core.graph import subgraph
from zettelapp.core.security import (
    is_valid_note_id,
    local_file_path,
    safe_filename,
)
from zettelapp.core.starter import HUB as STARTER_HUB
from zettelapp.core.starter import create_starter_notes
from zettelapp.core.storage import Vault, VaultError
from zettelapp.core.suggest import FEATURES, NoteData
from zettelapp.i18n import _, n_
from zettelapp.paths import (
    backups_dir,
    default_vault_dir,
    documents_dir,
    local_data_dir,
)
from zettelapp.ui import icons, theme, title_bar
from zettelapp.ui.activity_page import ActivityPage
from zettelapp.ui.ask_page import AskPage
from zettelapp.ui.dialogs import (
    LinkPickerDialog,
    TagOntologyDialog,
)
from zettelapp.ui.editor import NoteEditor
from zettelapp.ui.graph_page import GraphPage
from zettelapp.ui.insights import InsightsPage
from zettelapp.ui.note_list import NoteListPanel
from zettelapp.ui.panel_sash import FoldingPage
from zettelapp.ui.quest import Quest
from zettelapp.ui.review_page import ReviewPage
from zettelapp.ui.settings_dialog import OptionsDialog
from zettelapp.ui.side_panel import SidePanel
from zettelapp.ui.widgets import (
    InfoBar,
    Splitter,
    StatusBar,
    label,
    link_button,
    plain,
    read_as,
    run_dialog,
)
from zettelapp.ui.wifi_sync import WifiSync
from zettelapp.ui.window import NAV
from zettelapp.ui.window.alarms import AlarmsMixin
from zettelapp.ui.window.mcp import McpSwitchMixin
from zettelapp.ui.window.menus import MenusMixin
from zettelapp.ui.window.semantic import SemanticMixin
from zettelapp.ui.window.transfer import TransferMixin
from zettelapp.ui.window.updates import UpdatesMixin
from zettelapp.ui.workers import SemanticService, SuggestionService

log = logging.getLogger(__name__)


class NavRail(QWidget):
    def __init__(self, on_change, on_settings, on_donate):
        super().__init__()
        self.setObjectName("NavRail")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFixedWidth(76)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 10, 6, 10)
        layout.setSpacing(4)
        self.group = QButtonGroup(self)
        self.buttons: list[QToolButton] = []
        for i, (glyph, text) in enumerate(NAV):
            b = self._button(glyph, _(text))
            b.setCheckable(True)
            read_as(b, QAccessible.Role.PageTab)  # one of the pages, not a check box
            b.setToolTip(f"{_(text)} (Ctrl+{i + 1})")
            self.group.addButton(b, i)
            self.buttons.append(b)
            layout.addWidget(b)
        layout.addStretch(1)
        donate = self._button("heart", _("Donate"))
        donate.setIcon(icons.icon("heart", theme.current().categorical[4], size=22))
        donate.setToolTip(_("ZettelApp is free. Donate on Ko-fi to support it"))
        donate.clicked.connect(on_donate)
        layout.addWidget(donate)
        settings_button = self._button("settings", _("Options"))
        settings_button.setToolTip(_("Options (Ctrl+,)"))
        settings_button.clicked.connect(on_settings)
        layout.addWidget(settings_button)
        self.group.idClicked.connect(on_change)

    def _button(self, glyph: str, text: str) -> QToolButton:
        b = QToolButton()
        b.setObjectName("NavButton")
        b.setIcon(icons.icon(glyph, size=22))
        b.setIconSize(QSize(22, 22))
        b.setText(text)
        b.setAccessibleName(text)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        b.setFixedSize(64, 58)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        return b

    def select(self, index: int) -> None:
        self.buttons[index].setChecked(True)


FIRST_SIZE = QSize(1440, 900)
FRAME_ROOM = QSize(40, 60)  # left for the desktop's title bar and borders


def _takes_tab(widget: QWidget) -> bool:
    """Whether Tab could put the focus on *widget*: shown, enabled and taking keyboard focus."""
    return (
        widget.isVisible()
        and widget.isEnabled()
        and bool(widget.focusPolicy().value & Qt.FocusPolicy.TabFocus.value)
        and widget.focusProxy() is None
    )


def first_window_size(available: QSize, minimum: QSize) -> QSize:
    """The window's size on its first start: the usual size, shrunk to fit the screen's free
    area (not every desktop pulls a window back on screen, Xfce doesn't), never below the
    minimum."""
    return FIRST_SIZE.boundedTo(available - FRAME_ROOM).expandedTo(minimum)


class MainWindow(
    MenusMixin,
    AlarmsMixin,
    TransferMixin,
    SemanticMixin,
    UpdatesMixin,
    McpSwitchMixin,
    QMainWindow,
):
    desktopThemeChanged = Signal()  # the system's theme changed, its accent colour perhaps

    def __init__(self):
        super().__init__()
        self.vault: Vault | None = None
        self._data_version: int | None = None
        self.setWindowTitle(APP_NAME)
        # No minimum of its own: the pages' (each folds or reflows to fit half a screen).
        self.setStatusBar(StatusBar(self))  # announced, and as long as the system's own
        self.suggestions = SuggestionService(self)
        self.suggestions.ready.connect(self._suggestions_ready)
        self.suggestions.failed.connect(lambda msg: log.warning("Suggestions failed: %s", msg))
        self._configure_suggestions()

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.nav = NavRail(self.choose_page, lambda: self.open_options(), self.donate)
        root.addWidget(self.nav)
        right = QWidget()
        right.setObjectName("Page")
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        self.info = InfoBar()
        info_holder = QHBoxLayout()
        info_holder.setContentsMargins(12, 8, 12, 0)
        info_holder.addWidget(self.info)
        right_layout.addLayout(info_holder)
        self.pages = QStackedWidget()
        right_layout.addWidget(self.pages, 1)
        root.addWidget(right, 1)
        self.setCentralWidget(central)

        self.list = NoteListPanel()
        self.editor = NoteEditor(self)
        self.side = SidePanel()
        self.splitter = Splitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.list)
        self.splitter.addWidget(self.editor)
        self.splitter.addWidget(self.side)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([280, 760, 260])  # room for the editor toolbar on one line
        self.splitter.setChildrenCollapsible(False)
        self.list.setMinimumWidth(240)
        self.side.setMinimumWidth(240)
        self.graph = GraphPage(self)
        self.insights = InsightsPage(self)
        self.review = ReviewPage(self)
        self.ask = AskPage(self)
        self.activity = ActivityPage(self)
        notes_page = self.notes_page = FoldingPage(
            self.editor,
            [("links", self.side), ("list", self.list)],
            lambda key, shown: self.toggle_panel(key, shown, auto=True),
        )
        notes_layout = QVBoxLayout(notes_page)
        notes_layout.setContentsMargins(0, 0, 0, 0)
        notes_layout.addWidget(self.splitter)
        for page in (notes_page, self.graph, self.insights, self.review, self.ask, self.activity):
            self.pages.addWidget(page)
        self._build_folds(notes_page)

        self.suggest_timer = QTimer(
            self, singleShot=True, interval=900, timeout=self.request_suggestions
        )
        self.refresh_timer = QTimer(
            self, singleShot=True, interval=400, timeout=self._refresh_after_save
        )
        # The status bar's counts and the notes [[ offers follow every change, however it was
        # made (a [[link]] typed, a suggestion accepted), once a burst of them is over.
        self.counts_timer = QTimer(self, singleShot=True, interval=300, timeout=self._vault_settled)
        self.semantic = SemanticService(local_data_dir() / "Search", self)
        # Index once editing has paused, not on every autosave.
        self.semantic_timer = QTimer(
            self, singleShot=True, interval=10_000, timeout=self._sync_semantic_index
        )
        self.watch_timer = QTimer(self, interval=3000, timeout=self._check_external_changes)
        self.watch_timer.start()
        self.alarm_timer = QTimer(self, interval=20000, timeout=self.check_alarms)
        self.alarm_timer.start()
        self._tray = None
        self._tray_note: str | None = None
        self._notifier = None
        self._wire()
        self.quest = Quest(self)
        self.title_bar: title_bar.TitleBar | None = None  # Windows: the window's own top row
        self._frame: title_bar.WindowFrame | None = None
        self.wifi = WifiSync(self)
        self._build_menus()
        for keys, step in (("F6", 1), ("Shift+F6", -1)):  # between the panes, as in Windows apps
            action = QAction(self)
            action.setShortcut(QKeySequence(keys))
            action.triggered.connect(lambda _checked=False, s=step: self.cycle_panes(s))
            self.addAction(action)
        self.status_vault = label("", "caption")
        self.status_counts = label("", "caption")
        self.activity_badge = link_button("", self.show_changes_to_approve)
        self.activity_badge.hide()
        self.statusBar().addPermanentWidget(self.activity_badge)
        self.statusBar().addPermanentWidget(self._build_mcp_switch())
        self.statusBar().addPermanentWidget(self.status_counts)
        self.statusBar().addPermanentWidget(self.status_vault)
        self.status_wifi = label("", "caption")
        self.statusBar().addPermanentWidget(self.status_wifi)
        self._restore_window()
        self.show_page(0)

    # --- wiring -----------------------------------------------------------

    def _wire(self) -> None:
        self.list.ontologyRequested.connect(self.open_tag_ontology)
        self.list.semanticRequested.connect(self._semantic_search)
        self.semantic.scored.connect(self.list.set_semantic_scores)
        self.semantic.indexing.connect(self._semantic_indexing)
        self.semantic.downloaded.connect(self._semantic_downloaded)
        self.semantic.failed.connect(self._semantic_failed)
        self.list.noteSelected.connect(self.open_note)
        self.list.newNoteRequested.connect(self.new_note)
        self.list.linkToCurrent.connect(lambda dst, t: self._add_manual_link(dst, t))
        self.list.showInGraph.connect(self.show_local_graph)
        self.list.exportFrom.connect(
            lambda note_id: (self.open_note(note_id), self.export_dialog("subgraph"))
        )
        self.list.trashRequested.connect(self.trash_notes)
        self.list.restoreRequested.connect(self.restore_notes)
        self.list.purgeRequested.connect(self.purge_notes)
        self.list.duplicateRequested.connect(self.duplicate_notes)
        self.list.emptyTrashRequested.connect(self.empty_trash)
        self.editor.saved.connect(lambda _id: self.refresh_timer.start())
        self.editor.saved.connect(lambda _id: self.wifi.note_saved())
        self.editor.contentChanged.connect(self.suggest_timer.start)
        self.editor.openNote.connect(self.open_note)
        self.editor.newNoteRequested.connect(self.new_note)
        self.editor.linkNoteRequested.connect(self.link_note_inline)
        self.editor.mindmapLinkRequested.connect(self._mindmap_link)
        self.editor.statusMessage.connect(lambda m: self.statusBar().showMessage(m, 6000))
        self.side.openNote.connect(self.open_note)
        self.side.acceptSuggestion.connect(self.accept_suggestion)
        self.side.rejectSuggestion.connect(self.reject_suggestion)
        self.side.addLinkRequested.connect(self.add_link_dialog)
        self.side.removeLink.connect(self._remove_link)
        self.side.changeLinkType.connect(self._change_link_type)
        self.side.reverseLink.connect(self._reverse_link)
        self.graph.openNote.connect(self.open_note)
        self.graph.nodeMenuRequested.connect(self._graph_menu)
        self.graph.exportRequested.connect(lambda ids: self.export_dialog("all", preset=ids))
        self.graph.quizRequested.connect(self.quiz_notes)
        self.graph.status.connect(lambda m: self.statusBar().showMessage(m, 5000))
        self.insights.openNote.connect(self.open_note)
        self.review.openNote.connect(self.open_note)
        self.review.status.connect(lambda m: self.statusBar().showMessage(m, 8000))
        self.ask.openNote.connect(self.open_note)
        self.ask.configureRequested.connect(lambda: self.open_options("AI assistant"))
        self.ask.status.connect(lambda m: self.statusBar().showMessage(m, 8000))

    # --- folding the note list and the links panel ---------------------------

    def _build_folds(self, page: QWidget) -> None:
        """A sash and a tab on the editor's edges fold the note list and the links panel away."""
        from zettelapp.ui.panel_sash import CollapseButton, PanelFold, PanelSash

        self.folds: dict[str, tuple[PanelFold, PanelSash, CollapseButton]] = {}
        tips = {
            "list": (
                _("Hide the note list (Ctrl+Shift+L), or drag to resize it"),
                _("Show the note list (Ctrl+Shift+L)"),
            ),
            "links": (
                _("Hide the links panel (Ctrl+Shift+K), or drag to resize it"),
                _("Show the links panel (Ctrl+Shift+K)"),
            ),
        }
        for key, panel in (("list", self.list), ("links", self.side)):
            fold = PanelFold(self.splitter, panel, self.editor)
            sash = PanelSash(fold, lambda k=key: self.toggle_panel(k), page)
            tab = CollapseButton(fold, sash, tips[key], page)
            tab.clicked.connect(lambda _checked=False, k=key: self.toggle_panel(k))
            self.folds[key] = (fold, sash, tab)

    _FOLD_SETTINGS = {"list": settings.NOTE_LIST_HIDDEN, "links": settings.LINKS_PANEL_HIDDEN}

    def toggle_panel(self, key: str, shown: bool | None = None, auto: bool = False) -> None:
        """Fold the note list ("list") or the links panel ("links") away, or bring it back;
        *auto*: for want of room (or with room again), which is not remembered."""
        fold, sash, tab = self.folds[key]
        shown = not fold.shown() if shown is None else shown
        fold.panel.setVisible(shown)
        if not auto:
            settings.put(self._FOLD_SETTINGS[key], not shown)
            self.notes_page.forget(key)
        action = self.fold_actions.get(key) if hasattr(self, "fold_actions") else None
        if action is not None and action.isChecked() != shown:
            action.setChecked(shown)
        sash.place()
        tab.refresh()

    def panes(self) -> list[QWidget]:
        """What F6 moves between, in the order they show: the page buttons, then the note list,
        the note and the links panel on the Notes page, or the page itself on the others."""
        page = self.pages.currentWidget()
        inside = (self.list, self.editor, self.side) if page is self.notes_page else (page,)
        return [pane for pane in (self.nav, *inside) if pane.isVisible()]

    def cycle_panes(self, step: int) -> None:
        """F6 (step 1) or Shift+F6 (-1): on to the next pane or back to the previous one, where
        the focus last was in it. A folded pane is passed over."""
        panes = self.panes()
        focus = QApplication.focusWidget()
        here = next(
            (i for i, pane in enumerate(panes) if focus is pane or pane.isAncestorOf(focus)),
            None,
        )
        if here is None:  # the focus is in none of them: F6 starts at the first, Shift+F6 the last
            here = -1 if step > 0 else 0
        for k in range(1, len(panes) + 1):
            target = self._focus_in(panes[(here + step * k) % len(panes)])
            if target is not None:
                target.setFocus(Qt.FocusReason.ShortcutFocusReason)
                return

    def _focus_in(self, pane: QWidget) -> QWidget | None:
        """Where the focus goes in *pane*: where it last was (Qt keeps that), else the current
        page's button, the list of notes or the note's text, else the pane's first control."""
        first_choice = {
            self.nav: self.nav.group.checkedButton(),
            self.list: self.list.view,
            self.editor: self.editor.body,
        }
        for candidate in (pane.focusWidget(), first_choice.get(pane)):
            if candidate is not None and pane.isAncestorOf(candidate) and _takes_tab(candidate):
                return candidate
        widget = pane
        for _unused in range(5000):  # the focus chain is a ring through the whole window
            widget = widget.nextInFocusChain()
            if widget is None or widget is pane:
                return None
            holder = isinstance(widget, QScrollArea)  # only holds the controls that follow
            if pane.isAncestorOf(widget) and _takes_tab(widget) and not holder:
                return widget
        return None

    def _toggle_full_screen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    # --- pages ----------------------------------------------------------------

    def show_page(self, index: int) -> None:
        if index != 0:
            self.editor.flush()
        self.nav.select(index)
        self.pages.setCurrentIndex(index)
        self.graph.set_focus_note(self.current_note_id())

    def choose_page(self, index: int) -> None:
        """A page the user picked (the rail, Ctrl+1 to 6): asking for Notes also brings a folded
        note list back, as there is nothing else to see there."""
        self.show_page(index)
        if index == 0 and not self.folds["list"][0].shown():
            self.toggle_panel("list", True)

    def show_local_graph(self, note_id: str | None) -> None:
        self.show_page(1)
        self.graph.show_local(note_id)

    def quiz_current(self) -> None:
        note_id = self.current_note_id()
        if note_id is None:
            return
        self.editor.flush()
        self.quiz_notes(subgraph([note_id], self.vault.all_links(), 2))

    def quiz_notes(self, ids: set[str]) -> None:
        """A quiz on *ids* (a note's neighbourhood, a group of the graph) on the Review page."""
        self.show_page(3)
        self.review.quiz_notes(ids)

    def ask_about_current(self) -> None:
        self.editor.flush()
        self.show_page(4)
        self.ask.focus_with_scope("subgraph" if self.current_note_id() else "all")

    # --- vault lifecycle ---------------------------------------------------

    def open_vault(self, folder: str | Path) -> bool:
        try:
            vault = Vault.open(folder)
        except (VaultError, OSError) as exc:
            log.exception("Could not open vault")
            QMessageBox.critical(self, _("Could not open vault"), f"{folder}\n\n{exc}")
            return False
        except Exception as exc:
            log.exception("Unexpected error opening vault")
            QMessageBox.critical(self, _("Could not open vault"), f"{folder}\n\n{exc}")
            return False
        self.close_vault()
        self.vault = vault
        vault.listeners.append(self._vault_changed)
        self.semantic_timer.start()
        self.quest.attach(vault)
        self.wifi.attach(vault)
        self._data_version = self._read_data_version()
        self._maybe_backup()
        try:
            vault.prune_history()
        except sqlite3.Error:
            log.exception("Could not thin the change history")
        settings.put(settings.LAST_VAULT, str(vault.folder))
        recent = [str(vault.folder)] + [
            p for p in settings.get_list(settings.RECENT_VAULTS) if p != str(vault.folder)
        ]
        settings.put(settings.RECENT_VAULTS, recent[:8])
        self._rebuild_recent()
        self.setWindowTitle(f"{vault.name} - {APP_NAME}")
        self.status_vault.setText(str(vault.folder))
        self._use_link_types()
        self.list.set_vault(vault)
        self.suggestions.invalidate()
        self.graph.invalidate()
        self._vault_settled()
        if self.pages.currentWidget() is self.review:
            self.review.refresh()  # an empty vault opens no note, so this page stays up
        first = self.list.model.rows[0]["id"] if self.list.model.rows else None
        self.open_note(first) if first else self.editor.load(None)
        QTimer.singleShot(1500, self.check_alarms)
        self.update_activity_badge()
        return True

    def close_vault(self) -> None:
        if self.vault is None:
            return
        self.wifi.detach()
        self.editor.flush()
        self._discard_empty_note()
        self.editor.load(None)
        self.semantic_timer.stop()
        self.semantic.cancel_sync()
        self.list.set_vault(None)
        self.review.reset()
        self.info.hide()  # its Undo is for this vault's notes
        self.vault.close()
        self.vault = None

    def _rebuild_recent(self) -> None:
        self.recent_menu.clear()
        for path in settings.get_list(settings.RECENT_VAULTS):
            self.recent_menu.addAction(path, lambda p=path: self.open_vault(p))
        self.recent_menu.setEnabled(not self.recent_menu.isEmpty())

    def open_vault_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, _("Open vault"), str(documents_dir()))
        if not folder:
            return
        if (
            not Vault.is_vault(folder)
            and QMessageBox.question(
                self,
                _("Create vault"),
                _("{folder} is not a ZettelApp vault yet. Create a new vault there?").format(
                    folder=folder
                ),
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self._open_vault_with_onboarding(folder)

    def new_vault_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, _("Choose or create an empty folder for the new vault"), str(documents_dir())
        )
        if folder:
            self._open_vault_with_onboarding(folder)

    def sync_folder_dialog(self) -> None:
        """One sync round with the note logs kept in a folder the user syncs (a cloud
        folder, a network drive, a USB stick): export what changed here, bring in what
        changed on the other devices that sync through the same folder."""
        if self.vault is None:
            return
        folder = self.choose_sync_folder()
        if folder is not None:
            self.sync_with_folder(folder)

    def choose_sync_folder(self, over: QWidget | None = None) -> Path | None:
        """Asks for the synced folder, starting at the one chosen last time, and remembers it
        (Options ▸ Sync shows it and syncs with it). *over* is the dialog that asks."""
        start = settings.get(settings.SYNC_FOLDER, "") or str(documents_dir())
        folder = QFileDialog.getExistingDirectory(
            over or self, _("Choose the folder your devices keep synchronised"), start
        )
        if not folder:
            return None
        settings.put(settings.SYNC_FOLDER, folder)
        return Path(folder)

    def sync_with_folder(self, folder: Path) -> None:
        if self.vault is None:
            return
        from zettelapp.core.sync import sync_folder

        self.editor.flush()  # the round must weigh what was typed, not overwrite it later
        result = sync_folder(self.vault, folder, pictures=True)
        self.vault_changed_elsewhere()
        message = _(
            "Synced: {exported} notes sent, {imported} notes brought in "
            "({peers} other devices seen)."
        ).format(**result)
        if result["conflicts"]:
            message += " " + n_(
                "{n} replaced an edit made here: see Activity ▸ Conflicts.",
                "{n} replaced edits made here: see Activity ▸ Conflicts.",
                result["conflicts"],
            ).format(n=result["conflicts"])
        self.statusBar().showMessage(message, 10000)

    def open_default_vault(self) -> None:
        last = settings.get(settings.LAST_VAULT, "")
        if last and Vault.is_vault(last) and self.open_vault(last):
            self.quest.start_up()
            return
        self._open_vault_with_onboarding(default_vault_dir())

    def _open_vault_with_onboarding(self, folder: str | Path) -> bool:
        fresh = not Vault.is_vault(folder)
        if not self.open_vault(folder):
            return False
        if fresh:
            self._create_welcome_notes()
        self.quest.start_up()
        return True

    def _create_welcome_notes(self) -> None:
        """Fill a new vault with the starter notes (in the interface language) and open the hub."""
        ids = create_starter_notes(self.vault)
        self.list.refresh()
        self.list.refresh_tags()
        self._vault_settled()
        self.open_note(ids[STARTER_HUB])

    def _maybe_backup(self) -> None:
        if not settings.get(settings.BACKUP_ENABLED):
            return
        dest = self._backup_folder()
        if Vault.last_backup_date(dest) != date.today():
            try:
                self.vault.backup(dest, settings.get(settings.BACKUP_KEEP))
            except OSError:
                log.exception("Automatic backup failed")

    def _backup_folder(self) -> Path:
        return backups_dir() / f"{safe_filename(self.vault.name)}-{self.vault.vault_id[:8]}"

    def backup_now(self) -> None:
        if self.vault is None:
            return
        self.editor.flush()
        try:
            path = self.vault.backup(self._backup_folder(), settings.get(settings.BACKUP_KEEP))
        except OSError as exc:
            QMessageBox.warning(self, _("Backup"), str(exc))
            return
        self.notify_file(path, _("Backup saved"))

    def _read_data_version(self) -> int | None:
        try:
            return (
                self.vault.conn.execute("PRAGMA data_version").fetchone()[0] if self.vault else None
            )
        except Exception:  # noqa: BLE001
            return None

    def _check_external_changes(self) -> None:
        """Refresh when another process (e.g. the MCP server) changed the vault."""
        version = self._read_data_version()
        if version is None or version == self._data_version:
            return
        self.vault_changed_elsewhere()

    def vault_changed_elsewhere(self) -> None:
        """Show a change made outside the editor (an MCP client, an approval, an undo, a
        sync round): the lists, the graph, the counts, the open note and the Activity page."""
        self._data_version = self._read_data_version()
        self.semantic_timer.start()
        self.list.refresh()
        self.list.refresh_tags()
        self.suggestions.invalidate()
        self.suggest_timer.start()  # asks again: an answer on its way was just dropped
        self.graph.invalidate()
        self._use_link_types()
        self._vault_settled()
        note_id = self.current_note_id()
        if note_id and not self.editor._dirty:
            note = self.vault.get_note(note_id)
            if note and note.modified != self.editor.note.modified:
                self.editor.load(note)
        self._refresh_side()
        if self.pages.currentWidget() is self.activity:
            self.activity.refresh()
        self.update_activity_badge()

    def update_activity_badge(self) -> None:
        """The status bar says how many changes AI agents left for approval."""
        n = self.vault.pending_count() if self.vault else 0
        self.activity_badge.setText(
            n_("{n} change to approve", "{n} changes to approve", n).format(n=n)
        )
        self.activity_badge.setVisible(n > 0)

    def show_changes_to_approve(self) -> None:
        self.choose_page(self.pages.indexOf(self.activity))
        self.activity.tabs.setCurrentIndex(0)

    # --- notes ------------------------------------------------------------

    def note_renderer(self):
        from zettelapp.core.render import NoteRenderer
        from zettelapp.ui.preview import math_href

        vault = self.vault

        def title_of(note_id: str) -> str:
            note = vault.get_note(note_id)
            return note.display_title if note else note_id

        return NoteRenderer(
            vault.resolve_title,
            title_of,
            link_types=vault.link_type_map(),
            allow_file_links=True,
            task_links=True,
            math_href=math_href,
        )

    def reading_renderer(self):
        """A renderer for notes shown outside the editor (answers, review cards): links to notes
        that don't exist stay plain text, since nothing there can create them."""
        from zettelapp.core.render import NoteRenderer
        from zettelapp.ui.preview import math_href

        vault = self.vault
        titles = vault.titles()
        return NoteRenderer(
            vault.resolve_title,
            lambda i: titles.get(i) or _("Untitled"),
            link_types=vault.link_type_map(),
            allow_new_note_links=False,
            math_href=math_href,
        )

    def reveal_file(self, path: str) -> None:
        """Show a linked file in the file manager, selected. The file is never opened or run."""
        local = local_file_path(path)  # network paths are refused before any disk access
        if local is None:
            return
        target = Path(local)
        if target.exists():
            platforms.current().reveal(target)
        elif target.parent.is_dir():
            platforms.current().reveal(target.parent)
            self.statusBar().showMessage(
                _("{name} is no longer in that folder.").format(name=target.name), 6000
            )
        else:
            self.statusBar().showMessage(_("File not found: {path}").format(path=local), 6000)

    def current_note_id(self) -> str | None:
        return self.editor.note.id if self.editor.note else None

    def new_note(self, title: str = "") -> None:
        if self.vault is None:
            return
        self.editor.flush()
        self._discard_empty_note()
        if self.list.trash_mode:
            self.list.trash_button.setChecked(False)
            self.list.toggle_trash()
        note = self.vault.create_note(title=title if isinstance(title, str) else "")
        self.list.search.clear()
        self.list.refresh()
        self.show_page(0)
        self.open_note(note.id)
        self.editor.title.setFocus() if not note.title else self.editor.body.setFocus()

    def _discard_empty_note(self) -> bool:
        """The open note is being left: one still empty (a New note nothing was written in)
        is deleted rather than left in the list as Untitled."""
        note_id = self.current_note_id()
        return bool(self.vault and note_id and self.vault.discard_if_empty(note_id))

    def open_note(self, note_id: str) -> None:
        if self.vault is None or not is_valid_note_id(note_id):
            return
        self.editor.flush()  # first: finishing a rename may rewrite the note about to be read
        if self.current_note_id() != note_id and self._discard_empty_note():
            self.list.refresh()
        note = self.vault.get_note(note_id)
        if note is None:
            self.statusBar().showMessage(_("That note no longer exists."), 5000)
            return
        if self.pages.currentIndex() != 0:
            self.show_page(0)
        if note.deleted and not self.list.trash_mode:
            self.list.trash_button.setChecked(True)
            self.list.toggle_trash()
        self.vault.end_editing_session()  # its saves start a new row in the history
        self.editor.load(note)
        self.list.set_anchor(note_id)  # the list may be ordered by closeness to it
        self.list.select(note_id, emit=False)
        self.graph.set_focus_note(note_id)
        self._refresh_side()
        self.side.set_suggestions([], "")
        self.request_suggestions()

    def show_tag(self, tag: str) -> None:
        """List the notes with *tag* (Ctrl+click on a #tag)."""
        if self.vault is None:
            return
        self.editor.flush()  # a #tag typed a moment ago must be saved before it can be listed
        self.list.refresh_tags()
        index = self.list.tag_filter.findData(tag)
        if index < 0:
            self.statusBar().showMessage(_("No notes are tagged #{tag} yet.").format(tag=tag), 5000)
            return
        self.show_page(0)
        self.toggle_panel("list", True)
        self.list.tag_filter.setCurrentIndex(index)

    def open_tag_ontology(self) -> None:
        if self.vault is None:
            return
        dialog = TagOntologyDialog(self.vault, self)
        dialog.changed.connect(self._refresh_after_save)
        dialog.tagSelected.connect(self.show_tag)
        run_dialog(dialog)

    def _refresh_after_save(self) -> None:
        self.list.refresh()
        self.list.refresh_tags()
        self._vault_settled()
        self._refresh_side()
        if self.vault:
            self.editor.tags.set_known_tags([t for t, _unused in self.vault.all_tags()])

    def _use_link_types(self) -> None:
        """Give the vault's link types to everything that lists or draws them."""
        types = self.vault.link_types()
        self.side.set_link_types(types)
        self.list.link_types = types
        self.editor.body.set_link_types(types)

    def link_types_changed(self) -> None:
        """A link type was created from the text, where links may already be of it."""
        self._use_link_types()
        self._refresh_side()
        self.graph.invalidate()

    def _refresh_side(self) -> None:
        note = self.editor.note
        if self.vault is None or note is None:
            self.side.set_links("", [], [])
            self.side.set_implied("", [], False, {})
            return
        titles = self.vault.labels()
        out = [(l, titles.get(l.dst, "")) for l in self.vault.links_from(note.id)]
        inc = [(l, titles.get(l.src, "")) for l in self.vault.links_to(note.id)]
        self.side.set_links(note.id, out, inc, self.vault.unknown_link_types(note.id))
        self.side.set_implied(note.id, *self.vault.implied_links(note.id), titles)

    def _vault_settled(self) -> None:
        """After a change to the vault: the status bar's counts and the notes [[ offers."""
        if self.vault:
            self.editor.body.set_link_choices(self.vault.link_choices())
            notes, links = self.vault.count_notes(), len(self.vault.relations())
            self.status_counts.setText(
                n_("{n} note", "{n} notes", notes).format(n=notes)
                + "  ·  "
                + n_("{n} link", "{n} links", links).format(n=links)
            )

    def _targets(self) -> list[str]:
        """The notes the Edit menu acts on: those selected in the list, or the open one."""
        ids = self.list.selected_ids() if self.list.view.hasFocus() else []
        current = self.current_note_id()
        return ids or ([current] if current else [])

    def trash_current(self) -> None:
        if ids := self._targets():
            self.trash_notes(ids)

    def show_note_history(self) -> None:
        """The open note's versions, to compare them and put one back."""
        from zettelapp.ui.history_dialog import NoteHistoryDialog

        note_id = self.current_note_id()
        if self.vault is None or not note_id:
            return
        self.editor.flush()  # the text on screen is the newest version
        dialog = NoteHistoryDialog(self, self.vault, note_id)
        run_dialog(dialog)
        if not dialog.restored:
            return
        self.editor.load(self.vault.get_note(note_id))
        self.list.refresh()
        self.list.refresh_tags()
        self.suggestions.invalidate()
        self.graph.invalidate()
        self._refresh_side()
        self.statusBar().showMessage(_("Restored an earlier version."), 5000)

    def duplicate_current(self) -> None:
        if ids := self._targets():
            self.duplicate_notes(ids)

    def trash_note(self, note_id: str) -> None:
        self.trash_notes([note_id])

    def trash_notes(self, note_ids: list[str]) -> None:
        self.editor.flush()
        notes = [n for i in note_ids if (n := self.vault.get_note(i))]
        with self.vault.transaction():
            for note in notes:
                self.vault.trash_note(note.id)
        if self.current_note_id() in {n.id for n in notes}:
            self.editor.load(None)
            self.side.set_suggestions([], "")
        self._refresh_side()  # the open note's links to those notes go with them
        self.editor.refresh_mindmap_links()
        self.list.refresh()
        self._vault_settled()
        ids = [n.id for n in notes]
        message = (
            _("“{title}” moved to the Trash.").format(title=notes[0].display_title)
            if len(notes) == 1
            else n_(
                "{n} note moved to the Trash.", "{n} notes moved to the Trash.", len(notes)
            ).format(n=len(notes))
        )
        self.info.show_message(message, "info", _("Undo"), lambda: self.restore_notes(ids))

    def restore_note(self, note_id: str) -> None:
        self.restore_notes([note_id])

    def restore_notes(self, note_ids: list[str]) -> None:
        with self.vault.transaction():
            for note_id in note_ids:
                self.vault.restore_note(note_id)
        self._refresh_side()
        self.editor.refresh_mindmap_links()
        self.list.refresh()
        self._vault_settled()
        n = len(note_ids)
        self.statusBar().showMessage(
            _("Note restored.")
            if n == 1
            else n_("{n} note restored.", "{n} notes restored.", n).format(n=n),
            4000,
        )

    def purge_note(self, note_id: str) -> None:
        self.purge_notes([note_id])

    def purge_notes(self, note_ids: list[str]) -> None:
        notes = [n for i in note_ids if (n := self.vault.get_note(i))]
        if not notes:
            return
        question = (
            _("Permanently delete “{title}”? This can't be undone.").format(
                title=notes[0].display_title
            )
            if len(notes) == 1
            else n_(
                "Permanently delete {n} note? This can't be undone.",
                "Permanently delete {n} notes? This can't be undone.",
                len(notes),
            ).format(n=len(notes))
        )
        if (
            QMessageBox.warning(
                self,
                _("Delete permanently"),
                plain(question),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            if self.current_note_id() in {n.id for n in notes}:
                self.editor.load(None)
            with self.vault.transaction():
                for note in notes:
                    self.vault.purge_note(note.id)
            self.list.refresh()

    def duplicate_notes(self, note_ids: list[str]) -> None:
        self.editor.flush()
        copies = []
        with self.vault.transaction():
            for note_id in note_ids:
                note = self.vault.get_note(note_id)
                if note is not None:
                    title = _("{title} (copy)").format(title=note.title) if note.title else ""
                    copies.append(self.vault.duplicate_note(note_id, title))
        if not copies:
            return
        self.list.refresh()
        self._vault_settled()
        self.suggestions.invalidate()
        self.graph.invalidate()
        self.open_note(copies[0].id)
        self.statusBar().showMessage(
            n_("{n} note duplicated.", "{n} notes duplicated.", len(copies)).format(n=len(copies)),
            4000,
        )

    def empty_trash(self) -> None:
        n = self.vault.count_notes(deleted=True)
        if (
            n
            and QMessageBox.warning(
                self,
                _("Empty Trash"),
                n_(
                    "Permanently delete {n} note? This can't be undone.",
                    "Permanently delete {n} notes? This can't be undone.",
                    n,
                ).format(n=n),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.editor.load(None)
            self.vault.empty_trash()
            self.list.refresh()

    # --- links and suggestions ----------------------------------------------

    def link_note_inline(self) -> None:
        note = self.editor.note
        if note is None:
            return
        dialog = LinkPickerDialog(self.vault, {note.id}, self, _("Link to note"))
        if run_dialog(dialog) and dialog.selected():
            dst, link_type = dialog.selected()
            self.editor.insert_note_link(self.vault.link_text(dst), link_type)

    def add_link_dialog(self) -> None:
        note = self.editor.note
        if note is None:
            return
        exclude = {note.id}
        dialog = LinkPickerDialog(self.vault, exclude, self, _("Add link"))
        if run_dialog(dialog) and dialog.selected():
            dst, link_type = dialog.selected()
            self._add_manual_link(dst, link_type)

    def _add_manual_link(self, dst: str, link_type: str, origin: str = "manual") -> None:
        note = self.editor.note
        if note is None or dst == note.id:
            return
        self.editor.flush()
        self.vault.add_link(note.id, dst, link_type, origin)
        self._refresh_side()
        self.list.refresh()
        self._vault_settled()
        self.graph.invalidate()

    def _remove_link(self, src: str, dst: str, link_type: str) -> None:
        self.vault.remove_link(src, dst, link_type)
        self._refresh_side()
        self.graph.invalidate()

    def _change_link_type(self, src: str, dst: str, old: str, new: str) -> None:
        self.vault.change_link_type(src, dst, old, new)
        self._refresh_side()
        self.graph.invalidate()

    def _reverse_link(self, src: str, dst: str, link_type: str) -> None:
        self.vault.reverse_link(src, dst, link_type)
        self._refresh_side()
        self.graph.invalidate()

    def _mindmap_link(self, node_id: str) -> None:
        dialog = LinkPickerDialog(self.vault, set(), self, _("Link idea to note"), show_types=False)
        if run_dialog(dialog) and dialog.selected():
            dst, _unused = dialog.selected()
            note = self.vault.get_note(dst)
            self.editor.mindmap.set_node_note(node_id, dst, note.display_title if note else None)

    def request_suggestions(self) -> None:
        note = self.editor.collect()
        if self.vault is None or note is None or not settings.get(settings.SUGGEST_ENABLED):
            self.side.set_suggestions([], "")
            return
        self.side.set_busy(True)
        data = NoteData(note.id, note.title, note.body, frozenset(note.tags))
        self.suggestions.request(
            self.vault,
            data,
            settings.get(settings.SUGGEST_LIMIT),
            settings.get(settings.SUGGEST_MIN_PROB),
        )

    def _suggestions_ready(self, note_id: str, items: list) -> None:
        if note_id != self.current_note_id():
            return
        # Worked out from an index that may be older than a rename or a trip to the Trash.
        titles = self.vault.labels()
        items = [replace(s, title=titles[s.note_id]) for s in items if s.note_id in titles]
        note = self.editor.note
        empty = (
            _("Write a little more to get suggestions.")
            if len((note.body or "").split()) < 5
            else _("No strong matches yet. Suggestions improve as your vault grows.")
        )
        self.side.set_suggestions(items, empty)

    def accept_suggestion(self, dst: str, link_type: str) -> None:
        note_id = self.current_note_id()
        if note_id is None:
            return
        self.vault.record_feedback(note_id, dst, 1)
        self._add_manual_link(dst, link_type, origin="suggestion")
        self.statusBar().showMessage(_("Linked. The model will learn from this choice."), 4000)
        self.request_suggestions()

    def reject_suggestion(self, dst: str) -> None:
        note_id = self.current_note_id()
        if note_id is None:
            return
        self.vault.record_feedback(note_id, dst, 0)
        self.statusBar().showMessage(_("Dismissed. The model will learn from this choice."), 4000)
        self.request_suggestions()

    def _graph_menu(self, note_id: str, global_pos) -> None:
        from PySide6.QtWidgets import QMenu

        menu = QMenu(self)
        menu.addAction(icons.icon("open"), _("Open note"), lambda: self.open_note(note_id))
        menu.addAction(
            icons.icon("graph"), _("Show local graph"), lambda: self.graph.show_local(note_id)
        )
        menu.addAction(
            icons.icon("review"),
            _("Quiz on this neighbourhood"),
            lambda: (self.open_note(note_id), self.quiz_current()),
        )
        menu.addAction(
            icons.icon("export"),
            _("Export with linked notes…"),
            lambda: (self.open_note(note_id), self.export_dialog("subgraph")),
        )
        menu.exec(global_pos.toPoint() if hasattr(global_pos, "toPoint") else global_pos)

    def zotero_reference(self) -> None:
        """Cite a Zotero item in the open note, or start a literature note from it."""
        from zettelapp.core.zotero import citation_markdown, literature_note
        from zettelapp.ui.zotero_dialog import ZoteroDialog

        if self.vault is None:
            return
        dialog = ZoteroDialog(self)
        if not run_dialog(dialog) or dialog.result_item is None:
            return
        item = dialog.result_item
        if dialog.action == "cite" and self.editor.note is not None:
            self.editor.body.textCursor().insertText(citation_markdown(item))
            self.editor.body.setFocus()
            return
        title, body, tags, url = literature_note(item, dialog.pdf_key)
        self.editor.flush()
        note = self.vault.create_note(title=title, body=body, tags=tags, url=url)
        self.list.refresh()
        self.list.refresh_tags()
        self.open_note(note.id)
        self.statusBar().showMessage(_("Literature note created from Zotero."), 5000)

    # --- settings -------------------------------------------------------------

    def autosave_ms(self) -> int:
        return settings.get(settings.AUTOSAVE_MS)

    def _configure_suggestions(self) -> None:
        enabled = settings.get_list(settings.SUGGEST_FEATURES) or [f.key for f in FEATURES]
        self.suggestions.configure(enabled, settings.get(settings.SUGGEST_PRIOR))

    def open_options(self, page: str = "General") -> None:
        self.editor.flush()
        run_dialog(OptionsDialog(self, page))

    def _set_theme(self, mode: str) -> None:
        settings.put(settings.THEME, mode)
        self.settings_changed()

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().changeEvent(event)
        if event.type() == QEvent.Type.ThemeChange:
            self.desktopThemeChanged.emit()
        elif event.type() == QEvent.Type.WindowStateChange and self.title_bar is not None:
            self.title_bar.sync()  # Maximise or Restore Down

    def nativeEvent(self, kind, message):  # noqa: N802 - Qt API
        """Let the title bar answer Windows' questions about the frame (Windows only)."""
        if self._frame is not None:
            answer = self._frame.handle(message)
            if answer is not None:
                return True, answer
        return super().nativeEvent(kind, message)

    def settings_changed(self) -> None:
        theme.apply_theme(
            QApplication.instance(), settings.get(settings.THEME), colours=settings.theme_colours()
        )
        platforms.current().set_frame_dark(int(self.winId()), theme.current().dark)
        self.info.refresh_style()  # a message on screen keeps the old theme's colours otherwise
        self.editor.apply_font()
        self.editor.body.setTabChangesFocus(settings.get(settings.TAB_MOVES_FOCUS))
        self.editor.refresh_style()
        self._configure_suggestions()
        self._configure_semantic()
        if self.vault:
            self.list.refresh()
            self._use_link_types()
            self._refresh_side()
        self.graph.invalidate()
        if self.pages.currentIndex() == 1:
            self.graph.refresh()
        self.ask.refresh()
        self.request_suggestions()

    # --- single instance / protocol handler ------------------------------------

    def bring_forward(self) -> None:
        """Out of the taskbar and in front, as it was: maximised stays maximised."""
        if self.isMinimized():
            state = self.windowState() & ~Qt.WindowState.WindowMinimized
            self.setWindowState(state | Qt.WindowState.WindowActive)
        self.show()
        self.raise_()
        self.activateWindow()

    def handle_message(self, message: dict) -> None:
        # lets Wayland raise the window
        platforms.current().use_activation_token(message.get("activation_token"))
        self.bring_forward()
        note_id = message.get("open")
        if isinstance(note_id, str) and is_valid_note_id(note_id):
            self.open_note(note_id)

    # --- window state -----------------------------------------------------------

    def _restore_window(self) -> None:
        store = settings.store()
        geometry = store.value("window/geometry")
        if isinstance(geometry, QByteArray):
            self.restoreGeometry(geometry)
        else:
            screen = self.screen()
            available = screen.availableGeometry().size() if screen else FIRST_SIZE
            self.resize(first_window_size(available, self.minimumSize()))
        split = store.value("window/splitter")
        if isinstance(split, QByteArray):
            self.splitter.restoreState(split)
        for key, name in self._FOLD_SETTINGS.items():
            self.toggle_panel(key, not settings.get(name))

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if self._frame is not None:
            self._frame.restyle()  # the frame's snapping, shadow and animations, first time only
        platforms.current().set_frame_dark(int(self.winId()), theme.current().dark)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.mcp_toggle.setChecked(False)  # agents lose access the moment the app closes
        self.wifi.shutdown()
        self.editor.flush()
        store = settings.store()
        store.setValue("window/geometry", self.saveGeometry())
        store.setValue("window/splitter", self.splitter.saveState())
        store.sync()
        self.close_vault()
        self.semantic.shutdown()
        if self._tray is not None:
            self._tray.hide()
        super().closeEvent(event)
