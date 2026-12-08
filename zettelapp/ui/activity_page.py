"""The Activity page (Ctrl+6): what AI agents propose, what sync replaced, and the history of
every change to the vault (docs/change-journal.md).

- To approve: changes MCP clients made while *Hold their changes for my approval* is on,
  grouped by session, to approve, reject (with a reason the agent can read) or edit first.
- Conflicts: synced states that replaced an edit made here alongside them: keep theirs, or
  put yours back.
- History: the vault's log, newest first, with *Undo This Batch* and *Copy as Text*.
"""

from __future__ import annotations

import html

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from zettelapp.core.models import Change
from zettelapp.core.storage import VaultError
from zettelapp.core.textutil import normalize_tag
from zettelapp.i18n import N_, _, n_
from zettelapp.ui.history_dialog import diff_html, when, who
from zettelapp.ui.widgets import (
    Splitter,
    accent_button,
    label,
    read_on_one_line,
    run_dialog,
    tool_button,
)

ID_ROLE = Qt.ItemDataRole.UserRole

# What a journal row did, with the note's title (or the link's ends) filled in.
DONE = {
    "note.create": N_("Created «{title}»"),
    "note.edit": N_("Edited «{title}»"),
    "note.trash": N_("Moved «{title}» to the trash"),
    "note.restore": N_("Restored «{title}» from the trash"),
    "note.purge": N_("Deleted a note for good"),
    "link.add": N_("Linked «{src}» → «{dst}» ({type})"),
    "link.remove": N_("Removed the link «{src}» → «{dst}» ({type})"),
    "link.retype": N_("Made the link «{src}» → «{dst}» a {type} link"),
    "link.reverse": N_("Reversed the link «{src}» → «{dst}» ({type})"),
}
FILTERS = [
    (N_("Everyone"), None),
    (N_("You"), "user"),
    (N_("AI agents"), "mcp"),
    (N_("Other devices"), "sync"),
    (N_("Imports"), "import"),
]


