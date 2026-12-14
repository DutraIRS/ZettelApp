"""The menu bar and its actions."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QKeySequence
from PySide6.QtWidgets import QApplication, QMenuBar, QToolButton

from zettelapp import (
    APP_NAME,
    DOCS_URL,
    HOMEPAGE_URL,
    ISSUES_URL,
    SPONSOR_URL,
    platforms,
    settings,
)
from zettelapp.i18n import N_, _
from zettelapp.ui import icons, title_bar
from zettelapp.ui.dialogs import AboutDialog, ShortcutsDialog
from zettelapp.ui.update_notice import download_url
from zettelapp.ui.widgets import run_dialog
from zettelapp.ui.wifi_sync import WifiSyncDialog
from zettelapp.ui.window import NAV


def _access_key(text: str) -> tuple[int, str] | None:
    """Where the access key (the letter after the first single &) is in *text*, and it."""
    i = 0
    while i < len(text) - 1:
        if text[i] == "&":
            if text[i + 1] == "&":
                i += 2
                continue
            return i, text[i + 1].lower()
        i += 1
    return None


def unique_access_keys(actions) -> None:
    """Give each item of a menu its own access key: a letter used twice (in a translation, or
    in a name put together in code) only cycles between the items on Windows, so the later
    item takes the first letter of its text that no other item uses."""
    used: set[str] = set()
    for action in actions:
        text = action.text()
        found = _access_key(text)
        if found is None:
            continue
        at, key = found
        if key not in used:
            used.add(key)
            continue
        plain = text[:at] + text[at + 1 :]
        spot = next(
            (
                i
                for i, ch in enumerate(plain)
                if ch.isalnum() and ch.lower() not in used and plain[i - 1 : i] != "&"
            ),
            None,
        )
        if spot is None:
            continue  # every letter is taken: leave it (pressing it cycles)
        action.setText(plain[:spot] + "&" + plain[spot:])
        used.add(plain[spot].lower())


class MenusMixin:
    """The menu bar and its actions. A part of MainWindow."""

    def _action(
        self, menu, text: str, slot, shortcut=None, glyph: str | None = None, tip: str = ""
    ) -> QAction:
        action = QAction(_(text), self)
        if glyph:
            action.setIcon(icons.icon(glyph))
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        if tip:
            action.setStatusTip(_(tip))
        action.triggered.connect(slot)
        menu.addAction(action)
        return action

    def _menu_bar(self) -> QMenuBar:
        """The bar the menus go in: in the window's own title bar on Windows, else Qt's.

        Once the title bar holds the menus, menuBar() must not be called: Qt would put a new,
        empty menu bar in its place (use menuWidget())."""
        if not title_bar.wanted():
            return self.menuBar()
        bar = title_bar.MenuBar()
        self.title_bar = title_bar.TitleBar(self, bar)
        self._frame = title_bar.WindowFrame(self, self.title_bar)
        self.setMenuWidget(self.title_bar)
        return bar

    def _build_menus(self) -> None:
        bar = self._menu_bar()
        more = bar.findChild(QToolButton, "qt_menubar_ext_button")
        if more is not None:  # the » that holds the menus a narrow window has no room for
            more.setAccessibleName(_("More"))
        f = bar.addMenu(_("&File"))
        self._action(f, "&New Note", self.new_note, QKeySequence.StandardKey.New, "add")
        self._action(f, "New &Vault…", self.new_vault_dialog, None, "folder")
        self._action(
            f, "&Open Vault…", self.open_vault_dialog, QKeySequence.StandardKey.Open, "open"
        )
        self.recent_menu = f.addMenu(_("Open &Recent"))
        f.addSeparator()
        self._action(
            f,
            "&Import…",
            self.import_dialog,
            None,
            "import",
            "Import a ZettelApp archive, JSON, Markdown files or an Evernote export",
        )
        self._action(
            f,
            "Import Markdown &Folder…",
            self.import_folder_dialog,
            None,
            None,
            "Import a folder of Markdown files, such as an Obsidian vault or a Notion export",
        )
        self._action(f, "&Export…", lambda: self.export_dialog("all"), "Ctrl+Shift+E", "export")
        f.addSeparator()
        self._action(f, "&Back Up Vault Now", self.backup_now, None, "save")
        self._action(
            f,
            "Show Vault in File &Manager",
            lambda: self.vault and platforms.current().reveal(self.vault.folder),
        )
        f.addSeparator()
        self._action(f, "E&xit", self.close, "Alt+F4")

        e = bar.addMenu(_("&Edit"))
        for text, method, key in (
            (N_("&Undo"), "undo", QKeySequence.StandardKey.Undo),
            (N_("&Redo"), "redo", "Ctrl+Y"),
            (None, None, None),
            (N_("Cu&t"), "cut", QKeySequence.StandardKey.Cut),
            (N_("&Copy"), "copy", QKeySequence.StandardKey.Copy),
            (N_("&Paste"), "paste", QKeySequence.StandardKey.Paste),
            (N_("Select &All"), "selectAll", QKeySequence.StandardKey.SelectAll),
        ):
            if text is None:
                e.addSeparator()
                continue
            action = self._action(
                e, text, lambda _unused=False, m=method: self._edit_command(m), key
            )
            action.setShortcutContext(
                Qt.ShortcutContext.WidgetShortcut
            )  # let editors handle the keys
        e.addSeparator()
        self._action(e, "&Find Notes", self._focus_search, QKeySequence.StandardKey.Find, "search")
        self._action(
            e,
            "Find and R&eplace in Note",
            lambda: self.editor.show_find(replace=True) if self.current_note_id() else None,
            "Ctrl+H",
            "sync",
        )
        e.addSeparator()
        self._action(e, "&Duplicate Note", self.duplicate_current, "Ctrl+D", "copy")
        self._action(e, "Note &History…", self.show_note_history, None, "history")
        self._action(e, "&Move Note to Trash", self.trash_current, "Ctrl+Delete", "delete")

        v = bar.addMenu(_("&View"))
        for i, (glyph, text) in enumerate(NAV):
            self._action(
                v,
                f"&{_(text)}",
                lambda _unused=False, n=i: self.choose_page(n),
                f"Ctrl+{i + 1}",
                glyph,
            )
        v.addSeparator()
        self._action(v, "Toggle &Preview", self.editor.cycle_view_mode, "Ctrl+E", "view")
        self._action(v, "&Full Screen", self._toggle_full_screen, "F11", "fit")
        self.fold_actions = {}
        for key, text, shortcut in (
            ("list", N_("Note &List"), "Ctrl+Shift+L"),
            ("links", N_("Lin&ks Panel"), "Ctrl+Shift+K"),
        ):
            action = self._action(
                v, text, lambda checked, k=key: self.toggle_panel(k, checked), shortcut
            )
            action.setCheckable(True)
            action.setChecked(self.folds[key][0].shown())
            self.fold_actions[key] = action
        theme_menu = v.addMenu(_("&Theme"))
        group = QActionGroup(self)
        for text, key in (
            (N_("Use &System Setting"), "system"),
            (N_("&Light"), "light"),
            (N_("&Dark"), "dark"),
            (N_("&Black (OLED)"), "black"),
        ):
            action = QAction(_(text), self, checkable=True)
            action.setChecked(settings.get(settings.THEME) == key)
            action.triggered.connect(lambda _unused=False, k=key: self._set_theme(k))
            group.addAction(action)
            theme_menu.addAction(action)

        i = bar.addMenu(_("&Insert"))
        self._action(i, "&Link to Note…", self.link_note_inline, "Ctrl+K", "relationship")
        self._action(i, "&Web Link…", self.editor.insert_web_link, None, "globe")
        self._action(i, "Link to a Fil&e…", self.editor.insert_file_link, None, "folder")
        self._action(i, "&Image…", self.editor.insert_image, "Ctrl+Shift+I", "image")
        self._action(i, "&Drawing…", self.editor.insert_drawing, None, "draw")
        self._action(i, "&Zotero Reference…", self.zotero_reference, None, "library")
        self._action(i, "&Mind Map", self.editor.show_mindmap, None, "mindmap")
        self._action(i, "&Flashcard…", self.editor.add_card, "Ctrl+Shift+F", "cards")
        self._action(
            i, "Chec&klist", lambda: self.editor.body.prefix_lines("- [ ] "), None, "checklist"
        )
        self._action(i, "F&ormula…", self.editor.insert_formula, None, "formula")
        self._action(i, "&Alarm…", self.editor.set_alarm, None, "alarm")

        t = bar.addMenu(_("&Tools"))
        self._action(
            t, "Start &Review", lambda: (self.show_page(3), self.review.start_due()), None, "review"
        )
        self._action(t, "&Quiz on This Note's Neighbourhood", self.quiz_current, None)
        self._action(t, "Ask &About This Note…", self.ask_about_current, None, "chat")
        self._action(
            t, "&Sync with Anki", lambda: (self.show_page(3), self.review.sync_anki()), None, "sync"
        )
        self._action(t, "Sync with a Synced &Folder…", self.sync_folder_dialog, None, "sync")
        self._action(
            t,
            "Sync over &Wi-Fi…",
            lambda: run_dialog(WifiSyncDialog(self, self.wifi)),
            None,
            "sync",
        )
        self._action(t, "Sync &Now over Wi-Fi", self.wifi.round, None, "sync")
        self._action(t, "&Tag Ontology…", self.open_tag_ontology, None, "tag")
        t.addSeparator()
        self._action(t, "&Options…", lambda: self.open_options(), "Ctrl+,", "settings")

        h = bar.addMenu(_("&Help"))
        self._action(
            h,
            "&Documentation",
            lambda: QDesktopServices.openUrl(QUrl(DOCS_URL)),
            QKeySequence.StandardKey.HelpContents,
            "help",
        )
        self._action(h, "&Keyboard Shortcuts", lambda: run_dialog(ShortcutsDialog(self)), None)
        h.addSeparator()
        self.quest.add_menu_actions(h)
        h.addSeparator()
        self._action(
            h,
            "ZettelApp &Website",
            lambda: QDesktopServices.openUrl(QUrl(HOMEPAGE_URL)),
            None,
            "globe",
        )
        self._action(
            h,
            "Check for &Updates",
            lambda: QDesktopServices.openUrl(QUrl(download_url())),
            None,
            "sync",
        )
        self._action(
            h, "Report an &Issue", lambda: QDesktopServices.openUrl(QUrl(ISSUES_URL)), None
        )
        self._action(
            h,
            "D&onate (Ko-fi)…",
            self.donate,
            None,
            "heart",
            "ZettelApp is free; donations help keep it going",
        )
        h.addSeparator()
        self._action(
            h,
            _("&About {app}").format(app=APP_NAME),
            lambda: run_dialog(AboutDialog(self)),
            None,
            "info",
        )
        menus = [a.menu() for a in bar.actions() if a.menu() is not None]
        unique_access_keys(bar.actions())
        while menus:
            menu = menus.pop()
            unique_access_keys(menu.actions())
            menus += [a.menu() for a in menu.actions() if a.menu() is not None]

    def donate(self) -> None:
        QDesktopServices.openUrl(QUrl(SPONSOR_URL))

    def _edit_command(self, method: str) -> None:
        widget = QApplication.focusWidget()
        if widget is not None and hasattr(widget, method):
            getattr(widget, method)()

    def _focus_search(self) -> None:
        # In the note text, Ctrl+F finds in the note; again (from the find bar), in all notes.
        if self.editor.finding() and not self.editor.find_bar.find.hasFocus():
            self.editor.show_find()
            return
        self.show_page(0)
        self.toggle_panel("list", True)  # the search box is on the note list
        self.list.search.setFocus()
        self.list.search.selectAll()
