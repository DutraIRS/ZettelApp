"""The note list: search, tag filter, sorting and the Trash."""

from __future__ import annotations

from datetime import date, datetime
from functools import lru_cache

from PySide6.QtCore import (
    QAbstractListModel,
    QEvent,
    QItemSelectionModel,
    QModelIndex,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QListView,
    QMenu,
    QStyle,
    QStyledItemDelegate,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from zettelapp import settings
from zettelapp.core.adaptive import FeedbackModel
from zettelapp.core.models import Note
from zettelapp.core.proximity import MeaningIndex, link_closeness
from zettelapp.core.search import hybrid_search
from zettelapp.core.storage import Vault, split_query
from zettelapp.core.textutil import Snippets, fold
from zettelapp.i18n import _, n_
from zettelapp.ui import icons, theme
from zettelapp.ui.widgets import (
    ElidedComboBox,
    SearchBox,
    accent_button,
    label,
    tool_button,
)
from zettelapp.ui.workers import run_task

ROW_HEIGHT = 78


def spoken_details(row: dict) -> str:
    """The rest of a note's row, as a screen reader reads it after the title: why a search
    found it, its date, the start of its text, its tags, links, cards and alarm."""
    parts = []
    if row.get("meaning"):
        parts.append(_("≈ similar meaning").replace("≈", "").strip())
    parts += [row["date"], row["snippet"] or _("No text")]
    if row["tags"]:
        parts.append(" ".join("#" + tag for tag in row["tags"]))
    if row["links"]:
        parts.append(n_("{n} link", "{n} links", row["links"]).format(n=row["links"]))
    if row["cards"]:
        parts.append(n_("{n} card", "{n} cards", row["cards"]).format(n=row["cards"]))
    if row.get("alarm"):
        parts.append(_("Alarm"))
    text = ""
    for part in filter(None, parts):
        if text:  # a full stop between the parts, but not after one the text ends with
            text += " " if text[-1] in ".!?…。！？" else ". "
        text += part
    return text


class NoteListModel(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.rows: list[dict] = []

    def rowCount(self, parent: QModelIndex | None = None) -> int:  # noqa: N802
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return row["title"]
        if role == Qt.ItemDataRole.UserRole:
            return row
        if role == Qt.ItemDataRole.AccessibleTextRole:
            return row["title"]  # a screen reader names the row by its title, as eyes scan it
        if role == Qt.ItemDataRole.AccessibleDescriptionRole:
            return spoken_details(row)
        if role == Qt.ItemDataRole.ToolTipRole and row.get("meaning"):
            return _(
                "Found by semantic search: by what the note means, not by the words you typed."
            )
        return None

    def set_rows(self, rows: list[dict]) -> None:
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()


class NoteDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(200, ROW_HEIGHT)

    def paint(self, painter: QPainter, option, index) -> None:
        t = theme.current()
        row = index.data(Qt.ItemDataRole.UserRole)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(option.rect).adjusted(6, 2, -6, -2)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        if selected or hovered:
            path = QPainterPath()
            path.addRoundedRect(rect, 6, 6)
            painter.fillPath(path, t.q("accent_subtle") if selected else t.q("hover"))
        if selected:  # the Windows 11 selection "pill"
            pill = QPainterPath()
            pill.addRoundedRect(QRectF(rect.left(), rect.center().y() - 9, 3, 18), 1.5, 1.5)
            painter.fillPath(pill, t.q("accent"))
        inner = rect.adjusted(14, 9, -10, -8)
        thumb = _thumbnail(row.get("image"))
        if thumb is not None:
            side = 48
            target = QRectF(rect.left() + 14, rect.center().y() - side / 2, side, side)
            clip = QPainterPath()
            clip.addRoundedRect(target, 8, 8)
            painter.save()
            painter.setClipPath(clip)
            painter.drawPixmap(target.toRect(), thumb)
            painter.restore()
            painter.setPen(QPen(t.q("border"), 1))
            painter.drawPath(clip)
            inner = inner.adjusted(side + 10, 0, 0, 0)
        title_font = theme.ui_font(10.5, theme.QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.setPen(t.q("text"))
        metrics = QFontMetrics(title_font)
        date = row["date"]
        date_font = theme.ui_font(8.5)
        date_width = QFontMetrics(date_font).horizontalAdvance(date)
        title = metrics.elidedText(
            row["title"], Qt.TextElideMode.ElideRight, int(inner.width() - date_width - 10)
        )
        painter.drawText(
            QRectF(inner.left(), inner.top(), inner.width(), metrics.height()),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            title,
        )
        painter.setFont(date_font)
        painter.setPen(t.q("text_muted"))
        painter.drawText(
            QRectF(inner.left(), inner.top(), inner.width(), metrics.height()),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            date,
        )
        body_font = theme.ui_font(9)
        painter.setFont(body_font)
        painter.setPen(t.q("text_secondary"))
        body_metrics = QFontMetrics(body_font)
        text = body_metrics.elidedText(
            row["snippet"] or _("No text"), Qt.TextElideMode.ElideRight, int(inner.width())
        )
        painter.drawText(
            QRectF(
                inner.left(),
                inner.top() + metrics.height() + 3,
                inner.width(),
                body_metrics.height(),
            ),
            Qt.AlignmentFlag.AlignLeft,
            text,
        )
        extras = []
        if row["tags"]:
            extras.append("  ".join("#" + tag for tag in row["tags"][:4]))
        if row["links"]:
            extras.append(n_("{n} link", "{n} links", row["links"]).format(n=row["links"]))
        if row["cards"]:
            extras.append(n_("{n} card", "{n} cards", row["cards"]).format(n=row["cards"]))
        foot_rect = QRectF(
            inner.left(),
            inner.bottom() - QFontMetrics(date_font).height(),
            inner.width(),
            QFontMetrics(date_font).height(),
        )
        if row.get("alarm"):
            icon_size = 14
            icons.icon("alarm", t.accent, icon_size).paint(
                painter,
                int(foot_rect.right() - icon_size),
                int(foot_rect.center().y() - icon_size / 2),
                icon_size,
                icon_size,
            )
            foot_rect.setWidth(foot_rect.width() - icon_size - 4)
        painter.setFont(date_font)
        foot_metrics = QFontMetrics(date_font)
        foot = "  ·  ".join(extras)
        if row.get("meaning"):  # only semantic search found it: say why it is in the list
            mark = _("≈ similar meaning")
            painter.setPen(t.q("accent"))
            painter.drawText(foot_rect, Qt.AlignmentFlag.AlignLeft, mark)
            foot_rect.setLeft(foot_rect.left() + foot_metrics.horizontalAdvance(mark))
            foot = "  ·  " + foot if foot else ""
        painter.setPen(t.q("text_muted"))
        foot = foot_metrics.elidedText(foot, Qt.TextElideMode.ElideRight, int(foot_rect.width()))
        painter.drawText(foot_rect, Qt.AlignmentFlag.AlignLeft, foot)
        painter.restore()


@lru_cache(maxsize=256)
def _thumbnail(path: str | None) -> QPixmap | None:
    """A square, centre-cropped 48 px preview (at 2x for sharp edges), or None."""
    if not path:
        return None
    image = QImage(path)
    if image.isNull():
        return None
    side = min(image.width(), image.height())
    image = image.copy((image.width() - side) // 2, (image.height() - side) // 2, side, side)
    return QPixmap.fromImage(
        image.scaled(
            96, 96, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
    )


@lru_cache(maxsize=50_000)  # the list is rebuilt after every save
def _date_seen_on(iso: str, today: date) -> str:
    try:
        when = datetime.fromisoformat(iso).astimezone()
    except ValueError:
        return ""
    if when.date() == today:
        return when.strftime("%H:%M")
    if when.year == today.year:
        return when.strftime("%d %b")
    return when.strftime("%d %b %Y")


def _short_date(iso: str, today: date | None = None) -> str:
    return _date_seen_on(iso, today or date.today())


class NoteListPanel(QWidget):
    ontologyRequested = Signal()
    semanticRequested = Signal(str)  # the search words
    noteSelected = Signal(str)
    newNoteRequested = Signal()
    linkToCurrent = Signal(str, str)
    showInGraph = Signal(str)
    exportFrom = Signal(str)
    # Note actions carry every selected note (Ctrl/Shift+click, Shift+arrows select several).
    trashRequested = Signal(list)
    restoreRequested = Signal(list)
    purgeRequested = Signal(list)
    duplicateRequested = Signal(list)
    emptyTrashRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ListPane")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.vault: Vault | None = None
        self.trash_mode = False
        self.link_types: list = []
        self._signals: dict[str, dict[str, float]] = {}  # why each search result was found
        self._semantic_words = ""  # the words the semantic scores were asked for
        self._semantic_scores: dict[str, float] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 14, 6, 8)
        layout.setSpacing(8)
        head = QHBoxLayout()
        head.setContentsMargins(6, 0, 4, 0)
        self.heading = label(_("Notes"), "heading")
        head.addWidget(self.heading)
        self.count = label("", "caption")
        head.addWidget(self.count, 1)
        self.new_button = accent_button(_("New"), self.newNoteRequested.emit, "add")
        self.new_button.setToolTip(_("New note (Ctrl+N)"))
        head.addWidget(self.new_button)
        layout.addLayout(head)
        self.search = SearchBox(_("Search notes (Ctrl+F) · tag:name filters"))
        layout.addWidget(self.search)
        filters = QHBoxLayout()
        self.tag_filter = ElidedComboBox()
        self.tag_filter.setAccessibleName(_("Filter by tag"))
        # Long tags mustn't widen the list.
        self.tag_filter.setMinimumContentsLength(6)
        self.tag_filter.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.tag_options = tool_button("relationship", _("Tag options"))
        self.tag_options.setProperty("noindicator", True)
        self.tag_options.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        tag_menu = QMenu(self.tag_options)
        self.related_tags = tag_menu.addAction(_("Also find notes with related tags"))
        self.related_tags.setCheckable(True)
        tag_menu.addAction(_("Manage tag ontology…"), self.ontologyRequested.emit)
        self.tag_options.setMenu(tag_menu)
        # The order is a menu behind an icon, like the tag options: as a list of words it
        # left no room for "All tags" in most languages.
        self.sort_key = "modified"
        # Closeness to the open note: who it is (the anchor), the LSA index of the vault
        # (rebuilt in the background after edits) and the scores for the anchor.
        self.anchor: str | None = None
        self._picked: str | None = None  # the note the list is opening right now
        self._meaning = None
        self._meaning_generation = -1
        self._meaning_busy = False
        # Remembered per note, so that a reload works out only what changed.
        self._snippets = Snippets()
        self._words: dict = {}  # embed_notes()'s memory for the meaning index
        self._closeness: dict[str, float] = {}
        self._anchor_timer = QTimer(self, singleShot=True, interval=300, timeout=self._anchor_moved)
        self.sort_button = tool_button("sort", "")
        self.sort_button.setAccessibleName(_("Sort notes"))
        self.sort_button.setProperty("noindicator", True)
        self.sort_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        sort_menu = QMenu(self.sort_button)
        orders = QActionGroup(sort_menu)
        for text, key in (
            (_("Last edited"), "modified"),
            (_("Created"), "created"),
            (_("Title"), "title"),
            (_("Most linked"), "links"),
            (_("Closest in meaning to the open note"), "meaning"),
            (_("Fewest links away from the open note"), "distance"),
        ):
            if key == "meaning":
                sort_menu.addSeparator()
            action = sort_menu.addAction(text)
            action.setData(key)
            action.setCheckable(True)
            orders.addAction(action)
        orders.triggered.connect(self._sort_chosen)
        self.sort_button.setMenu(sort_menu)
        chosen = settings.get(settings.NOTES_SORT)
        self._show_sort(
            next((a for a in orders.actions() if a.data() == chosen), orders.actions()[0])
        )
        filters.addWidget(self.tag_filter, 1)
        filters.addWidget(self.tag_options)
        filters.addWidget(self.sort_button)
        layout.addLayout(filters)
        self.model = NoteListModel()
        self.view = QListView()
        self.view.setModel(self.model)
        self.view.setItemDelegate(NoteDelegate(self.view))
        self.view.setMouseTracking(True)
        self.view.setUniformItemSizes(True)
        self.view.setAccessibleName(_("Notes"))
        self.view.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.view.setSelectionMode(QListView.SelectionMode.ExtendedSelection)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._menu)
        self.view.installEventFilter(self)  # Delete trashes the selected notes
        self.view.selectionModel().currentChanged.connect(self._current_changed)
        layout.addWidget(self.view, 1)
        foot = QHBoxLayout()
        self.trash_button = tool_button(
            "trash", _("Show the Trash"), self.toggle_trash, checkable=True, text=_("Trash")
        )
        foot.addWidget(self.trash_button)
        foot.addStretch(1)
        self.empty_trash = tool_button(
            "delete",
            _("Permanently delete everything in the Trash"),
            self.emptyTrashRequested.emit,
            text=_("Empty Trash"),
        )
        self.empty_trash.setVisible(False)
        foot.addWidget(self.empty_trash)
        layout.addLayout(foot)
        self._timer = QTimer(self, singleShot=True, interval=180, timeout=self.refresh)
        self.search.textChanged.connect(lambda _unused: self._timer.start())
        self.tag_filter.currentIndexChanged.connect(lambda _unused: self.refresh())
        self.related_tags.toggled.connect(lambda _unused: self._related_toggled())

    def set_vault(self, vault: Vault | None) -> None:
        """Show *vault*'s notes, or none: a closing vault is let go first, so neither a pending
        reorder nor a similarity index still being built reads it once it is closed."""
        self._anchor_timer.stop()
        self.vault = vault
        self.anchor, self._meaning, self._meaning_generation = None, None, -1
        self._snippets, self._words = Snippets(), {}
        self.forget_semantic_scores()
        self.refresh_tags()
        self.refresh()

    def refresh_tags(self) -> None:
        current = self.tag_filter.currentData()
        self.tag_filter.blockSignals(True)
        self.tag_filter.clear()
        self.tag_filter.addItem(icons.icon("tag"), _("All tags"), None)
        if self.vault:
            related = self.related_tags.isChecked()
            for tag, n in self.vault.tag_filter_counts(related):
                self.tag_filter.addItem(f"#{tag}  ({n})", tag)
        self.tag_filter.setCurrentIndex(max(0, self.tag_filter.findData(current)))
        self.tag_filter.blockSignals(False)

    def _related_toggled(self) -> None:
        self.refresh_tags()
        self.refresh()

    def _show_sort(self, action: QAction) -> None:
        action.setChecked(True)
        self.sort_key = action.data()
        self.sort_button.setToolTip(_("Sort notes: {order}").format(order=action.text()))

    def _sort_chosen(self, action: QAction) -> None:
        self._show_sort(action)
        settings.put(settings.NOTES_SORT, action.data())
        self.refresh()

    # --- closeness to the open note -----------------------------------------------

    def set_anchor(self, note_id: str | None) -> None:
        """The note the list is ordered around when sorting by closeness."""
        if note_id == self.anchor:
            return
        self.anchor = note_id
        if self.sort_key in ("meaning", "distance"):
            # A moment later, so stepping through notes with the arrow keys doesn't reorder
            # on every step, and Shift/Ctrl+click has extended the selection first.
            self._anchor_timer.start()

    def _anchor_moved(self) -> None:
        # Not while several notes are picked: reordering would lose the selection.
        if len(self.view.selectionModel().selectedIndexes()) <= 1:
            self.refresh()

    def _closeness_for(self, notes: dict[str, Note]) -> dict[str, float]:
        """Scores for the anchor, by the current order; stale meanings until the index
        catches up with the latest edits, so editing doesn't make the list jump around."""
        if self.anchor is None or self.vault is None:
            return {}
        if self.sort_key == "distance":
            return link_closeness(self.anchor, self.vault.all_links())
        if self._meaning_generation != self.vault.generation and not self._meaning_busy:
            self._rebuild_meaning(list(notes.values()))
        return self._meaning.closeness(self.anchor) if self._meaning is not None else {}

    def _rebuild_meaning(self, notes: list[Note]) -> None:
        self._meaning_busy = True
        vault, generation = self.vault, self.vault.generation

        def done(index) -> None:
            self._meaning_busy = False
            if vault is not self.vault:
                return
            self._meaning, self._meaning_generation = index, generation
            if self.sort_key == "meaning":
                self.refresh()

        def failed(_message) -> None:
            self._meaning_busy = False
            self._meaning_generation = generation  # don't retry until the next edit

        run_task(MeaningIndex, notes, self._words, on_done=done, on_error=failed)

    def toggle_trash(self) -> None:
        self.trash_mode = self.trash_button.isChecked()
        self.heading.setText(_("Trash") if self.trash_mode else _("Notes"))
        self.new_button.setVisible(not self.trash_mode)
        self.empty_trash.setVisible(self.trash_mode)
        self.refresh()

    def _matching_ids(self, query: str, words: str, notes: dict[str, Note]) -> list[str]:
        """The notes the search matches: ranked by meaning and words when it has words, as the
        vault finds them when it has only filters (tag:, link:…), and all of them without one."""
        if words:
            return self._ranked_ids(query, words, notes)
        if not query:
            return list(notes)
        found = self.vault.search(
            query,
            include_deleted=self.trash_mode,
            include_related_tags=self.related_tags.isChecked(),
        )
        return [i for i in found if i in notes]

    def refresh(self) -> None:
        if self.vault is None:
            self.model.set_rows([])
            return
        selected = self.current_id()
        query = self.search.text().strip()
        tag = self.tag_filter.currentData()
        if tag:
            query += f" tag:{tag}"
        notes = {
            n.id: n
            for n in self.vault.all_notes(include_deleted=True)
            if n.deleted == self.trash_mode
        }
        words = split_query(query)[0]
        self._signals = {}
        ids = self._matching_ids(query, words, notes)
        degree: dict[str, int] = {}
        for l in self.vault.all_links():
            degree[l.src] = degree.get(l.src, 0) + 1
            degree[l.dst] = degree.get(l.dst, 0) + 1
        cards = self.vault.card_counts()
        key = self.sort_key
        near = key in ("meaning", "distance")
        closeness = self._closeness_for(notes) if near and not self.trash_mode else {}
        if near and not closeness:
            key = "modified"  # no open note (or not indexed yet): newest first
        # A search keeps its own ranking unless an order was chosen on purpose.
        if not query.strip() or key not in ("modified", "meaning", "distance"):
            if near and closeness:
                # The open note first, then the closest; the rest by last edit.
                ids.sort(key=lambda i: notes[i].modified, reverse=True)
                ids.sort(key=lambda i: (i != self.anchor, -closeness.get(i, -2.0)))
            else:
                sorters = {
                    "modified": lambda i: notes[i].modified,
                    "created": lambda i: notes[i].created,
                    "title": lambda i: fold(notes[i].display_title),
                    "links": lambda i: degree.get(i, 0),
                }
                ids.sort(key=sorters[key], reverse=key in ("modified", "created", "links"))
        rows = [
            {
                "id": i,
                "title": notes[i].display_title,
                "snippet": self._snippets.around(i, notes[i].body, words, 160),
                "date": _short_date(notes[i].modified),
                "tags": notes[i].tags,
                "links": degree.get(i, 0),
                "cards": cards.get(i, 0),
                "alarm": bool(notes[i].alarm),
                "image": self._image_path(notes[i].image),
                "meaning": set(self._signals.get(i, ())) == {"semantic"},
            }
            for i in ids
        ]
        self.model.set_rows(rows)
        total = len(notes)
        self.count.setText(
            _("{shown} of {total}").format(shown=len(rows), total=total)
            if len(rows) != total
            else str(total)
        )
        if selected:
            self.select(selected, emit=False)

    def _ranked_ids(self, query: str, words: str, notes: dict[str, Note]) -> list[str]:
        weights = settings.search_weights()
        if settings.get(settings.SEARCH_ADAPTIVE_ENABLED):
            model = FeedbackModel.from_json(settings.get(settings.SEARCH_ADAPTIVE_STATE))
            weights = model.adjust(weights)
        semantic = (
            settings.get(settings.SEARCH_SEMANTIC_ENABLED)
            and weights["semantic"] > 0
            and not self.trash_mode
        )
        if semantic and words != self._semantic_words:
            self._semantic_words, self._semantic_scores = words, {}
            self.semanticRequested.emit(words)
        results = hybrid_search(
            self.vault,
            query,
            notes.values(),
            weights,
            self._semantic_scores if semantic else None,
            self.related_tags.isChecked(),
            self.trash_mode,
        )
        self._signals = {r.note_id: r.signals for r in results}
        return [r.note_id for r in results]

    def set_semantic_scores(self, words: str, scores: dict[str, float]) -> None:
        """The semantic scores have arrived; they count only if the search is still the same."""
        if words == self._semantic_words:
            self._semantic_scores = scores
            self.refresh()

    def forget_semantic_scores(self) -> None:
        self._semantic_words, self._semantic_scores = "", {}

    def _record_feedback(self, note_id: str, relevant: bool) -> None:
        model = FeedbackModel.from_json(settings.get(settings.SEARCH_ADAPTIVE_STATE))
        model.update(self._signals.get(note_id, {}), relevant)
        settings.put(settings.SEARCH_ADAPTIVE_STATE, model.to_json())
        self.refresh()

    def _image_path(self, asset: str) -> str | None:
        path = self.vault.asset_path(asset) if asset and self.vault else None
        return str(path) if path else None

    def selected_ids(self) -> list[str]:
        """The selected notes in list order (the current note when nothing is selected)."""
        rows = sorted(index.row() for index in self.view.selectionModel().selectedIndexes())
        ids = [self.model.rows[row]["id"] for row in rows if row < len(self.model.rows)]
        current = self.current_id()
        return ids or ([current] if current else [])

    def _emit_for_selection(self, signal) -> None:
        if ids := self.selected_ids():
            signal.emit(ids)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if (
            watched is self.view
            and event.type() == QEvent.Type.KeyPress
            and event.key() == Qt.Key.Key_Delete
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
        ):
            self._delete_selected()
            return True
        return super().eventFilter(watched, event)

    def _delete_selected(self) -> None:
        self._emit_for_selection(self.purgeRequested if self.trash_mode else self.trashRequested)

    def current_id(self) -> str | None:
        index = self.view.currentIndex()
        return index.data(Qt.ItemDataRole.UserRole)["id"] if index.isValid() else None

    def select(self, note_id: str | None, emit: bool = True) -> None:
        if note_id is not None and note_id == self._picked == self.current_id():
            return  # opening what was just picked here: Ctrl or Shift may be choosing several
        for row, data in enumerate(self.model.rows):
            if data["id"] == note_id:
                index = self.model.index(row)
                self.view.selectionModel().blockSignals(not emit)
                # Just this note: view.setCurrentIndex would extend the selection while Shift or
                # Ctrl happens to be held, and opening a note isn't picking several.
                self.view.selectionModel().setCurrentIndex(
                    index, QItemSelectionModel.SelectionFlag.ClearAndSelect
                )
                self.view.selectionModel().blockSignals(False)
                self.view.scrollTo(index)
                self.view.viewport().update()
                return
        self.view.clearSelection()

    def _current_changed(self, current, _previous) -> None:
        if current.isValid():
            self._picked = current.data(Qt.ItemDataRole.UserRole)["id"]
            try:
                self.noteSelected.emit(self._picked)
            finally:
                self._picked = None

    def _menu(self, pos) -> None:
        index = self.view.indexAt(pos)
        if not index.isValid():
            return
        note_id = index.data(Qt.ItemDataRole.UserRole)["id"]
        if not self.view.selectionModel().isSelected(index):  # right-click outside the selection
            self.view.setCurrentIndex(index)
        ids = self.selected_ids()
        menu = QMenu(self)
        if len(ids) > 1:
            n = len(ids)
            if self.trash_mode:
                menu.addAction(
                    icons.icon("restore"),
                    n_("Restore {n} note", "Restore {n} notes", n).format(n=n),
                    lambda: self.restoreRequested.emit(ids),
                )
                menu.addAction(
                    icons.icon("delete"),
                    n_("Delete {n} note permanently…", "Delete {n} notes permanently…", n).format(
                        n=n
                    ),
                    lambda: self.purgeRequested.emit(ids),
                )
            else:
                menu.addAction(
                    icons.icon("copy"),
                    n_("Duplicate {n} note", "Duplicate {n} notes", n).format(n=n),
                    lambda: self.duplicateRequested.emit(ids),
                )
                menu.addSeparator()
                menu.addAction(
                    icons.icon("delete"),
                    n_("Move {n} note to Trash", "Move {n} notes to Trash", n).format(n=n),
                    lambda: self.trashRequested.emit(ids),
                )
        elif self.trash_mode:
            menu.addAction(
                icons.icon("restore"), _("Restore"), lambda: self.restoreRequested.emit(ids)
            )
            menu.addAction(
                icons.icon("delete"),
                _("Delete permanently…"),
                lambda: self.purgeRequested.emit(ids),
            )
        else:
            menu.addAction(icons.icon("open"), _("Open"), lambda: self.noteSelected.emit(note_id))
            link_menu = menu.addMenu(icons.icon("link"), _("Link from the open note as"))
            for lt in self.link_types:
                link_menu.addAction(lt.label, lambda t=lt.id: self.linkToCurrent.emit(note_id, t))
            menu.addAction(
                icons.icon("graph"), _("Show in graph"), lambda: self.showInGraph.emit(note_id)
            )
            menu.addAction(
                icons.icon("export"),
                _("Export with linked notes…"),
                lambda: self.exportFrom.emit(note_id),
            )
            menu.addAction(
                icons.icon("copy"), _("Duplicate"), lambda: self.duplicateRequested.emit(ids)
            )
            if note_id in self._signals and settings.get(settings.SEARCH_ADAPTIVE_ENABLED):
                menu.addSeparator()
                menu.addAction(
                    icons.icon("accept"),
                    _("Relevant result"),
                    lambda: self._record_feedback(note_id, True),
                )
                menu.addAction(
                    icons.icon("cancel"),
                    _("Not a relevant result"),
                    lambda: self._record_feedback(note_id, False),
                )
            menu.addSeparator()
            menu.addAction(
                icons.icon("delete"), _("Move to Trash"), lambda: self.trashRequested.emit(ids)
            )
        menu.exec(self.view.viewport().mapToGlobal(pos))