class ActivityPage(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.setObjectName("Page")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 18, 24, 18)
        layout.setSpacing(12)
        head = QHBoxLayout()
        head.addWidget(label(_("Activity"), "title"), 1)
        head.addWidget(tool_button("refresh", _("Refresh"), self.refresh, text=_("Refresh")))
        layout.addLayout(head)
        self.tabs = QTabWidget()
        # Counted from the first refresh on; never blank, as a screen reader names the row of
        # tabs after the current one.
        self.tabs.addTab(self._approve_tab(), _("To approve ({n})").format(n=0))
        self.tabs.addTab(self._conflicts_tab(), _("Conflicts ({n})").format(n=0))
        self.tabs.addTab(self._history_tab(), _("History"))
        layout.addWidget(self.tabs, 1)

    @property
    def vault(self):
        return self.window.vault

    # --- names ---------------------------------------------------------------------

    def _titles(self) -> dict[str, str]:
        """Every note's title, the trashed ones too: the log names notes long after they went."""
        return self.vault.titles(include_trashed=True) if self.vault else {}

    def _title(self, note_id: str, titles: dict[str, str]) -> str:
        if note_id in titles:
            return titles[note_id] or _("Untitled")
        pending = self.vault.pending_note(note_id) if self.vault else None
        if pending is not None:
            return (pending.after or {}).get("title") or _("Untitled")
        return note_id

    def _type_label(self, type_id: str) -> str:
        lt = self.vault.link_type_map().get(type_id) if self.vault else None
        return lt.label if lt else type_id

    def describe(self, change: Change, titles: dict[str, str]) -> str:
        """What a change did, in a sentence."""
        if change.action.startswith("link."):
            link = change.after or change.before or {}
            return _(DONE[change.action]).format(
                src=self._title(link.get("src", ""), titles),
                dst=self._title(link.get("dst", ""), titles),
                type=self._type_label(link.get("type", "")),
            )
        if change.target in titles:
            title = self._title(change.target, titles)
        else:  # deleted for good: the change's own snapshot still has the name
            title = (change.after or change.before or {}).get("title") or change.target
        return _(DONE.get(change.action, change.action)).format(title=title)

    # --- to approve -----------------------------------------------------------------

    def _approve_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.addWidget(
            label(
                _(
                    "AI agents connected through MCP proposed these changes. Nothing changes in "
                    "your notes until you approve it; a rejection's reason is shown to the agent."
                ),
                "caption",
                wrap=True,
            )
        )
        split = Splitter(Qt.Orientation.Horizontal)
        self.pending_tree = QTreeWidget()
        self.pending_tree.setHeaderHidden(True)
        self.pending_tree.setAccessibleName(_("Changes to approve"))
        self.pending_tree.currentItemChanged.connect(self._show_pending)
        self.pending_view = QTextBrowser()
        self.pending_view.setAccessibleName(_("The selected change"))
        split.addWidget(self.pending_tree)
        split.addWidget(self.pending_view)
        split.setStretchFactor(1, 1)
        split.setSizes([380, 520])
        lay.addWidget(split, 1)
        self.pending_empty = label(_("Nothing is waiting for your approval."), "secondary")
        lay.addWidget(self.pending_empty)
        row = QHBoxLayout()
        self.approve_button = accent_button(_("Approve Ticked"), self._approve)
        self.reject_button = QPushButton(_("Reject Ticked…"))
        self.reject_button.clicked.connect(self._reject)
        self.edit_button = QPushButton(_("Edit Before Approving…"))
        self.edit_button.clicked.connect(self._edit_pending)
        for b in (self.approve_button, self.reject_button, self.edit_button):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        return tab

    def _fill_pending(self) -> None:
        self.pending_tree.clear()
        pending = self.vault.pending_changes() if self.vault else []
        titles = self._titles()
        groups: dict[str, QTreeWidgetItem] = {}
        for change in pending:
            group = groups.get(change.batch)
            if group is None:
                group = QTreeWidgetItem([f"{who(change)} · {when(change.at)}"])
                group.setFlags(group.flags() | Qt.ItemFlag.ItemIsAutoTristate)
                group.setCheckState(0, Qt.CheckState.Checked)
                groups[change.batch] = group
                self.pending_tree.addTopLevelItem(group)
            after = change.after or {}
            if change.action == "note.create":
                text = _("New note «{title}»").format(title=after.get("title") or _("Untitled"))
            else:
                text = _("Link «{src}» → «{dst}» ({type})").format(
                    src=self._title(after.get("src", ""), titles),
                    dst=self._title(after.get("dst", ""), titles),
                    type=self._type_label(after.get("type", "")),
                )
            item = QTreeWidgetItem(group, [text])
            item.setData(0, ID_ROLE, change.id)
            item.setCheckState(0, Qt.CheckState.Checked)
        self.pending_tree.expandAll()
        empty = not pending
        self.pending_empty.setVisible(empty)
        for b in (self.approve_button, self.reject_button):
            b.setEnabled(not empty)
        first = self.pending_tree.topLevelItem(0)
        self.pending_tree.setCurrentItem(first.child(0) if first else None)
        if empty:
            self.pending_view.clear()
        self.tabs.setTabText(0, _("To approve ({n})").format(n=len(pending)))

    def _ticked(self) -> list[int]:
        ids = []
        for i in range(self.pending_tree.topLevelItemCount()):
            group = self.pending_tree.topLevelItem(i)
            for j in range(group.childCount()):
                item = group.child(j)
                if item.checkState(0) == Qt.CheckState.Checked:
                    ids.append(int(item.data(0, ID_ROLE)))
        return ids

    def _current_pending(self) -> Change | None:
        item = self.pending_tree.currentItem()
        change_id = item.data(0, ID_ROLE) if item else None
        return self.vault.change(int(change_id)) if change_id and self.vault else None

    def _show_pending(self, *_args) -> None:
        change = self._current_pending()
        self.edit_button.setEnabled(change is not None and change.action == "note.create")
        if change is None:  # a batch: what it would do, in a list
            item = self.pending_tree.currentItem()
            rows = [item.child(i).text(0) for i in range(item.childCount())] if item else []
            self.pending_view.setHtml(
                "<ul>" + "".join(f"<li>{html.escape(row)}</li>" for row in rows) + "</ul>"
                if rows
                else ""
            )
            return
        after = change.after or {}
        if change.action == "note.create":
            tags = " ".join(f"#{t}" for t in after.get("tags", []))
            self.pending_view.setHtml(
                f"<h3>{html.escape(after.get('title') or _('Untitled'))}</h3>"
                f"<p>{html.escape(tags)}</p>"
                f'<div style="white-space:pre-wrap">{html.escape(after.get("body", ""))}</div>'
            )
        else:
            titles = self._titles()
            self.pending_view.setHtml(
                "<p>"
                + html.escape(
                    _("Link «{src}» → «{dst}» ({type})").format(
                        src=self._title(after.get("src", ""), titles),
                        dst=self._title(after.get("dst", ""), titles),
                        type=self._type_label(after.get("type", "")),
                    )
                )
                + "</p>"
            )

    def _approve(self) -> None:
        done: set[int] = set()
        try:
            for change_id in self._ticked():
                if change_id not in done:  # approving a link may have approved its note
                    done.update(self.vault.approve_change(change_id))
        except VaultError as exc:
            QMessageBox.warning(self, _("Activity"), str(exc))
        self.window.vault_changed_elsewhere()
        self.window.statusBar().showMessage(
            n_("{n} change approved.", "{n} changes approved.", len(done)).format(n=len(done)),
            5000,
        )

    def _reject(self) -> None:
        ticked = self._ticked()
        if not ticked:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle(_("Reject Ticked…").rstrip("…"))
        dialog.setMinimumWidth(440)
        lay = QVBoxLayout(dialog)
        lay.addWidget(
            label(_("Why? The agent sees your reason, so it can do better (optional)."), wrap=True)
        )
        reason = QLineEdit()
        lay.addWidget(reason)
        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        box.accepted.connect(dialog.accept)
        box.rejected.connect(dialog.reject)
        lay.addWidget(box)
        if not run_dialog(dialog):
            return
        text = reason.text().strip()
        done: set[int] = set()
        for change_id in ticked:
            if change_id not in done:
                try:
                    done.update(self.vault.reject_change(change_id, text))
                except VaultError:
                    continue  # already rejected along with its note
        self.refresh()
        self.window.update_activity_badge()

    def _edit_pending(self) -> None:
        change = self._current_pending()
        if change is None or change.action != "note.create":
            return
        after = change.after or {}
        dialog = QDialog(self)
        dialog.setWindowTitle(_("Edit Before Approving…").rstrip("…"))
        dialog.resize(620, 480)
        form = QFormLayout(dialog)
        title = QLineEdit(after.get("title", ""))
        tags = QLineEdit(" ".join(after.get("tags", [])))
        body = QPlainTextEdit(after.get("body", ""))
        form.addRow(_("Title"), title)
        form.addRow(_("Tags"), tags)
        form.addRow(body)
        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        box.accepted.connect(dialog.accept)
        box.rejected.connect(dialog.reject)
        form.addRow(box)
        if not run_dialog(dialog):
            return
        cleaned = sorted({t for t in (normalize_tag(x) for x in tags.text().split()) if t})
        self.vault.update_proposal(
            change.id,
            {"title": title.text().strip(), "body": body.toPlainText(), "tags": cleaned},
        )
        self.refresh()

    # --- conflicts ------------------------------------------------------------------

    def _conflicts_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        lay.addWidget(
            label(
                _(
                    "Another device changed these notes while they were being edited here. Its "
                    "edit was the later one, so it won on every device. Keep it, or put yours "
                    "back. The comparison goes from your edit to theirs."
                ),
                "caption",
                wrap=True,
            )
        )
        split = Splitter(Qt.Orientation.Horizontal)
        self.conflict_list = QListWidget()
        self.conflict_list.setSpacing(4)
        self.conflict_list.setAccessibleName(_("Conflicts"))
        self.conflict_list.currentRowChanged.connect(self._show_conflict)
        self.conflict_view = QTextBrowser()
        self.conflict_view.setAccessibleName(_("Your edit compared with theirs"))
        split.addWidget(self.conflict_list)
        split.addWidget(self.conflict_view)
        split.setStretchFactor(1, 1)
        split.setSizes([320, 580])
        lay.addWidget(split, 1)
        self.conflicts_empty = label(_("No conflicts."), "secondary")
        lay.addWidget(self.conflicts_empty)
        row = QHBoxLayout()
        self.keep_mine = QPushButton(_("Keep Mine"))
        self.keep_mine.clicked.connect(lambda: self._resolve(True))
        self.keep_theirs = QPushButton(_("Keep Theirs"))
        self.keep_theirs.clicked.connect(lambda: self._resolve(False))
        row.addWidget(self.keep_mine)
        row.addWidget(self.keep_theirs)
        row.addStretch(1)
        lay.addLayout(row)
        return tab

    def _fill_conflicts(self) -> None:
        self.conflict_list.clear()
        self.conflict_rows = self.vault.conflicts() if self.vault else []
        titles = self._titles()
        for change in self.conflict_rows:
            title = self._title(change.target, titles)
            item = read_on_one_line(QListWidgetItem(f"{when(change.at)}\n{title}"))
            self.conflict_list.addItem(item)
        empty = not self.conflict_rows
        self.conflicts_empty.setVisible(empty)
        self.keep_mine.setEnabled(not empty)
        self.keep_theirs.setEnabled(not empty)
        if empty:
            self.conflict_view.clear()
        else:
            self.conflict_list.setCurrentRow(0)
        self.tabs.setTabText(1, _("Conflicts ({n})").format(n=len(self.conflict_rows)))

    def _theirs(self, change: Change) -> dict:
        """The synced state: the note as the conflicting change left it."""
        for c, state in self.vault.note_versions(change.target):
            if c.id == change.id:
                return state
        return {}

    def _show_conflict(self, row: int) -> None:
        if not 0 <= row < len(self.conflict_rows):
            return
        change = self.conflict_rows[row]
        mine, theirs = change.before or {}, self._theirs(change)
        self.conflict_view.setHtml(
            f'<div style="white-space:pre-wrap">'
            f"{diff_html(mine.get('body', ''), theirs.get('body', ''))}</div>"
        )

    def _resolve(self, keep_mine: bool) -> None:
        row = self.conflict_list.currentRow()
        if not 0 <= row < len(self.conflict_rows):
            return
        try:
            self.vault.resolve_conflict(self.conflict_rows[row].id, keep_mine)
        except VaultError as exc:
            QMessageBox.warning(self, _("Conflicts"), str(exc))
        self.window.vault_changed_elsewhere()

    # --- history --------------------------------------------------------------------

    def _history_tab(self) -> QWidget:
        tab = QWidget()
        lay = QVBoxLayout(tab)
        top = QHBoxLayout()
        self.history_filter = QComboBox()
        self.history_filter.setAccessibleName(_("Show changes by"))
        for text, actor in FILTERS:
            self.history_filter.addItem(_(text), actor)
        self.history_filter.currentIndexChanged.connect(self._fill_history)
        top.addWidget(label(_("Show changes by")))
        top.addWidget(self.history_filter)
        top.addStretch(1)
        lay.addLayout(top)
        self.history_tree = QTreeWidget()
        self.history_tree.setHeaderLabels([_("When"), _("Who"), _("What")])
        self.history_tree.setRootIsDecorated(False)
        self.history_tree.setAccessibleName(_("History"))
        self.history_tree.itemDoubleClicked.connect(self._open_from_history)
        self.history_tree.currentItemChanged.connect(self._history_selected)
        lay.addWidget(self.history_tree, 1)
        row = QHBoxLayout()
        self.undo_button = QPushButton(_("Undo This Batch…"))
        self.undo_button.setToolTip(
            _(
                "Undo every change made together with this one: an agent's session, an "
                "import, a sync round"
            )
        )
        self.undo_button.clicked.connect(self._undo_batch)
        copy = QPushButton(_("Copy as Text"))
        copy.clicked.connect(self._copy_history)
        row.addWidget(self.undo_button)
        row.addWidget(copy)
        row.addStretch(1)
        lay.addLayout(row)
        return tab

    def _fill_history(self, *_args) -> None:
        self.history_tree.clear()
        if not self.vault:
            return
        actor = self.history_filter.currentData()
        rows = self.vault.changes(status=("applied", "reverted"), actor=actor, limit=1000)
        titles = self._titles()
        for change in rows:
            what = self.describe(change, titles)
            if change.status == "reverted":
                what += " · " + _("undone")
            if change.flag:
                what += " · " + _("conflict")
            item = QTreeWidgetItem([when(change.at), who(change), what])
            item.setData(0, ID_ROLE, change.id)
            item.setData(1, ID_ROLE, change.batch)
            item.setData(2, ID_ROLE, change.target)
            self.history_tree.addTopLevelItem(item)
        for column in (0, 1):
            self.history_tree.resizeColumnToContents(column)
        self._history_selected()

    def _history_selected(self, *_args) -> None:
        item = self.history_tree.currentItem()
        self.undo_button.setEnabled(
            item is not None
            and bool(self.vault.changes(status="applied", batch=item.data(1, ID_ROLE), limit=1))
        )

    def _open_from_history(self, item: QTreeWidgetItem) -> None:
        target = item.data(2, ID_ROLE) or ""
        note_id = target.split(">")[0]
        if self.vault and self.vault.note_exists(note_id, include_deleted=True):
            self.window.open_note(note_id)

    def _undo_batch(self) -> None:
        item = self.history_tree.currentItem()
        if item is None:
            return
        batch = item.data(1, ID_ROLE)
        count = len(self.vault.changes(status="applied", batch=batch, limit=100_000))
        answer = QMessageBox.question(
            self,
            _("Undo This Batch…").rstrip("…"),
            n_(
                "Undo {n} change made together with this one? Notes it created go to the trash, "
                "edited notes get their earlier text back (later edits stay in their history), "
                "and links come and go back.",
                "Undo {n} changes made together with this one? Notes they created go to the "
                "trash, edited notes get their earlier text back (later edits stay in their "
                "history), and links come and go back.",
                count,
            ).format(n=count),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.vault.revert_batch(batch)
        self.window.vault_changed_elsewhere()

    def _copy_history(self) -> None:
        lines = []
        for i in range(self.history_tree.topLevelItemCount()):
            item = self.history_tree.topLevelItem(i)
            lines.append(f"[{item.text(0)}] {item.text(1)}: {item.text(2)}")
        QGuiApplication.clipboard().setText("\n".join(lines))
        self.window.statusBar().showMessage(_("History copied."), 4000)

    # --- refresh --------------------------------------------------------------------

    def refresh(self) -> None:
        self._fill_pending()
        self._fill_conflicts()
        self._fill_history()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self.refresh()
