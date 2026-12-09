"""A note's history (Edit ▸ Note History…): its versions, what each change did, and
putting an earlier version back (docs/change-journal.md)."""

from __future__ import annotations

import html
from datetime import datetime

from PySide6.QtCore import QDateTime, QLocale, Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from zettelapp.core.activity import RESTORED_FIELDS, version_label
from zettelapp.core.history import field_changes, word_diff
from zettelapp.core.models import Change
from zettelapp.core.storage import Vault, VaultError
from zettelapp.i18n import _
from zettelapp.ui import theme
from zettelapp.ui.widgets import Splitter, label, read_on_one_line


def who(change: Change) -> str:
    """Who made a change, as the history says it."""
    if change.actor == "user":
        return _("You")
    if change.actor == "mcp":
        return change.via or _("AI agent")
    if change.actor == "sync":
        return _("Another device")
    if change.actor == "import":
        return _("Import of {name}").format(name=change.via) if change.via else change.actor
    return change.actor


def when(iso: str) -> str:
    """A journal time in the user's time zone and locale."""
    try:
        moment = datetime.fromisoformat(iso).astimezone()
    except ValueError:
        return iso
    stamp = QDateTime.fromSecsSinceEpoch(int(moment.timestamp()))
    return QLocale().toString(stamp, QLocale.FormatType.ShortFormat)


def diff_html(old: str, new: str) -> str:
    """The text from *old* to *new*, marked as git's word diff writes it — [-removed-] and
    {+added+} — so the change is in the words themselves, not only in colour or strikethrough
    (Narrator reads the marks; the high-contrast theme keeps them)."""
    t = theme.current()
    removed = f'<span style="color:{t.danger}; text-decoration:line-through">[-{{}}-]</span>'
    added = f'<span style="color:{t.success}; text-decoration:underline">{{{{+{{}}+}}}}</span>'
    parts = []
    for op, text in word_diff(old, new):
        if op == "=":
            parts.append(html.escape(text))
            continue
        # Spaces and line breaks at a run's ends stay outside its marks, so an added
        # paragraph reads {+Paragraph+} on its own line instead of trailing the one above.
        core = text.strip() or text
        lead = text[: len(text) - len(text.lstrip())] if core != text else ""
        trail = text[len(text.rstrip()) :] if core != text else ""
        mark = (removed if op == "-" else added).format(html.escape(core))
        parts.append(html.escape(lead) + mark + html.escape(trail))
    return "".join(parts)


def _field_summary(earlier: dict | None, state: dict) -> list[str]:
    """What changed besides the text, a line each: title, tags and the other fields. Compared
    with nothing (a creation), only the tags it was given are listed."""
    summary = []
    fields = field_changes(earlier, state)
    if fields.title and earlier is not None:
        old, new = fields.title
        summary.append(_("Title: {old} → {new}").format(old=old or "—", new=new or "—"))
    if fields.tags_added:
        summary.append(_("Tags added: {tags}").format(tags=", ".join(fields.tags_added)))
    if fields.tags_removed and earlier is not None:
        summary.append(_("Tags removed: {tags}").format(tags=", ".join(fields.tags_removed)))
    if fields.other and earlier is not None:
        summary.append(_("The source link, picture or mind map changed too."))
    return summary


class NoteHistoryDialog(QDialog):
    """The versions of one note, newest first, each compared with the one before it."""

    def __init__(self, parent: QWidget, vault: Vault, note_id: str):
        super().__init__(parent)
        self.vault, self.note_id = vault, note_id
        self.restored = False
        note = vault.get_note(note_id)
        self.setWindowTitle(
            _("History of “{title}”").format(title=note.display_title if note else note_id)
        )
        self.resize(920, 580)
        self.versions = vault.note_versions(note_id)

        lay = QVBoxLayout(self)
        split = Splitter(Qt.Orientation.Horizontal)
        self.list = QListWidget()
        self.list.setAccessibleName(_("Versions"))
        self.list.setSpacing(4)
        self.list.setWordWrap(True)
        for index, (change, _state) in enumerate(self.versions):
            what = version_label(change)
            first = when(change.at)
            if index == 0:
                first += f" · {_('Current version')}"
            line = f"{first}\n{who(change)} · {what}"
            item = read_on_one_line(QListWidgetItem(line))
            item.setData(Qt.ItemDataRole.UserRole, index)
            self.list.addItem(item)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        self.view.setAccessibleName(_("What this change did"))
        split.addWidget(self.list)
        split.addWidget(self.view)
        split.setStretchFactor(1, 1)
        split.setSizes([320, 600])
        lay.addWidget(split, 1)
        if not self.versions:
            lay.addWidget(label(_("This note has no history yet."), "caption", wrap=True))

        row = QHBoxLayout()
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        box.rejected.connect(self.reject)
        self.restore = box.addButton(
            _("Restore This Version"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self.restore.setProperty("accent", True)
        self.restore.clicked.connect(self._restore)
        row.addWidget(box)
        lay.addLayout(row)

        self.list.currentRowChanged.connect(self._show)
        if self.versions:
            self.list.setCurrentRow(0)
        else:
            self.restore.setEnabled(False)

    def _show(self, index: int) -> None:
        if not 0 <= index < len(self.versions):
            return
        change, state = self.versions[index]
        earlier = self.versions[index + 1][1] if index + 1 < len(self.versions) else None
        if change.action == "note.create":
            earlier = None  # a creation is compared with nothing
        current = self.versions[0][1]
        self.restore.setEnabled(  # restoring a version the note already matches does nothing
            index > 0 and any(state.get(k) != current.get(k) for k in RESTORED_FIELDS)
        )
        summary = _field_summary(earlier, state)
        old_body = earlier["body"] if earlier else ""
        new_body = state.get("body", "")
        if earlier is not None and old_body == new_body:
            summary.append(_("Text unchanged."))
        head = "".join(f"<p><b>{html.escape(line)}</b></p>" for line in summary)
        if change.action == "note.create":
            head = f"<h3>{html.escape(state.get('title') or '')}</h3>" + head
        if earlier is None or old_body == new_body:  # a new note is shown as written
            body = html.escape(new_body)
        else:
            body = diff_html(old_body, new_body)
        self.view.setHtml(f'{head}<div style="white-space:pre-wrap">{body}</div>')

    def _restore(self) -> None:
        index = self.list.currentRow()
        if not 0 < index < len(self.versions):
            return
        answer = QMessageBox.question(
            self,
            _("Restore This Version"),
            _(
                "Put this version of the note back? The current text stays in the history, "
                "so you can come back to it."
            ),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.vault.restore_version(self.note_id, self.versions[index][0].id)
        except VaultError as exc:
            QMessageBox.warning(self, _("Restore This Version"), str(exc))
            return
        self.restored = True
        self.accept()
