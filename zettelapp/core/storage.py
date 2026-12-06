"""The vault: a folder holding a SQLite database and an assets directory.

All SQL uses bound parameters. Text that reaches the full-text index is
turned into quoted tokens, so user input never forms query syntax.
"""

from __future__ import annotations

import contextlib
import json
import re
import sqlite3
import uuid
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from pathlib import Path

from zettelapp.core.models import (
    Flashcard,
    Note,
    sanitize_mindmap,
    utc_now,
)
from zettelapp.core.security import (
    UnsafeInputError,
    is_valid_asset_name,
    is_valid_note_id,
    normalize_source_url,
)
from zettelapp.core.textutil import (
    WIKILINK_RE,
    extract_hashtags,
    fold,
    normalize_tag,
)
from zettelapp.core.vault.alarms import AlarmsMixin, _clean_alarm
from zettelapp.core.vault.base import VaultError, _like_escape
from zettelapp.core.vault.files import FilesMixin
from zettelapp.core.vault.journal import (
    HISTORY_ALL_DAYS,
    HISTORY_DAILY_DAYS,
    SESSION_MINUTES,
    JournalMixin,
    _pack,
    link_key,
)
from zettelapp.core.vault.links import LinksMixin
from zettelapp.core.vault.review import ReviewMixin
from zettelapp.core.vault.schema import SCHEMA_VERSION, SchemaMixin
from zettelapp.core.vault.search import SearchMixin, split_query
from zettelapp.core.vault.tags import TagsMixin
from zettelapp.i18n import _

# What other modules import from here. Some of it is defined in the parts Vault inherits
# (zettelapp/core/vault/), and stays importable from here all the same; tests/test_journal.py
# builds journal rows with _pack.
__all__ = [
    "HISTORY_ALL_DAYS",
    "HISTORY_DAILY_DAYS",
    "MAX_BODY",
    "MAX_TITLE",
    "SCHEMA_VERSION",
    "SESSION_MINUTES",
    "Vault",
    "VaultError",
    "_pack",
    "link_key",
    "split_query",
]

MAX_TITLE = 500
MAX_BODY = 5_000_000


