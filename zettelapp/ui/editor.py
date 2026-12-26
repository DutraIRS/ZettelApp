"""The note editor: title, tags, source link, Markdown body, mind map and flashcards."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QLocale, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QAccessible,
    QDesktopServices,
    QGuiApplication,
    QImage,
    QPixmap,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QStackedWidget,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from zettelapp import i18n, settings
from zettelapp.core.models import Flashcard, Note, local_time
from zettelapp.core.security import (
    MAX_IMAGE_BYTES,
    UnsafeInputError,
    is_openable_url,
    local_file_path,
    normalize_source_url,
    normalize_web_url,
    sniff_image_type,
)
from zettelapp.core.sourcemap import matching_offset, word_span
from zettelapp.core.textutil import (
    extract_hashtags,
    index_at_utf16,
    strip_markdown,
    task_edit,
    utf16_offsets,
)
from zettelapp.core.type_names import label_of
from zettelapp.i18n import _, n_
from zettelapp.ui import icons, theme
from zettelapp.ui.dialogs import (
    AlarmDialog,
    CardDialog,
    FormulaDialog,
    NewLinkTypeDialog,
    TextPromptDialog,
)
from zettelapp.ui.findbar import FindBar
from zettelapp.ui.markdown_editor import MarkdownEditor, referenced_assets
from zettelapp.ui.mindmap import MindMapView
from zettelapp.ui.preview import NotePreview
from zettelapp.ui.scribble import ScribbleDialog
from zettelapp.ui.widgets import (
    FlowLayout,
    IconLineEdit,
    Splitter,
    TagEditor,
    accent_button,
    decorative,
    dialog_start,
    font_family_box,
    label,
    read_as,
    remember_folder,
    run_dialog,
    select_font_family,
    tool_button,
)


def friendly_time(iso: str) -> str:
    when = local_time(iso)
    if when is None:
        return iso
    delta = datetime.now(UTC) - when
    seconds = delta.total_seconds()
    if seconds < 60:
        return _("just now")
    if seconds < 3600:
        minutes = int(seconds // 60)
        return n_("{n} min ago", "{n} min ago", minutes).format(n=minutes)
    if seconds < 86400:
        hours = int(seconds // 3600)
        return n_("{n} h ago", "{n} h ago", hours).format(n=hours)
    return QLocale().toString(when.astimezone().date(), "d MMM yyyy")


EDIT, SPLIT, READING = range(3)  # the editor's view modes


def _check_showable(data: bytes) -> None:
    """Refuse a picture that would not show: damaged, or with more pixels than Qt decodes.
    What is not a picture at all, or too big a file, add_image() refuses in its own words."""
    if len(data) <= MAX_IMAGE_BYTES and sniff_image_type(data) and QImage.fromData(data).isNull():
        raise UnsafeInputError(_("This picture is damaged or too large to show."))


class NoteEditor(QWidget):
    saved = Signal(str)
    contentChanged = Signal()
    openNote = Signal(str)
    newNoteRequested = Signal(str)
    linkNoteRequested = Signal()
    mindmapLinkRequested = Signal(str)
    statusMessage = Signal(str)

    def __init__(self, window):
        super().__init__()
        self.window = window
        self.note: Note | None = None
        self._loading = False
        self._dirty = False
        self._preview_stale = False  # it changed while hidden: drawn once it is shown
        self._title_before = ""  # the title other notes' [[links]] may still use
        self.setObjectName("EditorPane")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.autosave = QTimer(self, singleShot=True, timeout=lambda: self.flush(title_done=False))
        self.preview_timer = QTimer(
            self, singleShot=True, interval=350, timeout=self._refresh_preview
        )
        self.inline_tag_timer = QTimer(
            self, singleShot=True, interval=400, timeout=self._refresh_inline_tags
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._build_empty()

        self.content = QWidget()
        layout = QVBoxLayout(self.content)
        layout.setContentsMargins(28, 14, 28, 10)
        layout.setSpacing(6)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.content)
        outer.addWidget(self.stack)

        self._build_toolbar(layout)
        self._build_header(layout)
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self._build_note_tab()
        self._build_mindmap_tab()
        self._build_cards_tab()
        layout.addWidget(self.tabs, 1)

        self._split_to_write = ""  # the new note Split view was chosen for, to write it
        self._build_text_fold()
        self._build_more_menu()
        self.set_view_mode(settings.get(settings.EDITOR_VIEW_MODE), remember=False)

    def _build_empty(self) -> None:
        """What shows when no note is open."""
        self.empty = QWidget()
        empty_layout = QVBoxLayout(self.empty)
        empty_layout.addStretch(1)
        icon = decorative(QLabel())
        icon.setPixmap(icons.icon("notes", theme.current().text_muted, 48).pixmap(48, 48))
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(icon)
        msg = label(_("Select a note or create a new one"), "heading", wrap=True)
        msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(msg)
        hint = label(
            _("One idea per note. Link it to others to grow your Zettelkasten."),
            "secondary",
            wrap=True,
        )
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_layout.addWidget(hint)
        button_row = QHBoxLayout()
        button_row.addStretch(1)
        button_row.addWidget(accent_button(_("New note"), lambda: self.window.new_note(), "add"))
        button_row.addStretch(1)
        empty_layout.addLayout(button_row)
        empty_layout.addStretch(2)

    def _build_toolbar(self, layout: QVBoxLayout) -> None:
        # The tools wrap onto another line in a narrow window instead of setting the whole
        # window's minimum width; the view modes stay at the end of the first line.
        tools = QWidget()
        flow = FlowLayout(tools, spacing=10)

        def group(*buttons: QWidget) -> None:
            box = QWidget()
            row = QHBoxLayout(box)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(2)
            for button in buttons:
                row.addWidget(button)
            flow.addWidget(box)

        group(tool_button("trash", _("Move note to Trash"), lambda: self.window.trash_current()))
        bold, italic = icons.format_glyphs(i18n.language())
        self.fmt_buttons = [
            tool_button(bold, _("Bold (Ctrl+B)"), lambda: self.body.toggle_emphasis("**")),
            tool_button(italic, _("Italic (Ctrl+I)"), lambda: self.body.toggle_emphasis("*")),
            tool_button("heading", _("Heading"), lambda: self.body.prefix_lines("## ")),
            tool_button("bullets", _("Bulleted list"), lambda: self.body.prefix_lines("- ")),
            tool_button("checklist", _("Checklist"), lambda: self.body.prefix_lines("- [ ] ")),
            tool_button("code", _("Code"), lambda: self.body.wrap_selection("`")),
            tool_button("formula", _("Insert formula (LaTeX)"), self.insert_formula),
        ]
        self.font_box = font_family_box()
        self.font_box.setToolTip(_("Editor text font"))
        self.font_box.setFixedWidth(160)
        self.font_box.view().setMinimumWidth(280)  # long names, whole
        self.font_box.activated.connect(self._choose_font)
        group(self.font_box)
        group(*self.fmt_buttons)
        group(
            tool_button("relationship", _("Link to note (Ctrl+K)"), self.linkNoteRequested.emit),
            tool_button("folder", _("Link to a file"), self.insert_file_link),
            tool_button("globe", _("Insert web link"), self.insert_web_link),
            tool_button("image", _("Insert image (Ctrl+Shift+I)"), self.insert_image),
            tool_button("draw", _("Insert a drawing"), self.insert_drawing),
            tool_button(
                "library", _("Cite a Zotero reference"), lambda: self.window.zotero_reference()
            ),
            tool_button("mindmap", _("Add mind map"), self.show_mindmap),
            tool_button("cards", _("Add flashcard (Ctrl+Shift+F)"), self.add_card),
            tool_button("alarm", _("Set an alarm for this note"), self.set_alarm),
        )
        bar = QHBoxLayout()
        bar.setSpacing(2)
        bar.addWidget(tools, 1)
        top = Qt.AlignmentFlag.AlignTop
        self.mode_group = QButtonGroup(self)
        for i, (name, tip) in enumerate(
            (("edit", _("Edit")), ("view", _("Split view")), ("document", _("Reading view")))
        ):
            b = tool_button(name, _("{tip} (Ctrl+E cycles)").format(tip=tip), checkable=True)
            read_as(b, QAccessible.Role.RadioButton)  # one of three views, not a check box
            self.mode_group.addButton(b, i)
            bar.addWidget(b, 0, top)
        self.mode_group.idClicked.connect(self.set_view_mode)
        more = QToolButton()
        more.setIcon(icons.icon("more"))
        more.setToolTip(_("More"))
        more.setAccessibleName(_("More"))
        more.setProperty("noindicator", True)
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.more_menu = QMenu(more)
        more.setMenu(self.more_menu)
        bar.addWidget(more, 0, top)
        layout.addLayout(bar)

    def _build_header(self, layout: QVBoxLayout) -> None:
        """Title, metadata and picture, then the tags and the source link."""
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.title = QLineEdit()
        self.title.setObjectName("TitleEdit")
        self.title.setPlaceholderText(_("Untitled"))
        self.title.setAccessibleName(_("Title"))
        self.title.textEdited.connect(self._edited)
        self.title.returnPressed.connect(lambda: self.body.setFocus())
        self.title.installEventFilter(self)  # leaving it finishes a rename
        titles.addWidget(self.title)
        self.meta = label("", "caption", wrap=True)
        self.meta.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        titles.addWidget(self.meta)
        head.addLayout(titles, 1)
        self.picture = QLabel()
        self.picture.setFixedSize(QSize(120, 80))
        self.picture.setScaledContents(False)
        self.picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.picture.setAccessibleName(_("Note picture"))
        self.picture.setToolTip(_("Note picture (shown in the graph). Right-click to remove."))
        self.picture.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.picture.customContextMenuRequested.connect(self._picture_menu)
        head.addWidget(self.picture)
        layout.addLayout(head)

        self.tags = TagEditor()
        self.tags.tagsChanged.connect(lambda _unused: self._edited())
        layout.addWidget(self.tags)

        url_row = QHBoxLayout()
        self.url = IconLineEdit("globe")
        self.url.setPlaceholderText(_("Source link (optional): https://… or a zotero:// item link"))
        self.url.setAccessibleName(_("Source link"))
        self.url.editingFinished.connect(self._url_finished)
        self.url.textEdited.connect(self._edited)
        url_row.addWidget(self.url, 1)
        self.open_url = tool_button("open_external", _("Open the source link"), self._open_url)
        url_row.addWidget(self.open_url)
        layout.addLayout(url_row)

    def _build_note_tab(self) -> None:
        """The note text, its find bar and the preview, side by side."""
        self.body = MarkdownEditor(self._store_image)
        self.body.resolve_note = self._resolve
        self.body.create_type = self._create_link_type
        self.body.linkActivated.connect(self._follow_link)
        self.body.textChanged.connect(self._edited)
        self.body.textChanged.connect(self.inline_tag_timer.start)
        self.body.imageError.connect(
            lambda msg: QMessageBox.warning(self, _("Image not added"), msg)
        )
        self.body.fileLinkError.connect(self.statusMessage)
        self.preview = NotePreview(
            lambda name: self.window.vault.asset_path(name) if self.window.vault else None
        )
        self.preview.setAccessibleName(_("Preview"))
        self.preview.noteRequested.connect(self.openNote)
        self.preview.newNoteRequested.connect(self.newNoteRequested)
        self.preview.fileRequested.connect(lambda path: self.window.reveal_file(path))
        self.preview.hovered.connect(self.statusMessage)
        self.preview.taskToggled.connect(self._toggle_task)
        self.preview.image_actions = self._image_actions
        self.preview.installEventFilter(self)  # shown again, it catches up with the note
        self.body.caretPlaced.connect(self._center_preview_on_caret)
        self.preview.sourceClicked.connect(self._center_text_on_source)
        self._syncing = False  # a panel the user just moved must not be moved again by the echo
        self.apply_font()
        self.body.image_actions = self._image_actions
        # The note text with its find bar (Ctrl+F / Ctrl+H) above it.
        self.text_pane = text_pane = QWidget()
        text_layout = QVBoxLayout(text_pane)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(0)
        self.find_bar = FindBar(self.body)
        text_layout.addWidget(self.find_bar)
        text_layout.addWidget(self.body, 1)
        self.split = Splitter(Qt.Orientation.Horizontal)
        self.split.addWidget(text_pane)
        self.split.addWidget(self.preview)
        self.split.setChildrenCollapsible(False)
        self.tabs.addTab(self.split, icons.icon("notes"), _("Note"))

    def _build_mindmap_tab(self) -> None:
        mind = QWidget()
        mind_layout = QVBoxLayout(mind)
        mind_layout.setContentsMargins(0, 6, 0, 0)
        mind_bar = QHBoxLayout()
        self.mindmap = MindMapView()
        self.mindmap.changed.connect(self._mindmap_changed)
        self.mindmap.openNote.connect(self.openNote)
        self.mindmap.linkNoteRequested.connect(self.mindmapLinkRequested)
        mind_bar.addWidget(
            tool_button(
                "add", _("Add child idea (Tab)"), self.mindmap.add_child, text=_("Add idea")
            )
        )
        mind_bar.addWidget(
            tool_button(
                "relationship",
                _("Build a mind map from this note's links"),
                self.mindmap_from_links,
                text=_("From links"),
            )
        )
        mind_bar.addWidget(
            tool_button(
                "notes",
                _("To notes: create a note for every idea without one, linked to its parent"),
                self.mindmap_to_notes,
            )
        )
        mind_bar.addWidget(
            tool_button("delete", _("Delete selected idea (Del)"), self.mindmap.delete_selected)
        )
        mind_bar.addStretch(1)
        mind_bar.addWidget(tool_button("fit", _("Fit to window"), self.mindmap.fit))
        export = QToolButton()
        export.setIcon(icons.icon("export"))
        export.setToolTip(_("Export mind map"))
        export.setAccessibleName(_("Export mind map"))
        export.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export_menu = QMenu(export)
        export_menu.addAction(_("PNG image…"), lambda: self._export_mindmap("png"))
        export_menu.addAction(_("SVG image…"), lambda: self._export_mindmap("svg"))
        export_menu.addAction(_("FreeMind / XMind (.mm)…"), lambda: self._export_mindmap("mm"))
        export.setMenu(export_menu)
        mind_bar.addWidget(export)
        mind_layout.addLayout(mind_bar)
        mind_layout.addWidget(self.mindmap, 1)
        keys = _(
            "Tab adds a child, Enter a sibling, F2 renames, Del removes. "
            "Right-click an idea to link it to a note."
        )
        way_out = _("Ctrl+Tab leaves the map; the menu key opens the selected idea's menu.")
        mind_layout.addWidget(label(f"{keys} {way_out}", "caption", wrap=True))
        self.tabs.addTab(mind, icons.icon("mindmap"), _("Mind map"))

    def _build_cards_tab(self) -> None:
        cards = QWidget()
        cards_layout = QVBoxLayout(cards)
        cards_layout.setContentsMargins(0, 8, 0, 0)
        cards_bar = QHBoxLayout()
        cards_bar.addWidget(
            tool_button("add", _("Add flashcard"), self.add_card, text=_("Add flashcard"))
        )
        cards_bar.addWidget(tool_button("edit", _("Edit flashcard"), self.edit_card))
        cards_bar.addWidget(tool_button("delete", _("Delete flashcard"), self.delete_card))
        cards_bar.addStretch(1)
        cards_layout.addLayout(cards_bar)
        self.cards = QListWidget()
        self.cards.setAccessibleName(_("Flashcards"))
        self.cards.setWordWrap(True)
        self.cards.itemDoubleClicked.connect(lambda _unused: self.edit_card())
        cards_layout.addWidget(self.cards, 1)
        cards_layout.addWidget(
            label(
                _(
                    "Cards also come from the note text: write “Q: …” then “A: …”, or "
                    "hide words with {{c1::cloze}}."
                ),
                "caption",
                wrap=True,
            )
        )
        self.tabs.addTab(cards, icons.icon("cards"), _("Flashcards"))

    # --- loading and saving -------------------------------------------------

    def load(self, note: Note | None) -> None:
        reload = note is not None and self.note is not None and note.id == self.note.id
        self.flush(title_done=not reload)  # a note reloaded may be mid-rename
        if not reload or note.title != self.title.text().strip():
            self._title_before = note.title if note else ""
        self.note = note
        self.stack.setCurrentIndex(1 if note else 0)
        if note is None:
            return
        self._loading = True
        self.preview.set_renderer(self.window.note_renderer())
        self.title.setText(note.title)
        self.body.note_id = note.id
        self.body.setPlainText(note.body)
        self.url.setText(note.url)
        self._refresh_source_row()
        self.tags.set_tags(self.window.vault.manual_tags(note.id), extract_hashtags(note.body))
        self.tags.set_known_tags([t for t, _unused in self.window.vault.all_tags()])
        self.mindmap.set_mindmap(self.window.vault.live_mindmap(note.mindmap))
        self._loading = False
        self._dirty = False
        self._refresh_meta()
        self._refresh_picture()
        self._refresh_cards()
        self._refresh_preview()
        self.body.document().clearUndoRedoStacks()
        if not note.title:
            if self.mode_group.checkedId() == READING:  # a new note is for writing
                self.set_view_mode(SPLIT, remember=False)
                self._split_to_write = note.id
            elif self._split_to_write:  # from one new note to another
                self._split_to_write = note.id
            self.title.setFocus()
        elif self._split_to_write not in ("", note.id) and self.mode_group.checkedId() == SPLIT:
            self.set_view_mode(READING, remember=False)  # back to reading the other notes

    def _edited(self, *_args) -> None:
        if self._loading or self.note is None:
            return
        self._dirty = True
        self._preview_stale = True
        self.autosave.start(self.window.autosave_ms())
        self.preview_timer.start()
        self.contentChanged.emit()

    def collect(self) -> Note | None:
        """The note with the editor's current (possibly unsaved) contents."""
        if self.note is None:
            return None
        self.note.title = self.title.text().strip()
        self.note.body = self.body.toPlainText()
        self.note.tags = sorted(set(self.tags.tags()) | set(extract_hashtags(self.note.body)))
        url = self.url.text().strip()
        self.note.url = (normalize_source_url(url) or "") if url else ""
        if self.note.image and self.note.image not in referenced_assets(self.note.body):
            self.note.image = ""
            self._refresh_picture()
        return self.note

    def show_find(self, replace: bool = False) -> None:
        """Find (and replace) in the note text, which is shown if only the preview was."""
        self.tabs.setCurrentIndex(0)
        if self.mode_group.checkedId() == READING:  # show the text beside the preview
            self.set_view_mode(SPLIT)
        self.find_bar.open(replace)

    def finding(self) -> bool:
        """Whether the keyboard is in the note text or its find bar."""
        focus = QApplication.focusWidget()
        return focus is not None and (focus is self.body or self.find_bar.isAncestorOf(focus))

    def flush(self, title_done: bool = True) -> None:
        """Save what changed. The autosave, which may catch a title half typed, passes
        *title_done*=False: other notes' [[links]] follow a rename only once it is finished."""
        self.autosave.stop()
        if self.note is None or self.window.vault is None:
            return
        if self._dirty:
            note = self.collect()
            self.window.vault.save_note(
                note,
                manual_tags=self.tags.tags(),
                mirror=settings.get(settings.LINK_MIRROR),
                follow_rename=False,
            )
            self._dirty = False
            self._refresh_meta()
            self._refresh_cards()
            self.saved.emit(note.id)
        if title_done:
            self._follow_rename()

    def _follow_rename(self) -> None:
        if not self.note.title:
            return  # between two names: the old one is still the one to follow
        before, self._title_before = self._title_before, self.note.title
        if before != self.note.title and self.window.vault.follow_rename(self.note.id, before):
            self.saved.emit(self.note.id)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        # Not when another window or a menu takes the keyboard: the title may not be done.
        if (
            watched is self.title
            and event.type() == QEvent.Type.FocusOut
            and event.reason()
            not in (Qt.FocusReason.ActiveWindowFocusReason, Qt.FocusReason.PopupFocusReason)
        ):
            self.flush()
        if event.type() == QEvent.Type.Show and watched is self.preview and self._preview_stale:
            self._refresh_preview()
        return super().eventFilter(watched, event)

    def _refresh_meta(self) -> None:
        n = self.note
        words = len(strip_markdown(n.body).split())
        alarm = ""
        if when := local_time(n.alarm):
            alarm = "  ·  " + _("Alarm {when}").format(
                when=QLocale().toString(when.replace(tzinfo=None), QLocale.FormatType.ShortFormat)
            )
        self.meta.setText(
            _(
                "Created {friendly_time}  ·  Edited {friendly_time2}  ·  {words} words  ·  ID {id}"
            ).format(
                friendly_time=friendly_time(n.created),
                friendly_time2=friendly_time(n.modified),
                words=words,
                id=n.id,
            )
            + alarm
        )

    def _refresh_preview(self) -> None:
        """Draw the note in the preview, or once it is shown if another tab or view hides it."""
        self._preview_stale = not self.preview.isVisible()
        if self.note is not None and not self._preview_stale:
            self.preview.show_markdown(self.body.toPlainText())

    # --- the text and the preview keep each other in view --------------------------------

    def _center_preview_on_caret(self) -> None:
        """Clicking or selecting text in the text panel centers it in the reading panel."""
        if self.mode_group.checkedId() != SPLIT or self._syncing:
            return
        cursor = self.body.textCursor()
        self._syncing = True
        try:
            block = cursor.block()  # the editor's blocks are the source lines
            text = block.text()
            column = index_at_utf16(utf16_offsets(text), cursor.positionInBlock())
            self.preview.center_source(block.blockNumber(), text, column)
        finally:
            self._syncing = False

    def _center_text_on_source(self, line: int, shown: str, offset: int) -> None:
        """Clicking text in the reading panel centers the same word in the text panel."""
        if self.mode_group.checkedId() != SPLIT or self._syncing:
            return
        block = self.body.document().findBlockByNumber(line)
        if not block.isValid():
            return
        column = matching_offset(shown, offset, block.text())
        qt = utf16_offsets(block.text())
        caret = self.body.textCursor()
        # The word the caret is already in, in view, is in focus: clicking it again changes
        # nothing, or the text would jump about under a steady hand.
        if (
            not caret.hasSelection()
            and caret.blockNumber() == line
            and word_span(block.text(), index_at_utf16(qt, caret.positionInBlock()))
            == word_span(block.text(), column)
            != (column, column)
            and self.body.viewport().rect().contains(self.body.cursorRect(caret).center())
        ):
            return
        self._syncing = True
        try:
            cursor = self.body.textCursor()
            cursor.setPosition(block.position() + qt[column])
            self.body.setTextCursor(cursor)
            # QPlainTextEdit scrolls by lines, not pixels: let it do the centring.
            self.body.centerCursor()
        finally:
            self._syncing = False

    def _refresh_inline_tags(self) -> None:
        if self.note is not None:
            self.tags.set_inline_tags(extract_hashtags(self.body.toPlainText()))

    def refresh_style(self) -> None:
        self.body.highlighter.rebuild()
        self._refresh_preview()
        self.mindmap.rebuild()

    def _create_link_type(self, name: str) -> str | None:
        """Make a link type of a name written in the text; how the text writes it."""
        vault = self.window.vault
        if vault is None:
            return None
        dialog = NewLinkTypeDialog(label_of(name), vault.link_types(), self)
        if not run_dialog(dialog):
            return None
        self.flush()
        created = vault.save_link_type(dialog.link_type())
        self.window.link_types_changed()
        self._refresh_preview()
        return created.id

    # --- following links ------------------------------------------------------

    def _resolve(self, target: str) -> str | None:
        return self.window.vault.resolve_title(target) if self.window.vault else None

    def _follow_link(self, kind: str, target: str) -> None:
        if kind == "note":
            note_id = self._resolve(target)
            if note_id:
                self.openNote.emit(note_id)
            else:
                self.newNoteRequested.emit(target)
        elif kind == "tag":
            self.window.show_tag(target)
        elif local_file_path(target):  # shown in the file manager, never opened or run
            self.window.reveal_file(target)
        elif is_openable_url(target):  # web pages, e-mail and Zotero items only
            QDesktopServices.openUrl(QUrl(target))
        else:
            self.statusMessage.emit(
                _("Only web, e-mail, Zotero and local file links can be opened.")
            )

    # --- view modes -----------------------------------------------------

    def _build_text_fold(self) -> None:
        """A sash and a tab on the preview's edge fold the Markdown text away, to read.

        They stand on the editor itself, so the tab lines up with the note list's and the
        links panel's tabs, which stand on the editor's sides.
        """
        from zettelapp.ui.panel_sash import CollapseButton, PanelFold, PanelSash

        fold = PanelFold(self.split, self.text_pane, self.preview)
        self.text_sash = PanelSash(fold, self.toggle_text, self)
        tips = (
            _("Hide the text and read the note, or drag to resize it"),
            _("Show the text beside the preview to edit the note"),
        )
        self.text_tab = CollapseButton(fold, self.text_sash, tips, self, floor=self)
        self.text_tab.clicked.connect(lambda _checked=False: self.toggle_text())

    def toggle_text(self) -> None:
        """Fold the Markdown text away to read the note, or bring it back beside the preview."""
        self.set_view_mode(SPLIT if self.text_pane.isHidden() else READING)

    def set_view_mode(self, mode: int, remember: bool = True) -> None:
        """Show the text (EDIT), text and preview (SPLIT) or only the preview, read-only (READING).

        A mode the reader chooses is remembered for the next start; one the app switches to,
        such as SPLIT for a new note, is not.
        """
        mode = mode if mode in (EDIT, SPLIT, READING) else SPLIT
        self._split_to_write = ""  # set again by load() when it opens a new note to write
        self.mode_group.button(mode).setChecked(True)
        self.text_pane.setVisible(mode in (EDIT, SPLIT))
        self.preview.setVisible(mode in (SPLIT, READING))
        reading = mode == READING
        for b in self.fmt_buttons:
            b.setEnabled(not reading)
        self.title.setReadOnly(reading)
        self.url.setReadOnly(reading)
        self.preview.set_reading(reading)
        self._refresh_source_row()
        if mode == SPLIT:
            self.split.setSizes([1, 1])
        if remember:
            settings.put(settings.EDITOR_VIEW_MODE, mode)
        self.tabs.setCurrentIndex(0)
        self.text_sash.place()
        self.text_tab.refresh()

    def _refresh_source_row(self) -> None:
        """Reading leaves out an empty source link: there is nothing to read or open."""
        shown = self.mode_group.checkedId() != READING or bool(self.url.text())
        self.url.setVisible(shown)
        self.open_url.setVisible(shown)

    def cycle_view_mode(self) -> None:
        self.set_view_mode((self.mode_group.checkedId() + 1) % 3)

    # --- insertions -----------------------------------------------------

    def _store_image(self, data: bytes, name: str) -> str:
        _check_showable(data)
        asset = self.window.vault.add_image(data, name)
        if self.note is not None and not self.note.image:
            self.note.image = asset
            self._refresh_picture()
        self._edited()
        return asset

    def insert_image(self) -> None:
        if self.note is None:
            return
        path, _unused = QFileDialog.getOpenFileName(
            self,
            _("Insert image"),
            dialog_start(),
            _("Images (*.png *.jpg *.jpeg *.gif *.webp *.bmp)"),
        )
        if not path:
            return
        remember_folder(path)
        try:
            if Path(path).stat().st_size <= MAX_IMAGE_BYTES:  # a larger one is refused below
                _check_showable(Path(path).read_bytes())
            asset = self.window.vault.add_image_file(path)
        except (UnsafeInputError, OSError) as exc:
            QMessageBox.warning(self, _("Image not added"), str(exc))
            return
        if not self.note.image:
            self.note.image = asset
            self._refresh_picture()
        name = path.replace("\\", "/").rsplit("/", 1)[-1].rsplit(".", 1)[0]
        self.body.insert_block(f"![{name}](asset:{asset})\n")

    def apply_font(self) -> None:
        """The note text in the chosen size and font (Options ▸ General, or the toolbar)."""
        size = settings.get(settings.EDITOR_FONT_SIZE)
        family = settings.get(settings.EDITOR_FONT_FAMILY)
        self.body.set_font_size(size, family)
        self.preview.set_font_size(size, family)
        select_font_family(self.font_box, family)

    def _choose_font(self, _index: int) -> None:
        settings.put(settings.EDITOR_FONT_FAMILY, self.font_box.currentData())
        self.apply_font()
        self.refresh_style()  # the preview takes a new font at its next rendering
        self.body.setFocus()

    def insert_drawing(self) -> None:
        """Draw freehand, then put the drawing into the note as a picture."""
        if self.note is None:
            return
        dialog = ScribbleDialog(self.window)  # the editor's .window hides QWidget.window()
        if not run_dialog(dialog):
            return
        try:
            asset = self._store_image(dialog.png, "drawing.png")
        except (UnsafeInputError, OSError) as exc:
            QMessageBox.warning(self, _("Image not added"), str(exc))
            return
        self.body.insert_block(f"![{_('Drawing')}](asset:{asset})\n")
        self.body.setFocus()

    # --- checklists, formulas, alarms, title image --------------------------------

    def _toggle_task(self, index: int) -> None:
        text = self.body.toPlainText()
        edit = task_edit(text, index)
        if edit is None:
            return
        start, end, box = edit
        utf16 = lambda s: len(s.encode("utf-16-le")) // 2  # noqa: E731 - Qt positions
        cursor = QTextCursor(self.body.document())  # an edit, not a new text: it can be undone
        cursor.setPosition(utf16(text[:start]))
        cursor.setPosition(utf16(text[:end]), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(box)

    def insert_formula(self) -> None:
        if self.note is None:
            return
        selected = self.body.textCursor().selectedText().strip("$ ")
        dialog = FormulaDialog(self, selected)
        if run_dialog(dialog):
            _latex, display = dialog.value()
            if display:
                self.body.insert_block(dialog.markdown() + "\n")
            else:
                self.body.textCursor().insertText(dialog.markdown())
            self.body.setFocus()

    def set_alarm(self) -> None:
        if self.note is None:
            return
        dialog = AlarmDialog(self, self.note.alarm)
        if not run_dialog(dialog):
            return
        self.note.alarm = "" if dialog.removed else dialog.iso()
        self._dirty = True
        self.flush()
        self.window.alarms_changed()

    def _image_actions(self, asset: str) -> list[tuple[str, Callable[[], None]]]:
        if self.note is None:
            return []
        if self.note.image == asset:
            return [(_("Remove title image"), self._remove_picture)]
        return [(_("Use as title image"), lambda: self._set_picture(asset))]

    def _set_picture(self, asset: str) -> None:
        if self.note:
            self.note.image = asset
            self._refresh_picture()
            self._edited()

    def insert_file_link(self) -> None:
        """Link a file where it is (nothing is copied); clicking shows it in the file manager."""
        if self.note is None:
            return
        path, _unused = QFileDialog.getOpenFileName(self, _("Link to a file"), dialog_start())
        if path:
            remember_folder(path)
            self.body.insert_file_link(path)

    def insert_web_link(self) -> None:
        selected = self.body.textCursor().selectedText()
        dialog = TextPromptDialog(
            _("Insert web link"), _("Address (http, https or mailto):"), "", self, _("Insert")
        )
        if run_dialog(dialog):
            url = normalize_web_url(dialog.value())
            if url is None:
                QMessageBox.warning(
                    self, _("Link not inserted"), _("Only http(s) and mailto links are allowed.")
                )
                return
            self.body.textCursor().insertText(f"[{selected or url}]({url})")

    def insert_note_link(self, title: str, link_type: str = "related") -> None:
        prefix = "" if link_type == "related" else f"{link_type}::"
        self.body.textCursor().insertText(f"{prefix}[[{title}]]")
        self.body.setFocus()

    def show_mindmap(self) -> None:
        if self.note is None:
            return
        self.tabs.setCurrentIndex(1)
        self.mindmap.ensure_root(self.title.text())
        self.mindmap.setFocus()

    def mindmap_from_links(self) -> None:
        if self.note is None:
            return
        from zettelapp.core.models import MAX_MINDMAP_NODES

        root, left_out = self.window.vault.mindmap_from_links(self.note.id, self.title.text())
        if root is None:
            self.statusMessage.emit(_("This note has no links yet. Link it to other notes first."))
            return
        if (
            self.note.mindmap
            and QMessageBox.question(
                self,
                _("Replace mind map"),
                _("Replace the current mind map with one built from this note's links?"),
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.mindmap.set_mindmap(root)
        self._mindmap_changed(root)
        self.tabs.setCurrentIndex(1)
        if left_out:
            self.statusMessage.emit(
                n_(
                    "Left out {n} link: a mind map holds at most {limit} ideas.",
                    "Left out {n} links: a mind map holds at most {limit} ideas.",
                    left_out,
                ).format(n=left_out, limit=MAX_MINDMAP_NODES)
            )

    def refresh_mindmap_links(self) -> None:
        """Notes went to the Trash or came back: the mind map shows which ideas have one."""
        if self.note is not None and self.note.mindmap:
            live = self.window.vault.live_mindmap(self.note.mindmap)
            self.mindmap.set_mindmap(live, keep_view=True)

    def _mindmap_changed(self, data) -> None:
        if self.note is None:
            return
        self.note.mindmap = data
        self._edited()

    def mindmap_to_notes(self) -> None:
        """One step from mind map to Zettelkasten: ideas become notes linked parent→child."""
        if self.note is None or not self.note.mindmap:
            self.statusMessage.emit(_("This note has no mind map. Add ideas first."))
            return
        vault = self.window.vault
        self.flush()  # what was typed goes first: undoing the run below leaves it
        with vault.acting():  # a batch of its own: Activity ▸ Undo This Batch takes back the run
            created, root = vault.notes_from_mindmap(self.note.mindmap)
            if created:
                self._mindmap_changed(root)  # the notes' ids are written onto the nodes
                self.flush()
        if created:
            self.mindmap.set_mindmap(root)
            self.statusMessage.emit(
                n_(
                    "{n} note created from the mind map.",
                    "{n} notes created from the mind map.",
                    len(created),
                ).format(n=len(created))
            )
            self.openNote.emit(created[0].id)
        else:
            self.statusMessage.emit(_("Every idea in this mind map already has a note."))

    def _export_mindmap(self, kind: str) -> None:
        if self.note is None or not self.note.mindmap:
            self.statusMessage.emit(_("This note has no mind map to export."))
            return
        from zettelapp.core.export import export_mindmap
        from zettelapp.core.security import safe_filename

        filters = {
            "png": _("PNG image (*.png)"),
            "svg": _("SVG image (*.svg)"),
            "mm": _("FreeMind mind map (*.mm)"),
        }
        name = safe_filename(self.title.text() or _("Mind map")) + "." + kind
        path, _unused = QFileDialog.getSaveFileName(
            self, _("Export mind map"), dialog_start(name), filters[kind]
        )
        if not path:
            return
        remember_folder(path)
        if kind == "png":
            self.mindmap.render_image().save(path, "PNG")
        elif kind == "svg":
            self.mindmap.render_svg(path)
        else:
            export_mindmap(self.note.mindmap, path)
        self.window.notify_file(path, _("Mind map exported"))

    # --- picture ------------------------------------------------------------

    def _refresh_picture(self) -> None:
        path = (
            self.window.vault.asset_path(self.note.image) if self.note and self.note.image else None
        )
        self.picture.setVisible(path is not None)
        if path is not None:
            px = QPixmap(str(path)).scaled(
                self.picture.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            self.picture.setPixmap(px)

    def _picture_menu(self, pos) -> None:
        menu = QMenu(self)
        menu.addAction(_("Remove note picture"), self._remove_picture)
        menu.exec(self.picture.mapToGlobal(pos))

    def _remove_picture(self) -> None:
        if self.note:
            self.note.image = ""
            self._refresh_picture()
            self._edited()

    # --- source link --------------------------------------------------------

    def _url_finished(self) -> None:
        text = self.url.text().strip()
        if text and normalize_source_url(text) is None:
            self.statusMessage.emit(
                _("Use an http(s), mailto or zotero:// item link as the source link.")
            )
            self.url.setStyleSheet(
                f"QLineEdit {{ border-bottom: 2px solid {theme.current().danger}; }}"
            )
        else:
            self.url.setStyleSheet("")
            if text:
                self.url.setText(normalize_source_url(text))

    def _open_url(self) -> None:
        url = normalize_source_url(self.url.text())
        if url:
            QDesktopServices.openUrl(QUrl(url))

    # --- flashcards -----------------------------------------------------

    def _refresh_cards(self) -> None:
        self.cards.clear()
        if self.note is None:
            return
        cards = self.window.vault.cards_for(self.note.id)
        for card in cards:
            front = card.front if card.kind == "basic" else card.front.replace("\n", " ")
            text = f"{front}\n→ {card.back}" if card.kind == "basic" else f"{front}"
            badge = "  ·  " + _("from note text") if card.source == "inline" else ""
            item = QListWidgetItem(
                icons.icon("cards"),
                text + ("\n" + (_("Cloze") if card.kind == "cloze" else _("Q&A")) + badge),
            )
            item.setData(Qt.ItemDataRole.UserRole, card)
            self.cards.addItem(item)
        self.tabs.setTabText(
            2, _("Flashcards ({len})").format(len=len(cards)) if cards else _("Flashcards")
        )

    def _selected_card(self) -> Flashcard | None:
        item = self.cards.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def add_card(self) -> None:
        if self.note is None:
            return
        self.flush()
        card = Flashcard(None, self.note.id, "")
        if run_dialog(CardDialog(card, self)):
            self.window.vault.save_card(card)
            self._refresh_cards()
            self.tabs.setCurrentIndex(2)

    def edit_card(self) -> None:
        card = self._selected_card()
        if card is None:
            return
        if card.source == "inline":
            QMessageBox.information(
                self,
                _("Flashcard from text"),
                _("This card comes from the note text (Q:/A: or {{c1::…}}). Edit it there."),
            )
            return
        if run_dialog(CardDialog(card, self)):
            self.window.vault.save_card(card)
            self._refresh_cards()

    def delete_card(self) -> None:
        card = self._selected_card()
        if card is None or card.source == "inline":
            return
        if (
            QMessageBox.question(self, _("Delete flashcard"), _("Delete this flashcard?"))
            == QMessageBox.StandardButton.Yes
        ):
            self.window.vault.delete_card(card.id)
            self._refresh_cards()

    # --- more menu ----------------------------------------------------------

    def _build_more_menu(self) -> None:
        m = self.more_menu
        m.addAction(icons.icon("copy"), _("Copy note link"), self._copy_link)
        m.addAction(
            icons.icon("copy"),
            _("Copy note ID"),
            lambda: QGuiApplication.clipboard().setText(self.note.id if self.note else ""),
        )
        m.addSeparator()
        m.addAction(
            icons.icon("graph"),
            _("Show in graph"),
            lambda: self.window.show_local_graph(self.note.id if self.note else None),
        )
        m.addAction(
            icons.icon("export"),
            _("Export this note and its links…"),
            lambda: self.window.export_dialog("subgraph"),
        )
        m.addAction(
            icons.icon("review"),
            _("Quiz on this note's neighbourhood"),
            lambda: self.window.quiz_current(),
        )
        m.addAction(
            icons.icon("chat"), _("Ask about this note…"), lambda: self.window.ask_about_current()
        )

    def _copy_link(self) -> None:
        if self.note:
            inside = self.window.vault.link_text(self.note.id, self.title.text())
            QGuiApplication.clipboard().setText(f"[[{inside}]]")
            self.statusMessage.emit(_("Copied a [[link]] to this note."))
