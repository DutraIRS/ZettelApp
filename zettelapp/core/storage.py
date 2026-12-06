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
import zlib
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from zettelapp.core.models import (
    TEXT_ORIGINS,
    Change,
    Flashcard,
    Link,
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

HISTORY_ALL_DAYS = 30  # every version is kept this long
HISTORY_DAILY_DAYS = 365  # then the first of each day, and after this the first of each week
SESSION_MINUTES = 10  # saves of one note closer than this fold into one editing session


def _pack(state: dict | None) -> bytes | None:
    if state is None:
        return None
    return zlib.compress(json.dumps(state, ensure_ascii=False).encode("utf-8"))


def _unpack(blob: bytes | None) -> dict | None:
    if not blob:
        return None
    try:
        state = json.loads(zlib.decompress(blob).decode("utf-8"))
    except (zlib.error, ValueError, UnicodeDecodeError):
        return None
    return state if isinstance(state, dict) else None


def _content(state: dict) -> dict:
    """A note state without its modified time: what an edit must change to count."""
    return {k: v for k, v in state.items() if k != "modified"}


def _when(iso: str) -> datetime:
    when = datetime.fromisoformat(iso)
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def _row_to_change(r: sqlite3.Row) -> Change:
    keys = r.keys()
    return Change(
        id=r["id"],
        at=r["at"],
        updated=r["updated"],
        actor=r["actor"],
        via=r["via"],
        batch=r["batch"],
        action=r["action"],
        target=r["target"],
        status=r["status"],
        before=_unpack(r["before"]),
        after=_unpack(r["after"]),
        reason=r["reason"],
        flag=r["flag"] if "flag" in keys else "",
    )


def link_key(src: str, dst: str, link_type: str) -> str:
    """How the journal names a link: src>dst:type."""
    return f"{src}>{dst}:{link_type}"


class Vault(SchemaMixin, TagsMixin, LinksMixin, SearchMixin, AlarmsMixin, ReviewMixin, FilesMixin):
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

    # --- the change journal ----------------------------------------------

    @contextlib.contextmanager
    def acting(
        self,
        actor: str | None = None,
        via: str | None = None,
        new_batch: bool = True,
        batch: str | None = None,
    ):
        """Journal the changes made inside as *actor*, through *via* (an MCP client, a
        device, a file), in a batch of their own unless *new_batch* is False — or in *batch*
        when given (an approved proposal joins the agent's session). The previous identity
        comes back afterwards."""
        saved = (self.actor, self.via, self.batch, self._session_row)
        if actor is not None:
            self.actor = actor
        if via is not None:
            self.via = str(via)[:200]
        if batch is not None:
            self.batch = batch
        elif new_batch:
            self.batch = uuid.uuid4().hex
        self._session_row = None
        try:
            yield
        finally:
            self.actor, self.via, self.batch, self._session_row = saved

    def end_editing_session(self) -> None:
        """The next save of any note starts a new journal row (the user opened a note)."""
        self._session_row = None

    def _note_snapshot(self, note_id: str) -> dict | None:
        """Everything a note's history needs to put it back as it is now."""
        row = self.conn.execute(
            "SELECT title, body, url, image, mindmap, created, modified, deleted, alarm"
            " FROM notes WHERE id = ?",
            (note_id,),
        ).fetchone()
        if row is None:
            return None
        tags = self.conn.execute(
            "SELECT tag, source FROM tags WHERE note_id = ? ORDER BY tag", (note_id,)
        ).fetchall()
        return {
            "id": note_id,
            "title": row["title"],
            "body": row["body"],
            "url": row["url"],
            "image": row["image"],
            "mindmap": row["mindmap"],  # the stored JSON text, kept as is
            "created": row["created"],
            "modified": row["modified"],
            "deleted": bool(row["deleted"]),
            "alarm": row["alarm"],
            "tags": [t["tag"] for t in tags],
            "manual": [t["tag"] for t in tags if t["source"] == "manual"],
        }

    def _journal_note(self, note_id: str, before: dict | None, flag: str = "") -> None:
        """Journal what happened to a note since *before* (its snapshot, None when it didn't
        exist): a creation, a trash, a restore or an edit — or nothing, when only its
        modified time moved."""
        after = self._note_snapshot(note_id)
        if after is None:
            return
        if before is None:
            action = "note.create"
        elif _content(before) == _content(after):
            return
        elif after["deleted"] and not before["deleted"]:
            action = "note.trash"
        elif before["deleted"] and not after["deleted"]:
            action = "note.restore"
        else:
            action = "note.edit"
        self._journal(action, note_id, before=before, flag=flag)

    def _journal_link(self, action: str, before: Link | None, after: Link | None) -> None:
        def state(link: Link | None) -> dict | None:
            if link is None:
                return None
            return {"src": link.src, "dst": link.dst, "type": link.type, "origin": link.origin}

        named = before or after
        assert named is not None
        self._journal(
            action, link_key(named.src, named.dst, named.type), state(before), state(after)
        )

    def _journal(
        self,
        action: str,
        target: str,
        before: dict | None = None,
        after: dict | None = None,
        flag: str = "",
    ) -> None:
        """Add a row to the journal, in the transaction of the change itself. Saves of the
        same note by the same actor, one after another and closer than SESSION_MINUTES,
        fold into one row: the editing session keeps the state from before its first save."""
        now = utc_now()
        if action == "note.edit" and self._session_row is not None and not flag:
            last = self.conn.execute(
                "SELECT id, target, actor, batch, status, updated FROM changes"
                " ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if (
                last is not None
                and last["id"] == self._session_row
                and last["target"] == target
                and last["actor"] == self.actor
                and last["batch"] == self.batch
                and last["status"] == "applied"
                and _when(now) - _when(last["updated"]) < timedelta(minutes=SESSION_MINUTES)
            ):
                self.conn.execute("UPDATE changes SET updated = ? WHERE id = ?", (now, last["id"]))
                return
        cur = self.conn.execute(
            "INSERT INTO changes (at, updated, actor, via, batch, action, target, status,"
            " before, after, flag) VALUES (?, ?, ?, ?, ?, ?, ?, 'applied', ?, ?, ?)",
            (
                now,
                now,
                self.actor,
                self.via,
                self.batch,
                action,
                target,
                _pack(before),
                _pack(after),
                flag,
            ),
        )
        if action in ("note.create", "note.edit"):
            self._session_row = cur.lastrowid

    def changes(
        self,
        target: str | None = None,
        limit: int = 1000,
        status: str | tuple[str, ...] | None = None,
        actor: str | None = None,
        flag: str | None = None,
        batch: str | None = None,
    ) -> list[Change]:
        """The journal, newest first: every row, or those of one note (and its links) or
        link, narrowed to a status (or several), an actor, a flag or a batch."""
        if not self._table_exists("changes"):
            return []  # a vault from before schema 8, opened read-only
        clauses: list[str] = []
        params: list = []
        if target is not None and is_valid_note_id(target):
            clauses.append("(target = ? OR target LIKE ? OR target LIKE ?)")
            params += [target, f"{target}>%", f"%>{target}:%"]
        elif target is not None:
            clauses.append("target = ?")
            params.append(target)
        if status is not None:
            statuses = (status,) if isinstance(status, str) else tuple(status)
            clauses.append("status IN (" + ", ".join("?" * len(statuses)) + ")")
            params += statuses
        for column, value in (("actor", actor), ("flag", flag), ("batch", batch)):
            if value is not None:
                clauses.append(f"{column} = ?")
                params.append(value)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = self.conn.execute(
            "SELECT * FROM changes" + where + " ORDER BY id DESC LIMIT ?", (*params, limit)
        ).fetchall()
        return [_row_to_change(r) for r in rows]

    def change(self, change_id: int) -> Change | None:
        """One journal row."""
        row = self.conn.execute("SELECT * FROM changes WHERE id = ?", (change_id,)).fetchone()
        return _row_to_change(row) if row else None

    def note_versions(self, note_id: str) -> list[tuple[Change, dict]]:
        """A note's versions, newest first: each change to it, with the note as that change
        left it (the next change's *before*, or the note as it is now)."""
        rows = [
            c
            for c in self.changes(note_id, limit=1_000_000)
            if c.target == note_id
            and c.status in ("applied", "reverted")  # an undone change still happened
            and c.action != "note.purge"
        ]
        state = self._note_snapshot(note_id)
        if state is None:
            return []
        versions = []
        for change in rows:  # newest first: each one's state is the one after it
            versions.append((change, state))
            if change.before is None:
                break  # the creation: nothing came before it
            state = change.before
        return versions

    def restore_version(self, note_id: str, change_id: int) -> Note:
        """Put a note back as the change *change_id* left it: title, text, source, picture,
        mind map and tags. Whether it is in the trash, and its alarm, stay as they are now.
        The restore is itself a change: the text it replaces stays in the history."""
        state = next((s for c, s in self.note_versions(note_id) if c.id == change_id), None)
        if state is None or not self.note_exists(note_id, include_deleted=True):
            raise VaultError(_("That version of the note is no longer in its history."))
        return self._put_state(note_id, state)

    def _put_state(self, note_id: str, state: dict) -> Note:
        """Write a snapshot's text, title, source, picture, mind map and tags back into a
        note, as an edit of its own (never folded into the typing around it)."""
        note = self.get_note(note_id)
        if note is None:
            raise VaultError(_("That note no longer exists."))
        try:
            mindmap = json.loads(state["mindmap"]) if state.get("mindmap") else None
        except (TypeError, ValueError):
            mindmap = note.mindmap
        note.title, note.body = state.get("title", ""), state.get("body", "")
        note.url, note.image, note.mindmap = state.get("url", ""), state.get("image", ""), mindmap
        note.tags = list(state.get("tags", []))
        self.end_editing_session()
        self.save_note(note, manual_tags=state.get("manual", []))
        self.end_editing_session()
        return note

    # --- proposals: changes held for the user's approval ------------------

    def _reserved(self, note_id: str) -> bool:
        """A note id held by a creation waiting for approval (so no other note takes it)."""
        try:
            row = self.conn.execute(
                "SELECT 1 FROM changes WHERE status = 'pending' AND action = 'note.create'"
                " AND target = ?",
                (note_id,),
            ).fetchone()
        except sqlite3.OperationalError:
            return False  # no journal yet (a vault being created)
        return row is not None

    def propose(self, action: str, target: str, after: dict) -> int:
        """Hold a change for the user's approval instead of making it: a pending journal row,
        by the current actor and batch, with *after* as the proposal. Returns its id."""
        if action not in ("note.create", "link.add"):
            raise ValueError(f"Can't propose {action}")
        now = utc_now()
        with self.transaction():
            cur = self.conn.execute(
                "INSERT INTO changes (at, updated, actor, via, batch, action, target, status,"
                " after) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
                (now, now, self.actor, self.via, self.batch, action, target, _pack(after)),
            )
        self._changed("proposals")
        return int(cur.lastrowid)

    def pending_count(self) -> int:
        try:
            return self.conn.execute(
                "SELECT COUNT(*) FROM changes WHERE status = 'pending'"
            ).fetchone()[0]
        except sqlite3.OperationalError:
            return 0

    def pending_changes(self) -> list[Change]:
        """Changes waiting for approval, oldest first."""
        return list(reversed(self.changes(status="pending", limit=10_000)))

    def pending_note(self, note_id: str) -> Change | None:
        """The pending creation of *note_id*, if a proposal reserved it."""
        found = [c for c in self.changes(note_id, status="pending") if c.action == "note.create"]
        return found[0] if found else None

    def _pending(self, change_id: int) -> Change:
        change = self.change(change_id)
        if change is None or change.status != "pending":
            raise VaultError(_("That change is no longer waiting for approval."))
        return change

    def update_proposal(self, change_id: int, after: dict) -> None:
        """Edit a proposed note before approving it (its title, text or tags)."""
        change = self._pending(change_id)
        if change.action != "note.create":
            raise VaultError(_("Only a proposed note can be edited."))
        merged = {**(change.after or {}), **after, "id": change.target}
        with self.transaction():
            self.conn.execute(
                "UPDATE changes SET after = ?, updated = ? WHERE id = ?",
                (_pack(merged), utc_now(), change_id),
            )
        self._changed("proposals")

    def approve_change(self, change_id: int) -> list[int]:
        """Make a proposed change, journaled as its proposer's (in their batch). A link whose
        note is still a proposal approves that note first. Returns the ids approved."""
        change = self._pending(change_id)
        approved: list[int] = []
        after = change.after or {}
        with self.transaction(), self.acting(change.actor, via=change.via, batch=change.batch):
            if change.action == "note.create":
                note_id = change.target
                if self.note_exists(note_id, include_deleted=True):  # taken meanwhile (sync)
                    self.conn.execute(
                        "UPDATE changes SET status = 'approved' WHERE id = ?", (change_id,)
                    )  # free the reservation, then find the next free id
                    new_id = self.new_note_id()
                    self._retarget_proposals(note_id, new_id)
                    note_id = new_id
                self.create_note(
                    after.get("title", ""),
                    after.get("body", ""),
                    after.get("tags", ()),
                    note_id=note_id,
                )
            else:
                for end in (after.get("src", ""), after.get("dst", "")):
                    waiting = self.pending_note(end)
                    if waiting is not None:
                        approved += self.approve_change(waiting.id)
                src, dst = after.get("src", ""), after.get("dst", "")
                if not (self.note_exists(src, True) and self.note_exists(dst, True)):
                    raise VaultError(_("A note this link needs no longer exists."))
                self.add_link(src, dst, after.get("type", "related"), origin="manual")
            self.conn.execute(
                "UPDATE changes SET status = 'approved', updated = ? WHERE id = ?",
                (utc_now(), change_id),
            )
        approved.append(change_id)
        self._changed("proposals")
        return approved

    def _retarget_proposals(self, old: str, new: str) -> None:
        """A proposed note got another id: its pending links follow it."""
        for c in self.changes(old, status="pending"):
            if c.action != "link.add" or not c.after:
                continue
            after = dict(c.after)
            after["src"] = new if after.get("src") == old else after.get("src")
            after["dst"] = new if after.get("dst") == old else after.get("dst")
            self.conn.execute(
                "UPDATE changes SET after = ?, target = ? WHERE id = ?",
                (_pack(after), link_key(after["src"], after["dst"], after["type"]), c.id),
            )

    def reject_change(self, change_id: int, reason: str = "") -> list[int]:
        """Turn a proposal down, with an optional reason the agent can read. Rejecting a note
        rejects the proposed links that need it. Returns the ids rejected."""
        change = self._pending(change_id)
        rejected = [change_id]
        with self.transaction():
            self.conn.execute(
                "UPDATE changes SET status = 'rejected', reason = ?, updated = ? WHERE id = ?",
                (reason[:2000], utc_now(), change_id),
            )
            if change.action == "note.create":
                for c in self.changes(change.target, status="pending"):
                    if c.action == "link.add":
                        self.conn.execute(
                            "UPDATE changes SET status = 'rejected', reason = ?, updated = ?"
                            " WHERE id = ?",
                            ("The note it links was rejected.", utc_now(), c.id),
                        )
                        rejected.append(c.id)
        self._changed("proposals")
        return rejected

    # --- undoing a batch --------------------------------------------------

    def revert_batch(self, batch: str) -> int:
        """Undo every change of a batch (an agent's session, an import, a sync round), newest
        first: a creation goes to the trash, an edit gets its earlier text back, links come
        and go back. Undoing is itself a set of changes, by the user; the undone rows stay in
        the history, marked reverted. Returns how many changes were undone."""
        rows = self.changes(status="applied", batch=batch, limit=100_000)
        with self.transaction(), self.acting("user"):
            for change in rows:  # newest first
                self._revert(change)
                self.conn.execute(
                    "UPDATE changes SET status = 'reverted' WHERE id = ?", (change.id,)
                )
        self._changed("notes")
        return len(rows)

    def _revert(self, change: Change) -> None:
        before, after = change.before or {}, change.after or {}
        target = change.target
        exists = self.note_exists(target, include_deleted=True)
        if change.action == "note.create" and exists:
            self.trash_note(target)
        elif change.action == "note.edit" and exists and before:
            self._put_state(target, before)
        elif change.action == "note.trash" and exists:
            self.restore_note(target)
        elif change.action == "note.restore" and exists:
            self.trash_note(target)
        elif change.action == "link.add" and after:
            self.remove_link(after["src"], after["dst"], after["type"])
        elif change.action == "link.remove" and before and before.get("origin") not in TEXT_ORIGINS:
            self.add_link(before["src"], before["dst"], before["type"], before["origin"])
        elif change.action == "link.retype" and before and after:
            self.change_link_type(after["src"], after["dst"], after["type"], before["type"])
        elif change.action == "link.reverse" and after:
            self.reverse_link(after["src"], after["dst"], after["type"])
        # a purge can't be undone: nothing of the note was kept

    # --- sync conflicts ---------------------------------------------------

    def conflicts(self) -> list[Change]:
        """Synced states that replaced an edit made here, newest first, still to look at."""
        return self.changes(flag="conflict", limit=10_000)

    def resolve_conflict(self, change_id: int, keep_mine: bool) -> None:
        """Settle a conflict: keep the synced state (theirs), or put the edit made here back
        (mine) — a new edit, so the next round sends it everywhere."""
        change = self.change(change_id)
        if change is None or change.flag != "conflict":
            raise VaultError(_("That conflict was already settled."))
        with self.transaction():
            if keep_mine and change.before and self.note_exists(change.target, True):
                with self.acting("user"):
                    self._put_state(change.target, change.before)
            self.conn.execute("UPDATE changes SET flag = 'resolved' WHERE id = ?", (change_id,))
        self._changed("notes")

    def prune_history(self, now: datetime | None = None) -> int:
        """Thin the journal: every version of the last HISTORY_ALL_DAYS days, then the first
        of each day, and past HISTORY_DAILY_DAYS the first of each week. Thinning merges
        an edit into the one before it — same note, same actor, same day (or week), nothing
        in between — so what is dropped is only an intermediate state. Returns the rows
        dropped."""
        now = now or datetime.now(UTC)
        recent = (now - timedelta(days=HISTORY_ALL_DAYS)).isoformat(timespec="seconds")
        daily = now - timedelta(days=HISTORY_DAILY_DAYS)

        def bucket(at: str) -> str:
            when = _when(at)
            if when < daily:
                year, week, _day = when.isocalendar()
                return f"w{year}-{week}"
            return when.date().isoformat()

        rows = self.conn.execute(
            "SELECT id, at, actor, action, target, status FROM changes WHERE target IN"
            " (SELECT target FROM changes WHERE at < ? AND action = 'note.edit')"
            " ORDER BY target, id",
            (recent,),
        ).fetchall()
        drop: list[int] = []
        previous = None
        for row in rows:
            if (
                previous is not None
                and row["at"] < recent
                and previous["target"] == row["target"]
                and previous["action"] == row["action"] == "note.edit"
                and previous["status"] == row["status"] == "applied"
                and previous["actor"] == row["actor"]
                and bucket(previous["at"]) == bucket(row["at"])
            ):
                drop.append(row["id"])
                continue  # the earlier row stays the bucket's first and absorbs this one
            previous = row
        if drop:
            with self.transaction():
                self.conn.executemany("DELETE FROM changes WHERE id = ?", [(i,) for i in drop])
        return len(drop)

    def clear_history(self) -> None:
        """Forget the journal (changes waiting for approval stay)."""
        with self.transaction():
            self.conn.execute("DELETE FROM changes WHERE status != 'pending'")
        self._session_row = None