class Vault(
    SchemaMixin,
    TagsMixin,
    LinksMixin,
    SearchMixin,
    AlarmsMixin,
    ReviewMixin,
    JournalMixin,
    FilesMixin,
):
    DB_NAME = "zettel.db"
    ASSETS_DIR = "assets"

    def __init__(self, folder: Path, conn: sqlite3.Connection, readonly: bool = False):
        self.folder = folder
        self.conn = conn
        self.readonly = readonly
        self.generation = 0
        self.listeners: list[Callable[[str], None]] = []
        self.has_fts = False
        self._transaction_depth = 0
        self._pending_changes: set[str] = set()
        self._rollback_paths: set[Path] = set()
        # Who the journal says made the changes: the user, unless a caller says otherwise
        # (see acting). One batch per opening, so "undo this batch" never spans two.
        self.actor = "user"
        self.via = ""
        self.batch = uuid.uuid4().hex
        self._session_row: int | None = None  # the journal row saves may still fold into

    # --- lifecycle --------------------------------------------------------

    @classmethod
    def open(cls, folder: str | Path, create: bool = True, readonly: bool = False) -> Vault:
        folder = Path(folder).resolve()
        db_path = folder / cls.DB_NAME
        if not db_path.exists():
            if readonly or not create:
                raise VaultError(_("No vault found in {folder}").format(folder=folder))
            folder.mkdir(parents=True, exist_ok=True)
        if readonly:
            conn = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
        else:
            conn = sqlite3.connect(db_path)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            vault = cls(folder, conn, readonly)
            if not readonly:
                # Rollback journal + full sync: safest choice for folders that are
                # synchronised by OneDrive or similar tools.
                conn.execute("PRAGMA journal_mode = DELETE")
                conn.execute("PRAGMA synchronous = FULL")
                vault._migrate()
                (folder / cls.ASSETS_DIR).mkdir(exist_ok=True)
            vault.has_fts = vault._table_exists("notes_fts")
            return vault
        except BaseException:
            conn.close()
            raise

    @staticmethod
    def is_vault(folder: str | Path) -> bool:
        return (Path(folder) / Vault.DB_NAME).is_file()

    def close(self) -> None:
        self.conn.close()

    @property
    def name(self) -> str:
        return self.folder.name

    @property
    def assets_dir(self) -> Path:
        return self.folder / self.ASSETS_DIR

    @contextlib.contextmanager
    def transaction(self):
        """Commit a group of writes atomically, including nested Vault operations."""
        outermost = self._transaction_depth == 0
        if outermost:
            self.conn.execute("BEGIN")
            self._pending_changes.clear()
            self._rollback_paths.clear()
        self._transaction_depth += 1
        try:
            yield
        except BaseException:
            self._transaction_depth -= 1
            if outermost:
                self.conn.rollback()
                for path in self._rollback_paths:
                    path.unlink(missing_ok=True)
                self._pending_changes.clear()
                self._rollback_paths.clear()
            raise
        else:
            self._transaction_depth -= 1
            if outermost:
                try:
                    self.conn.commit()
                except BaseException:
                    self.conn.rollback()
                    for path in self._rollback_paths:
                        path.unlink(missing_ok=True)
                    self._pending_changes.clear()
                    self._rollback_paths.clear()
                    raise
                changes = tuple(sorted(self._pending_changes))
                self._pending_changes.clear()
                self._rollback_paths.clear()
                for kind in changes:
                    self._emit_changed(kind)

    def _changed(self, kind: str) -> None:
        if self._transaction_depth:
            self._pending_changes.add(kind)
            return
        self._emit_changed(kind)

    def _emit_changed(self, kind: str) -> None:
        self.generation += 1
        for listener in list(self.listeners):
            listener(kind)

    # --- notes ------------------------------------------------------------

    def new_note_id(self, when: datetime | None = None) -> str:
        """Timestamp id (YYYYMMDDHHMMSS); on collision the next free second is used."""
        when = (when or datetime.now()).replace(microsecond=0)
        while True:
            candidate = when.strftime("%Y%m%d%H%M%S")
            if not self.conn.execute(
                "SELECT 1 FROM notes WHERE id = ?", (candidate,)
            ).fetchone() and not self._reserved(candidate):
                return candidate
            when += timedelta(seconds=1)

    def create_note(
        self,
        title: str = "",
        body: str = "",
        tags: Iterable[str] = (),
        url: str = "",
        note_id: str | None = None,
        created: str | None = None,
    ) -> Note:
        if note_id is not None and not is_valid_note_id(note_id):
            raise UnsafeInputError(_("Invalid note id: “{id}”").format(id=note_id))
        now = utc_now()
        note = Note(
            id=note_id or self.new_note_id(),
            title=title,
            body=body,
            url=url,
            tags=list(tags),
            created=created or now,
            modified=now,
        )
        with self.transaction():
            self.conn.execute(
                "INSERT INTO notes (id, created, modified) VALUES (?, ?, ?)",
                (note.id, note.created, note.modified),
            )
            self._journal("note.create", note.id)
            self._write_note(note, touch=False)  # journaled as an edit, folded into the creation
        self._changed("notes")
        return note

    def save_note(
        self,
        note: Note,
        touch: bool = True,
        manual_tags: Iterable[str] | None = None,
        mirror: str = "",
    ) -> Note:
        """Save *note*. #tags in its text become tags; *manual_tags*, when given, are the
        tags added by hand (the editor knows them), otherwise they are inferred.

        *mirror* ("top" or "bottom") also writes each [[link]] added to the text into the
        linked note's text, at that end, as that note would write it (B gets
        discussed_by::[[A]] when A writes discusses::[[B]]), and takes it out again when
        the link leaves the text. Only edits made by hand ask for this."""
        with self.transaction():
            self._write_note(note, touch, manual_tags, mirror)
        self._changed("notes")
        return note

    def apply_sync_note(
        self, note: Note, tags: list[str], manual: list[str], conflict: bool = False
    ) -> None:
        """Write a synced note state wholesale: insert it when this vault doesn't have it,
        overwrite every field when it does. *tags* are all of the note's tags, *manual*
        the ones added by hand (the rest count as written in the text).

        The links and flashcards written in the text are rebuilt from it, and [[Title]] in
        other notes is resolved again when the title changed. The rename is not written
        through to those notes' texts: the device that renamed it did that, and their new
        texts travel as states of their own."""
        manual_set = {t for t in manual if t in set(tags)}
        with self.transaction():
            row = self.conn.execute("SELECT title FROM notes WHERE id = ?", (note.id,)).fetchone()
            old_title = row["title"] if row else ""
            before = self._note_snapshot(note.id)
            self.conn.execute(
                "INSERT INTO notes (id, title, body, url, image, mindmap, created, modified,"
                " deleted, alarm, alarm_fired) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)"
                " ON CONFLICT(id) DO UPDATE SET title = excluded.title, body = excluded.body,"
                " url = excluded.url, image = excluded.image, mindmap = excluded.mindmap,"
                " created = excluded.created, modified = excluded.modified,"
                " deleted = excluded.deleted, alarm = excluded.alarm",
                (
                    note.id,
                    note.title,
                    note.body,
                    note.url,
                    note.image,
                    json.dumps(note.mindmap, ensure_ascii=False) if note.mindmap else None,
                    note.created,
                    note.modified,
                    int(note.deleted),
                    note.alarm,
                ),
            )
            self.conn.execute("DELETE FROM tags WHERE note_id = ?", (note.id,))
            self.conn.executemany(
                "INSERT INTO tags (note_id, tag, source) VALUES (?, ?, ?)",
                [
                    (note.id, t, "manual" if t in manual_set else "inline")
                    for t in sorted(set(tags))
                ],
            )
            if self.has_fts:
                self.conn.execute("DELETE FROM notes_fts WHERE note_id = ?", (note.id,))
                self.conn.execute(
                    "INSERT INTO notes_fts (note_id, title, body, tags) VALUES (?, ?, ?, ?)",
                    (note.id, note.title, note.body, " ".join(sorted(set(tags)))),
                )
            self._sync_inline_links(note)
            self._sync_inline_cards(note)
            if row is None or fold(old_title.strip()) != fold(note.title.strip()):
                self._resync_references({old_title.strip(), note.title.strip()} - {""}, note.id)
            self._journal_note(note.id, before, flag="conflict" if conflict else "")
        self._changed("notes")
        self._changed("links")

    def _write_note(
        self,
        note: Note,
        touch: bool,
        manual_tags: Iterable[str] | None = None,
        mirror: str = "",
    ) -> None:
        before = self._note_snapshot(note.id)
        note.title = (note.title or "")[:MAX_TITLE]
        note.body = (note.body or "")[:MAX_BODY]
        note.url = (normalize_source_url(note.url) or "") if note.url else ""
        note.image = note.image if is_valid_asset_name(note.image) else ""
        note.mindmap = sanitize_mindmap(note.mindmap, strict=True) if note.mindmap else None
        inline = set(extract_hashtags(note.body))
        if manual_tags is not None:
            manual = {t for t in (normalize_tag(x) for x in manual_tags) if t}
        else:
            # note.tags holds every tag when read back. A tag stays manual if it was added
            # by hand; one that came from (or is now in) the text stays derived from it, so
            # deleting #tag from the text removes the tag, like inline links and cards.
            source = {
                r["tag"]: r["source"]
                for r in self.conn.execute(
                    "SELECT tag, source FROM tags WHERE note_id = ?", (note.id,)
                )
            }
            manual = {
                t
                for t in (normalize_tag(x) for x in note.tags)
                if t and (source.get(t) == "manual" or (t not in source and t not in inline))
            }
        note.tags = sorted(manual | inline)
        if touch:
            note.modified = utc_now()
        note.alarm = _clean_alarm(note.alarm)
        row = self.conn.execute(
            "SELECT title, alarm, alarm_fired FROM notes WHERE id = ?", (note.id,)
        ).fetchone()
        old_title = row["title"] if row else ""
        fired = int(row["alarm_fired"]) if row and row["alarm"] == note.alarm else 0
        self.conn.execute(
            "UPDATE notes SET title = ?, body = ?, url = ?, image = ?, mindmap = ?, modified = ?,"
            " alarm = ?, alarm_fired = ? WHERE id = ?",
            (
                note.title,
                note.body,
                note.url,
                note.image,
                json.dumps(note.mindmap, ensure_ascii=False) if note.mindmap else None,
                note.modified,
                note.alarm,
                fired,
                note.id,
            ),
        )
        self.conn.execute("DELETE FROM tags WHERE note_id = ?", (note.id,))
        self.conn.executemany(
            "INSERT INTO tags (note_id, tag, source) VALUES (?, ?, ?)",
            [(note.id, t, "manual" if t in manual else "inline") for t in note.tags],
        )
        if self.has_fts:
            self.conn.execute("DELETE FROM notes_fts WHERE note_id = ?", (note.id,))
            self.conn.execute(
                "INSERT INTO notes_fts (note_id, title, body, tags) VALUES (?, ?, ?, ?)",
                (note.id, note.title, note.body, " ".join(note.tags)),
            )
        self._sync_inline_links(note, mirror=mirror)
        self._sync_inline_cards(note)
        if fold(old_title.strip()) != fold(note.title.strip()):
            self._retarget_wikilinks(old_title, note)
            self._resync_references({old_title.strip(), note.title.strip()} - {""}, note.id)
        self._journal_note(note.id, before)

    def _resync_references(self, titles: set[str], skip: str) -> None:
        """Re-resolve [[Title]] links in other notes after a note is created or renamed."""
        for title in titles:
            pattern = "%[[" + _like_escape(title) + "%"
            rows = self.conn.execute(
                "SELECT id, body FROM notes WHERE deleted = 0 AND id != ? AND body LIKE ? ESCAPE '\\'",
                (skip, pattern),
            ).fetchall()
            for r in rows:
                self._sync_inline_links(Note(id=r["id"], body=r["body"]))

    def _retarget_wikilinks(self, old_title: str, note: Note) -> None:
        """Write a rename through to the references: [[old]] in other notes' texts becomes
        [[new]], so the links they declare survive the rename. (Tags need none of this:
        they live on each note and nowhere else.) The new title is only written where it
        can't be confused with another note's; a title that wouldn't sit safely inside
        [[…]] is replaced by the note id, which resolves just as well."""
        new_title = (note.title or "").strip()
        target = new_title if not re.search(r"[\[\]|#\n]", new_title) else note.id
        if not target or not old_title.strip():
            return
        wanted = fold(old_title.strip())
        clash = any(
            n.id != note.id and fold(n.title.strip()) == fold(new_title) for n in self.all_notes()
        )
        if clash:
            return  # [[new]] would be ambiguous: leave the texts alone

        def swap(m: re.Match) -> str:
            whole = m.group(0)
            target_text = m.group("target")
            if fold(target_text.strip()) != wanted:
                return whole
            start = m.start("target") - m.start(0)
            return whole[:start] + target + whole[start + len(target_text) :]

        for row in self.conn.execute(
            "SELECT id, body FROM notes WHERE deleted = 0 AND id != ?", (note.id,)
        ).fetchall():
            body = WIKILINK_RE.sub(swap, row["body"])
            if body != row["body"]:
                before = self._note_snapshot(row["id"])
                self.conn.execute(
                    "UPDATE notes SET body = ?, modified = ? WHERE id = ?",
                    (body, utc_now(), row["id"]),
                )
                if self.has_fts:
                    self.conn.execute(
                        "UPDATE notes_fts SET body = ? WHERE note_id = ?",
                        (body, row["id"]),
                    )
                self._journal_note(row["id"], before)

    def _row_to_note(self, row: sqlite3.Row, tags: list[str]) -> Note:
        mindmap = None
        if row["mindmap"]:
            try:
                mindmap = sanitize_mindmap(json.loads(row["mindmap"]))
            except (ValueError, TypeError):
                mindmap = None
        return Note(
            id=row["id"],
            title=row["title"],
            body=row["body"],
            url=row["url"],
            image=row["image"],
            tags=tags,
            mindmap=mindmap,
            created=row["created"],
            modified=row["modified"],
            deleted=bool(row["deleted"]),
            alarm=row["alarm"],
        )

    def get_note(self, note_id: str) -> Note | None:
        row = self.conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        if row is None:
            return None
        tags = [
            r["tag"]
            for r in self.conn.execute(
                "SELECT tag FROM tags WHERE note_id = ? ORDER BY tag", (note_id,)
            )
        ]
        return self._row_to_note(row, tags)

    def all_notes(self, include_deleted: bool = False) -> list[Note]:
        tags: dict[str, list[str]] = defaultdict(list)
        for r in self.conn.execute("SELECT note_id, tag FROM tags ORDER BY tag"):
            tags[r["note_id"]].append(r["tag"])
        sql = "SELECT * FROM notes" + ("" if include_deleted else " WHERE deleted = 0")
        return [
            self._row_to_note(r, tags.get(r["id"], []))
            for r in self.conn.execute(sql + " ORDER BY id")
        ]

    def notes_by_ids(self, ids: Iterable[str]) -> list[Note]:
        wanted = set(ids)
        return [n for n in self.all_notes(include_deleted=True) if n.id in wanted]

    def note_exists(self, note_id: str, include_deleted: bool = False) -> bool:
        sql = "SELECT 1 FROM notes WHERE id = ?" + ("" if include_deleted else " AND deleted = 0")
        return self.conn.execute(sql, (note_id,)).fetchone() is not None

    def count_notes(self, deleted: bool = False) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM notes WHERE deleted = ?", (int(deleted),)
        ).fetchone()[0]

    def titles(self, include_trashed: bool = False) -> dict[str, str]:
        where = "" if include_trashed else " WHERE deleted = 0"
        return {
            r["id"]: r["title"] for r in self.conn.execute("SELECT id, title FROM notes" + where)
        }

    def resolve_title(self, target: str) -> str | None:
        """Note id for a wiki-link target given as an id or a title."""
        target = target.strip()
        if is_valid_note_id(target) and self.note_exists(target):
            return target
        wanted = fold(target)
        for r in self.conn.execute("SELECT id, title FROM notes WHERE deleted = 0 ORDER BY id"):
            if fold(r["title"].strip()) == wanted:
                return r["id"]
        return None

    def notes_from_mindmap(self, root: dict, link_type: str = "related") -> tuple[list[Note], dict]:
        """Turn a mind map's ideas into notes in one step: every node without a note gets
        one (the idea's text as the title), linked to its parent's note with *link_type*.
        Nodes already attached to a note keep it, so running it again creates nothing new.
        Returns the created notes, in map order, and the map with the notes attached."""
        created: list[Note] = []
        made: dict[str, str] = {}  # node id -> note id, for nodes created here

        def resolve(node: dict) -> str | None:
            if node.get("note"):
                return node["note"]
            known = made.get(node.get("id", ""))
            if known:
                return known
            title = (node.get("text") or "").strip()[:MAX_TITLE] or _("Untitled")
            note = self.create_note(title, "")
            made[node["id"]] = note.id
            node["note"] = note.id
            created.append(note)
            return note.id

        def walk(node: dict) -> None:
            parent = resolve(node)
            for child in node.get("children", ()):
                child_note = resolve(child)
                if parent and child_note and parent != child_note:
                    self.add_link(parent, child_note, link_type)
                walk(child)

        walk(root)
        return created, root

    def duplicate_note(self, note_id: str, title: str) -> Note:
        """A copy of a note under *title*: its text, source, tags, picture and mind map, the
        links it makes (#tags and [[links]] in the text come back with the text) and the
        flashcards written by hand. Links to it, its alarm and review history are not copied."""
        original = self.get_note(note_id)
        if original is None:
            raise VaultError(_("That note no longer exists."))
        with self.transaction():
            copy = self.create_note(title, original.body, self.manual_tags(note_id), original.url)
            copy.image, copy.mindmap = original.image, original.mindmap
            self.save_note(copy, manual_tags=self.manual_tags(note_id), touch=False)
            for link in self.links_from(note_id):
                if not link.from_text:
                    self.add_link(copy.id, link.dst, link.type, link.origin)
            for card in self.cards_for(note_id):
                if card.source == "manual":
                    self.save_card(Flashcard(None, copy.id, card.front, card.back, card.kind))
        return copy

    def trash_note(self, note_id: str) -> None:
        with self.transaction():
            before = self._note_snapshot(note_id)
            self.conn.execute(
                "UPDATE notes SET deleted = 1, modified = ? WHERE id = ?", (utc_now(), note_id)
            )
            if before is not None:
                self._journal_note(note_id, before)
        self._changed("notes")

    def restore_note(self, note_id: str) -> None:
        with self.transaction():
            before = self._note_snapshot(note_id)
            self.conn.execute(
                "UPDATE notes SET deleted = 0, modified = ? WHERE id = ?", (utc_now(), note_id)
            )
            if before is not None:
                self._journal_note(note_id, before)
        self._changed("notes")

    def purge_note(self, note_id: str) -> None:
        """Delete a note for good, and its history with it: nothing of its text is kept,
        only a journal row saying that it was purged."""
        with self.transaction():
            exists = self.note_exists(note_id, include_deleted=True)
            self.conn.execute(
                "DELETE FROM changes WHERE status != 'pending'"
                " AND (target = ? OR target LIKE ? OR target LIKE ?)",
                (note_id, f"{note_id}>%", f"%>{note_id}:%"),
            )
            self.conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            if exists:
                self._journal("note.purge", note_id)
            self.conn.execute(
                "DELETE FROM suggestion_feedback WHERE a = ? OR b = ?", (note_id, note_id)
            )
            if self.has_fts:
                self.conn.execute("DELETE FROM notes_fts WHERE note_id = ?", (note_id,))
        self._changed("notes")

    def empty_trash(self) -> int:
        ids = [r["id"] for r in self.conn.execute("SELECT id FROM notes WHERE deleted = 1")]
        for note_id in ids:
            self.purge_note(note_id)
        return len(ids)
        # a purge can't be undone: nothing of the note was kept
