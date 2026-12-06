"""The vault: a folder holding a SQLite database and an assets directory.

All SQL uses bound parameters. Text that reaches the full-text index is
turned into quoted tokens, so user input never forms query syntax.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import sqlite3
import uuid
import zlib
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from zettelapp import settings
from zettelapp.core.models import (
    DEFAULT_LINK_TYPES,
    LEGACY_ARROW,
    LEGACY_LINE_STYLES,
    LINE_STYLES,
    START_TIPS,
    TAG_RELATION_TYPES,
    TARGET_TIPS,
    TEXT_ORIGINS,
    Change,
    Flashcard,
    Link,
    LinkType,
    Note,
    ReviewState,
    TagGraph,
    TagRelationship,
    default_reverse_name,
    link_type_tokens,
    reverse_token,
    sanitize_mindmap,
    utc_now,
)
from zettelapp.core.security import (
    MAX_IMAGE_BYTES,
    UnsafeInputError,
    is_valid_asset_name,
    is_valid_note_id,
    normalize_source_url,
    sniff_image_type,
)
from zettelapp.core.textutil import (
    WIKILINK_RE,
    extract_hashtags,
    extract_inline_cards,
    find_wikilinks,
    fold,
    normalize_tag,
    slugify_type,
)
from zettelapp.i18n import _

# 2: tags.source tells tags added by hand from #tags written in the text
# 3: link_types.line_style and link_types.arrow store how each link type is drawn
# 4: notes.alarm and notes.alarm_fired remind the user of a note at a chosen time
# 5: tag_relationships stores the optional tag ontology
# 6: link_types.start_arrow stores the tip at a link's start (both ends when undirected)
# 7: links lost their PRIMARY KEY, so Options can allow the same link twice
# 8: changes, the journal of every change to notes and links (docs/change-journal.md)
SCHEMA_VERSION = 8
MAX_TITLE = 500
MAX_BODY = 5_000_000

HISTORY_ALL_DAYS = 30  # every version is kept this long
HISTORY_DAILY_DAYS = 365  # then the first of each day, and after this the first of each week
SESSION_MINUTES = 10  # saves of one note closer than this fold into one editing session

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notes (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    image TEXT NOT NULL DEFAULT '',
    mindmap TEXT,
    created TEXT NOT NULL,
    modified TEXT NOT NULL,
    deleted INTEGER NOT NULL DEFAULT 0,
    alarm TEXT NOT NULL DEFAULT '',
    alarm_fired INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tags (
    note_id TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    tag TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'manual',
    PRIMARY KEY (note_id, tag)
);
CREATE INDEX IF NOT EXISTS idx_tags_tag ON tags(tag);
CREATE TABLE IF NOT EXISTS tag_relationships (
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    relation_type TEXT NOT NULL CHECK (relation_type IN ('parent', 'related', 'synonym')),
    PRIMARY KEY (source, target, relation_type),
    CHECK (source <> target)
);
CREATE INDEX IF NOT EXISTS idx_tag_relationships_target ON tag_relationships(target);
CREATE TABLE IF NOT EXISTS link_types (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    inverse_label TEXT NOT NULL,
    color TEXT NOT NULL,
    directed INTEGER NOT NULL DEFAULT 1,
    builtin INTEGER NOT NULL DEFAULT 0,
    position INTEGER NOT NULL DEFAULT 0,
    line_style TEXT NOT NULL DEFAULT 'solid',
    arrow TEXT NOT NULL DEFAULT 'triangle',
    start_arrow TEXT NOT NULL DEFAULT 'none'
);
CREATE TABLE IF NOT EXISTS links (
    src TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    dst TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    type TEXT NOT NULL DEFAULT 'related',
    origin TEXT NOT NULL DEFAULT 'manual',
    created TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_links_src ON links(src, dst, type);
CREATE INDEX IF NOT EXISTS idx_links_dst ON links(dst);
CREATE TABLE IF NOT EXISTS assets (
    name TEXT PRIMARY KEY,
    original_name TEXT NOT NULL,
    size INTEGER NOT NULL,
    created TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS flashcards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    note_id TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
    front TEXT NOT NULL,
    back TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT 'basic',
    source TEXT NOT NULL DEFAULT 'manual',
    anki_note_id INTEGER
);
CREATE INDEX IF NOT EXISTS idx_cards_note ON flashcards(note_id);
CREATE TABLE IF NOT EXISTS reviews (
    card_id INTEGER PRIMARY KEY REFERENCES flashcards(id) ON DELETE CASCADE,
    ease REAL NOT NULL,
    interval INTEGER NOT NULL,
    reps INTEGER NOT NULL,
    lapses INTEGER NOT NULL,
    due TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS changes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    updated TEXT NOT NULL,
    actor TEXT NOT NULL,
    via TEXT NOT NULL DEFAULT '',
    batch TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'applied',
    before BLOB,
    after BLOB,
    base TEXT,
    reason TEXT NOT NULL DEFAULT '',
    flag TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_changes_target ON changes(target, id);
CREATE INDEX IF NOT EXISTS idx_changes_status ON changes(status, id);
CREATE TABLE IF NOT EXISTS suggestion_feedback (
    a TEXT NOT NULL,
    b TEXT NOT NULL,
    label INTEGER NOT NULL,
    created TEXT NOT NULL,
    PRIMARY KEY (a, b)
);
"""

_FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
    note_id UNINDEXED, title, body, tags,
    tokenize = 'unicode61 remove_diacritics 2'
);
"""


# The full-text index treats a run of these characters as one word, so a word inside a run
# can't be found through it.
_UNSPACED_SCRIPT_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


class VaultError(RuntimeError):
    pass


def split_query(query: str) -> tuple[str, list[str]]:
    """A search query's words and its `tag:name` filters."""
    tags = [normalize_tag(t) for t in re.findall(r"(?:^|\s)tag:(\S+)", query)]
    return " ".join(re.sub(r"(?:^|\s)tag:\S+", " ", query).split()), tags


def _like_escape(text: str) -> str:
    """*text* inside a LIKE pattern with ESCAPE '\\': its \\, % and _ match only themselves."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _clean_alarm(value: str | None) -> str:
    """An alarm as a timezone-aware UTC ISO string, or "" when it isn't a valid time."""
    if not value:
        return ""
    try:
        when = datetime.fromisoformat(str(value))
    except ValueError:
        return ""
    if when.tzinfo is None:
        when = when.astimezone()  # naive times are the machine's local time
    return when.astimezone(UTC).isoformat(timespec="seconds")


def _pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a <= b else (b, a)


def _links_only(line: str) -> bool:
    """A line holding nothing but [[links]] (a "see also" line)."""
    rest = WIKILINK_RE.sub("", line).strip(" \t,;·")
    return bool(line.strip()) and not rest


def _add_line(body: str, line: str, where: str) -> str:
    """*body* with *line* on its own line at its top or bottom; a blank line separates it
    from ordinary text, so it never joins the paragraph next to it."""
    body = body or ""
    if not body.strip():
        return line
    if where == "top":
        lines = body.lstrip("\n").split("\n")
        joint = "\n" if _links_only(lines[0]) else "\n\n"
        return line + joint + body.lstrip("\n")
    lines = body.rstrip().split("\n")
    joint = "\n" if _links_only(lines[-1]) else "\n\n"
    return body.rstrip() + joint + line


def _remove_line(body: str, line: str) -> str:
    """*body* without the lines that are exactly *line*, and without the blank lines that
    leaves at either end."""
    kept = [l for l in (body or "").split("\n") if l.strip() != line]
    if len(kept) == len((body or "").split("\n")):
        return body
    return "\n".join(kept).strip("\n")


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


class Vault:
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

    def _table_exists(self, name: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type IN ('table','view') AND name = ?", (name,)
        ).fetchone()
        return row is not None

    def _migrate(self) -> None:
        # executescript() commits any open transaction first, so the idempotent
        # CREATE ... IF NOT EXISTS scripts run on their own; upgrades run in one transaction.
        self.conn.executescript(_SCHEMA)
        columns = {r["name"] for r in self.conn.execute("PRAGMA table_info(changes)")}
        if "flag" not in columns:  # vaults journaled before sync conflicts were flagged
            self.conn.execute("ALTER TABLE changes ADD COLUMN flag TEXT NOT NULL DEFAULT ''")
            self.conn.commit()
        try:
            self.conn.executescript(_FTS_SCHEMA)
        except sqlite3.OperationalError:
            pass  # SQLite built without FTS5: search falls back to LIKE.
        with self.transaction():
            version = self.get_meta("schema_version")
            if version is None:
                self._set_meta("schema_version", str(SCHEMA_VERSION))
                self._set_meta("vault_id", uuid.uuid4().hex)
                self._set_meta("created", utc_now())
                for pos, lt in enumerate(DEFAULT_LINK_TYPES):
                    names = {"label": _(lt.label), "inverse_label": _(lt.inverse_label)}
                    self._insert_link_type(replace(lt, **names), pos)
            elif int(version) > SCHEMA_VERSION:
                raise VaultError(_("This vault was created by a newer version of ZettelApp."))
            elif int(version) < SCHEMA_VERSION:
                if int(version) < 2:
                    self._upgrade_to_v2()
                if int(version) < 3:
                    self._upgrade_to_v3()
                if int(version) < 4:
                    self._upgrade_to_v4()
                # 5 only adds tag_relationships, which _SCHEMA has just created.
                if int(version) < 6:
                    self._upgrade_to_v6()
                if int(version) < 7:
                    self._upgrade_to_v7()
                self._set_meta("schema_version", str(SCHEMA_VERSION))

    def _upgrade_to_v7(self) -> None:
        """Rebuild links without its PRIMARY KEY, so the same link may be allowed twice."""
        self.conn.execute("DROP INDEX IF EXISTS idx_links_src")
        rows = self.conn.execute("SELECT src, dst, type, origin, created FROM links").fetchall()
        self.conn.execute("DROP TABLE links")
        self.conn.execute(
            "CREATE TABLE links (\n"
            "    src TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,\n"
            "    dst TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,\n"
            "    type TEXT NOT NULL DEFAULT 'related',\n"
            "    origin TEXT NOT NULL DEFAULT 'manual',\n"
            "    created TEXT NOT NULL\n"
            ")"
        )
        self.conn.executemany(
            "INSERT INTO links (src, dst, type, origin, created) VALUES (?, ?, ?, ?, ?)",
            [tuple(r) for r in rows],
        )
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_links_src ON links(src, dst, type)")

    def _upgrade_to_v6(self) -> None:
        """Add the tip at each link type's start: none, so every type looks as it did."""
        columns = {r["name"] for r in self.conn.execute("PRAGMA table_info(link_types)")}
        if "start_arrow" not in columns:
            self.conn.execute(
                "ALTER TABLE link_types ADD COLUMN start_arrow TEXT NOT NULL DEFAULT 'none'"
            )

    def _upgrade_to_v4(self) -> None:
        """Add the per-note alarm."""
        columns = {r["name"] for r in self.conn.execute("PRAGMA table_info(notes)")}
        if "alarm" not in columns:
            self.conn.execute("ALTER TABLE notes ADD COLUMN alarm TEXT NOT NULL DEFAULT ''")
        if "alarm_fired" not in columns:
            self.conn.execute("ALTER TABLE notes ADD COLUMN alarm_fired INTEGER NOT NULL DEFAULT 0")

    def _upgrade_to_v2(self) -> None:
        """Add tags.source and turn #tags already written in notes into tags."""
        columns = {r["name"] for r in self.conn.execute("PRAGMA table_info(tags)")}
        if "source" not in columns:
            self.conn.execute("ALTER TABLE tags ADD COLUMN source TEXT NOT NULL DEFAULT 'manual'")
        has_fts = self._table_exists("notes_fts")
        for row in self.conn.execute("SELECT id, body FROM notes WHERE body LIKE '%#%'").fetchall():
            self.conn.executemany(
                "INSERT OR IGNORE INTO tags (note_id, tag, source) VALUES (?, ?, 'inline')",
                [(row["id"], t) for t in extract_hashtags(row["body"])],
            )
            if has_fts:
                self.conn.execute(
                    "UPDATE notes_fts SET tags = (SELECT group_concat(tag, ' ') FROM tags "
                    "WHERE note_id = ?) WHERE note_id = ?",
                    (row["id"], row["id"]),
                )

    def _upgrade_to_v3(self) -> None:
        """Store each link type's line style and arrow tip, keeping the look it had: the
        dash came from the type's place in the list and every arrow was open."""
        columns = {r["name"] for r in self.conn.execute("PRAGMA table_info(link_types)")}
        if "line_style" not in columns:
            self.conn.execute(
                "ALTER TABLE link_types ADD COLUMN line_style TEXT NOT NULL DEFAULT 'solid'"
            )
        if "arrow" not in columns:
            self.conn.execute(
                "ALTER TABLE link_types ADD COLUMN arrow TEXT NOT NULL DEFAULT 'triangle'"
            )
        rows = self.conn.execute("SELECT id FROM link_types ORDER BY position, label").fetchall()
        self.conn.executemany(
            "UPDATE link_types SET line_style = ?, arrow = ? WHERE id = ?",
            [
                (LEGACY_LINE_STYLES[i % len(LEGACY_LINE_STYLES)], LEGACY_ARROW, r["id"])
                for i, r in enumerate(rows)
            ],
        )

    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def _set_meta(self, key: str, value: str) -> None:
        self.conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))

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

    @property
    def vault_id(self) -> str:
        return self.get_meta("vault_id") or "unknown"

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

    def due_alarms(self, now: str | None = None) -> list[Note]:
        """Live notes whose alarm time has come and that haven't been announced yet."""
        rows = self.conn.execute(
            "SELECT id, alarm FROM notes WHERE deleted = 0 AND alarm != '' AND alarm_fired = 0 "
            "ORDER BY alarm"
        ).fetchall()
        limit = _clean_alarm(now) or utc_now()
        # Stored alarms are all UTC in one ISO format (see _clean_alarm), so they compare as
        # text; one edited by hand into another format is cleaned (or skipped), never a crash.
        due = [r["id"] for r in rows if "" < _clean_alarm(r["alarm"]) <= limit]
        return [n for note_id in due if (n := self.get_note(note_id))]

    def mark_alarm_fired(self, note_id: str) -> None:
        with self.transaction():
            self.conn.execute("UPDATE notes SET alarm_fired = 1 WHERE id = ?", (note_id,))

    def pending_alarm_count(self) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM notes WHERE deleted = 0 AND alarm != '' AND alarm_fired = 0"
        ).fetchone()
        return int(row["n"])

    def manual_tags(self, note_id: str) -> list[str]:
        """The note's tags that were added by hand rather than written as #tags in its text."""
        return [
            r["tag"]
            for r in self.conn.execute(
                "SELECT tag FROM tags WHERE note_id = ? AND source = 'manual' ORDER BY tag",
                (note_id,),
            )
        ]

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

    # --- search -----------------------------------------------------------

    def search(
        self,
        query: str,
        include_deleted: bool = False,
        include_related_tags: bool = False,
    ) -> list[str]:
        """Ids of notes matching *query*; supports `tag:name` filters."""
        text, tag_filters = split_query(query)
        tokens = re.findall(r"\w+", text)
        deleted_clause = "" if include_deleted else " AND n.deleted = 0"
        if not tokens:
            ids = [
                r["id"]
                for r in self.conn.execute(
                    "SELECT id FROM notes n WHERE 1 = 1"
                    + deleted_clause
                    + " ORDER BY modified DESC"
                )
            ]
        elif self.has_fts and not _UNSPACED_SCRIPT_RE.search(text):
            match = " ".join(f'"{t}"*' for t in tokens)
            ids = [
                r["note_id"]
                for r in self.conn.execute(
                    "SELECT f.note_id FROM notes_fts f JOIN notes n ON n.id = f.note_id "
                    "WHERE notes_fts MATCH ?"
                    + deleted_clause
                    + " ORDER BY bm25(notes_fts, 0.0, 6.0, 1.0, 3.0)",
                    (match,),
                )
            ]
        else:
            sql = "SELECT id FROM notes n WHERE 1 = 1" + deleted_clause
            params: list[str] = []
            for t in tokens:
                like = "%" + _like_escape(t) + "%"
                sql += (
                    " AND (n.title LIKE ? ESCAPE '\\' OR n.body LIKE ? ESCAPE '\\' OR EXISTS "
                    "(SELECT 1 FROM tags t WHERE t.note_id = n.id AND t.tag LIKE ? ESCAPE '\\'))"
                )
                params += [like, like, like]
            ids = [r["id"] for r in self.conn.execute(sql + " ORDER BY modified DESC", params)]
        if tag_filters:
            tagged = self.notes_with_tags(tag_filters, include_related=include_related_tags)
            ids = [i for i in ids if i in tagged]
        return ids

    def rebuild_search_index(self) -> None:
        """Recreate the full-text index from the notes."""
        if not self.has_fts:
            return
        with self.transaction():
            self.conn.execute("DELETE FROM notes_fts")
            self.conn.execute(
                "INSERT INTO notes_fts (note_id, title, body, tags) "
                "SELECT n.id, n.title, n.body, "
                "COALESCE((SELECT group_concat(tag, ' ') FROM tags WHERE note_id = n.id), '') "
                "FROM notes n"
            )

    # --- tags -------------------------------------------------------------

    def all_tags(self) -> list[tuple[str, int]]:
        return [
            (r["tag"], r["n"])
            for r in self.conn.execute(
                "SELECT t.tag, COUNT(*) AS n FROM tags t JOIN notes n ON n.id = t.note_id "
                "WHERE n.deleted = 0 GROUP BY t.tag ORDER BY t.tag"
            )
        ]

    def notes_by_tag(self, include_deleted: bool = True) -> dict[str, set[str]]:
        """The notes under each tag; a tag also holds its nested tags' notes, so "math" has
        those of "math/algebra"."""
        sql = "SELECT t.note_id, t.tag FROM tags t"
        if not include_deleted:
            sql += " JOIN notes n ON n.id = t.note_id WHERE n.deleted = 0"
        notes: dict[str, set[str]] = defaultdict(set)
        for r in self.conn.execute(sql):
            parts = r["tag"].split("/")
            for depth in range(1, len(parts) + 1):
                notes["/".join(parts[:depth])].add(r["note_id"])
        return notes

    def notes_with_tags(
        self,
        tags: Iterable[str],
        match_all: bool = True,
        include_related: bool = False,
    ) -> set[str]:
        """Notes filed under the tags, or under what they cover in the tag ontology."""
        wanted = [t for t in map(normalize_tag, tags) if t]
        if not wanted:
            return set()
        notes = self.notes_by_tag()
        graph = self.tag_graph()
        sets = [
            set().union(*(notes.get(name, ()) for name in graph.expand(tag, include_related)))
            for tag in wanted
        ]
        return set.intersection(*sets) if match_all else set.union(*sets)

    def tag_filter_counts(self, include_related: bool = False) -> list[tuple[str, int]]:
        """Each tag or ontology concept that finds live notes, with how many a filter on it
        shows: its own, its nested tags' and those the ontology adds."""
        notes = self.notes_by_tag(include_deleted=False)
        graph = self.tag_graph()
        counts = (
            (name, set().union(*(notes.get(t, ()) for t in graph.expand(name, include_related))))
            for name in self.all_tag_names()
        )
        return [(name, len(found)) for name, found in counts if found]

    # --- tag ontology -----------------------------------------------------

    def all_tag_names(self) -> list[str]:
        """Tags on notes and concepts that exist only in the ontology, in display order."""
        names = {r["tag"] for r in self.conn.execute("SELECT tag FROM tags")}
        names.update(
            r["name"]
            for r in self.conn.execute(
                "SELECT source AS name FROM tag_relationships "
                "UNION SELECT target FROM tag_relationships"
            )
        )
        return sorted(names, key=fold)

    def tag_relationships(self) -> list[TagRelationship]:
        return [
            TagRelationship(r["source"], r["target"], r["relation_type"])
            for r in self.conn.execute(
                "SELECT source, target, relation_type FROM tag_relationships "
                "ORDER BY source, target, relation_type"
            )
        ]

    def tag_graph(self) -> TagGraph:
        return TagGraph(self.tag_relationships())

    def _relationship_key(self, source: str, target: str, relation_type: str) -> tuple[str, str]:
        if relation_type not in TAG_RELATION_TYPES:
            raise VaultError(_("Unknown tag relationship type."))
        source, target = normalize_tag(source), normalize_tag(target)
        # Synonyms and related tags have no direction: each pair is stored one way only.
        return (source, target) if relation_type == "parent" else tuple(sorted((source, target)))

    def add_tag_relationship(self, source: str, target: str, relation_type: str) -> TagRelationship:
        source, target = self._relationship_key(source, target, relation_type)
        if not source or not target or source == target:
            raise VaultError(_("Enter two different tags."))
        if relation_type == "parent" and source in self.tag_graph().descendants(target):
            raise VaultError(_("That parent relationship would create a cycle."))
        with self.transaction():
            self.conn.execute(
                "INSERT OR IGNORE INTO tag_relationships (source, target, relation_type) "
                "VALUES (?, ?, ?)",
                (source, target, relation_type),
            )
        self._changed("tags")
        return TagRelationship(source, target, relation_type)

    def remove_tag_relationship(self, source: str, target: str, relation_type: str) -> None:
        source, target = self._relationship_key(source, target, relation_type)
        with self.transaction():
            self.conn.execute(
                "DELETE FROM tag_relationships "
                "WHERE source = ? AND target = ? AND relation_type = ?",
                (source, target, relation_type),
            )
        self._changed("tags")

    # --- link types -------------------------------------------------------

    def _insert_link_type(self, lt: LinkType, position: int) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO link_types (id, label, inverse_label, color, directed, builtin, "
            "position, line_style, arrow, start_arrow) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                lt.id,
                lt.label,
                lt.inverse_label,
                lt.color,
                int(lt.directed),
                int(lt.builtin),
                position,
                lt.line_style,
                lt.arrow,
                lt.start_arrow,
            ),
        )

    def link_types(self) -> list[LinkType]:
        return [
            LinkType(
                r["id"],
                r["label"],
                r["inverse_label"],
                r["color"],
                bool(r["directed"]),
                bool(r["builtin"]),
                r["line_style"] if r["line_style"] in LINE_STYLES else "solid",
                r["arrow"] if r["arrow"] in TARGET_TIPS else "triangle",
                r["start_arrow"] if r["start_arrow"] in START_TIPS else "none",
            )
            for r in self.conn.execute("SELECT * FROM link_types ORDER BY position, label")
        ]

    def link_type_map(self) -> dict[str, LinkType]:
        return {lt.id: lt for lt in self.link_types()}

    def save_link_type(self, lt: LinkType) -> LinkType:
        lt.id = slugify_type(lt.id or lt.label)
        if not lt.id:
            raise UnsafeInputError(_("A link type needs a name."))
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", lt.color or ""):
            lt.color = "#8A8A8A"
        if lt.line_style not in LINE_STYLES:
            lt.line_style = "solid"
        if lt.arrow not in TARGET_TIPS:
            lt.arrow = "triangle"
        if lt.start_arrow not in START_TIPS:
            lt.start_arrow = "none"
        lt.label = lt.label.strip()[:60] or lt.id
        if lt.directed:
            lt.inverse_label = lt.inverse_label.strip()[:60] or default_reverse_name(lt.label)[:60]
        else:
            lt.inverse_label = lt.label  # an undirected type reads the same from both notes
        existing = self.conn.execute(
            "SELECT builtin, position FROM link_types WHERE id = ?", (lt.id,)
        ).fetchone()
        position = (
            existing["position"]
            if existing
            else self.conn.execute(
                "SELECT COALESCE(MAX(position), 0) + 1 FROM link_types"
            ).fetchone()[0]
        )
        lt.builtin = bool(existing["builtin"]) if existing else False
        with self.transaction():
            self._insert_link_type(lt, position)
        self._changed("types")
        return lt

    def delete_link_type(self, type_id: str) -> None:
        """Remove one of your own link types; its links become "related" links."""
        if type_id == "related":
            raise VaultError(_("The default link type cannot be removed."))
        row = self.conn.execute(
            "SELECT builtin FROM link_types WHERE id = ?", (type_id,)
        ).fetchone()
        if row is not None and row["builtin"]:
            raise VaultError(_("Built-in link types can be renamed and restyled but not removed."))
        with self.transaction():
            for r in self.conn.execute(
                "SELECT src, dst, origin, EXISTS (SELECT 1 FROM links r WHERE r.src = l.src"
                " AND r.dst = l.dst AND r.type = 'related') AS covered FROM links l WHERE type = ?",
                (type_id,),
            ).fetchall():
                old = Link(r["src"], r["dst"], type_id, r["origin"])
                if r["covered"]:
                    self._journal_link("link.remove", old, None)
                else:
                    new = Link(r["src"], r["dst"], "related", r["origin"])
                    self._journal_link("link.retype", old, new)
            # Re-type existing links, except where an equivalent "related" link is already
            # there (the links table has no PRIMARY KEY since schema 7).
            self.conn.execute(
                "INSERT INTO links (src, dst, type, origin, created) "
                "SELECT src, dst, 'related', origin, created FROM links l "
                "WHERE l.type = ? AND NOT EXISTS ("
                "  SELECT 1 FROM links r WHERE r.src = l.src AND r.dst = l.dst AND r.type = 'related'"
                ")",
                (type_id,),
            )
            self.conn.execute("DELETE FROM links WHERE type = ?", (type_id,))
            self.conn.execute("DELETE FROM link_types WHERE id = ?", (type_id,))
        self._changed("types")

    def _valid_type(self, type_id: str | None) -> str:
        type_id = slugify_type(type_id or "related")
        row = self.conn.execute("SELECT 1 FROM link_types WHERE id = ?", (type_id,)).fetchone()
        return type_id if row else "related"

    # --- links ------------------------------------------------------------

    def add_link(
        self, src: str, dst: str, link_type: str = "related", origin: str = "manual"
    ) -> bool:
        if src == dst or not self.note_exists(src, True) or not self.note_exists(dst, True):
            return False
        link_type = self._valid_type(link_type)
        with self.transaction():
            if not settings.get(settings.LINKS_ALLOW_DUPLICATE, False):
                # The same link again achieves nothing — between the same notes, same type,
                # same direction; for an undirected type, either end may write it.
                reverse = " OR (src = ? AND dst = ?)" if not self._type_directed(link_type) else ""
                row = self.conn.execute(
                    "SELECT 1 FROM links WHERE ((src = ? AND dst = ?)" + reverse + ") AND type = ?",
                    (src, dst, dst, src, link_type) if reverse else (src, dst, link_type),
                ).fetchone()
                if row is not None:
                    return False
            cur = self.conn.execute(
                "INSERT INTO links (src, dst, type, origin, created) VALUES (?, ?, ?, ?, ?)",
                (src, dst, link_type, origin, utc_now()),
            )
            if cur.rowcount > 0:
                self._journal_link("link.add", None, Link(src, dst, link_type, origin))
        self._changed("links")
        return cur.rowcount > 0

    def _type_directed(self, type_id: str) -> bool:
        lt = next((t for t in self.link_types() if t.id == type_id), None)
        return lt.directed if lt else True

    def remove_link(self, src: str, dst: str, link_type: str | None = None) -> None:
        with self.transaction():
            for r in self.conn.execute(
                "SELECT type, origin FROM links WHERE src = ? AND dst = ?"
                + ("" if link_type is None else " AND type = ?"),
                (src, dst) if link_type is None else (src, dst, link_type),
            ).fetchall():
                self._journal_link("link.remove", Link(src, dst, r["type"], r["origin"]), None)
            if link_type is None:
                self.conn.execute("DELETE FROM links WHERE src = ? AND dst = ?", (src, dst))
            else:
                self.conn.execute(
                    "DELETE FROM links WHERE src = ? AND dst = ? AND type = ?",
                    (src, dst, link_type),
                )
        self._changed("links")

    def change_link_type(self, src: str, dst: str, old_type: str, new_type: str) -> None:
        new_type = self._valid_type(new_type)
        if old_type == new_type:
            return
        with self.transaction():
            old = self.conn.execute(
                "SELECT origin FROM links WHERE src = ? AND dst = ? AND type = ?",
                (src, dst, old_type),
            ).fetchone()
            if old is None:
                return
            exists = self.conn.execute(
                "SELECT 1 FROM links WHERE src = ? AND dst = ? AND type = ?",
                (src, dst, new_type),
            ).fetchone()
            self._journal_link(
                "link.retype",
                Link(src, dst, old_type, old["origin"]),
                Link(src, dst, new_type, "manual"),
            )
            if exists is not None:
                self.conn.execute(
                    "DELETE FROM links WHERE src = ? AND dst = ? AND type = ?",
                    (src, dst, old_type),
                )
            else:
                self.conn.execute(
                    "UPDATE links SET type = ?, origin = 'manual' WHERE src = ? AND dst = ? AND type = ?",
                    (new_type, src, dst, old_type),
                )
        self._changed("links")

    def reverse_link(self, src: str, dst: str, link_type: str) -> None:
        """Flip a link's direction (dst -> src), keeping its type."""
        with self.transaction():
            row = self.conn.execute(
                "SELECT origin FROM links WHERE src = ? AND dst = ? AND type = ?",
                (src, dst, link_type),
            ).fetchone()
            if row is None or row["origin"] in TEXT_ORIGINS:
                return  # links written in the text are reversed by editing the text
            self._journal_link(
                "link.reverse",
                Link(src, dst, link_type, row["origin"]),
                Link(dst, src, link_type, "manual"),
            )
            self.conn.execute(
                "DELETE FROM links WHERE src = ? AND dst = ? AND type = ?", (src, dst, link_type)
            )
            exists = self.conn.execute(
                "SELECT 1 FROM links WHERE src = ? AND dst = ? AND type = ?",
                (dst, src, link_type),
            ).fetchone()
            if exists is None:
                self.conn.execute(
                    "INSERT INTO links (src, dst, type, origin, created) VALUES (?, ?, ?, 'manual', ?)",
                    (dst, src, link_type, utc_now()),
                )
        self._changed("links")

    def _links(self, where: str, params: tuple) -> list[Link]:
        return [
            Link(r["src"], r["dst"], r["type"], r["origin"])
            for r in self.conn.execute(
                "SELECT l.* FROM links l JOIN notes a ON a.id = l.src JOIN notes b ON b.id = l.dst "
                "WHERE a.deleted = 0 AND b.deleted = 0" + where + " ORDER BY l.created",
                params,
            )
        ]

    def links_from(self, note_id: str) -> list[Link]:
        return self._links(" AND l.src = ?", (note_id,))

    def links_to(self, note_id: str) -> list[Link]:
        return self._links(" AND l.dst = ?", (note_id,))

    def all_links(self) -> list[Link]:
        return self._links("", ())

    def count_links(self) -> int:
        """How many links all_links() lists: those between notes not in the Trash."""
        return self.conn.execute(
            "SELECT COUNT(*) FROM links l JOIN notes a ON a.id = l.src JOIN notes b ON b.id = l.dst "
            "WHERE a.deleted = 0 AND b.deleted = 0"
        ).fetchone()[0]

    def neighbors(self, note_id: str) -> set[str]:
        return {l.dst for l in self.links_from(note_id)} | {l.src for l in self.links_to(note_id)}

    def _text_links(self, note: Note) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
        """The links *note*'s text declares: ({(target, type)}, {(source, type)}), the
        second for reverse names (discussed_by::[[A]] declares A -> this note)."""
        outgoing: set[tuple[str, str]] = set()
        incoming: set[tuple[str, str]] = set()
        wikilinks = find_wikilinks(note.body)
        if not wikilinks:
            return outgoing, incoming
        by_title: dict[str, str] = {}
        for r in self.conn.execute(
            "SELECT id, title FROM notes WHERE deleted = 0 ORDER BY id DESC"
        ):
            by_title[fold(r["title"].strip())] = r["id"]
        tokens = link_type_tokens(self.link_types())
        for wl in wikilinks:
            other = (
                wl.target
                if is_valid_note_id(wl.target) and self.note_exists(wl.target, True)
                else by_title.get(fold(wl.target))
            )
            if not other or other == note.id:
                continue
            type_id, reverse = tokens.get(wl.link_type or "", ("related", False))
            (incoming if reverse else outgoing).add((other, type_id))
        return outgoing, incoming

    def _sync_inline_links(self, note: Note, follow: bool = True, mirror: str = "") -> None:
        """Make the links written in *note*'s text match the text (see save_note for
        *mirror*)."""
        want_out, want_in = self._text_links(note)
        have_out = {
            (r["dst"], r["type"])
            for r in self.conn.execute(
                "SELECT dst, type FROM links WHERE src = ? AND origin = 'inline'", (note.id,)
            )
        }
        have_in = {
            (r["src"], r["type"])
            for r in self.conn.execute(
                "SELECT src, type FROM links WHERE dst = ? AND origin = 'inline-reverse'",
                (note.id,),
            )
        }
        dropped: set[str] = set()
        for dst, link_type in have_out - want_out:
            self.conn.execute(
                "DELETE FROM links WHERE src = ? AND dst = ? AND type = ? AND origin = 'inline'",
                (note.id, dst, link_type),
            )
            dropped.add(dst)
        for src, link_type in have_in - want_in:
            self.conn.execute(
                "DELETE FROM links WHERE src = ? AND dst = ? AND type = ? "
                "AND origin = 'inline-reverse'",
                (src, note.id, link_type),
            )
            dropped.add(src)
        now = utc_now()
        for dst, link_type in want_out - have_out:
            # The links table has no PRIMARY KEY since schema 7 (Options may allow the same
            # link twice), so existence must be checked: the same link stored under the other
            # inline origin must not be duplicated.
            row = self.conn.execute(
                "SELECT 1 FROM links WHERE src = ? AND dst = ? AND type = ?",
                (note.id, dst, link_type),
            ).fetchone()
            if row is None:
                self.conn.execute(
                    "INSERT INTO links (src, dst, type, origin, created) VALUES (?, ?, ?, 'inline', ?)",
                    (note.id, dst, link_type, now),
                )
        for src, link_type in want_in - have_in:
            row = self.conn.execute(
                "SELECT 1 FROM links WHERE src = ? AND dst = ? AND type = ?",
                (src, note.id, link_type),
            ).fetchone()
            if row is None:
                self.conn.execute(
                    "INSERT INTO links (src, dst, type, origin, created) "
                    "VALUES (?, ?, ?, 'inline-reverse', ?)",
                    (src, note.id, link_type, now),
                )
        if mirror in ("top", "bottom"):
            self._mirror_links(
                note,
                added=[(o, t, False) for o, t in want_out - have_out]
                + [(o, t, True) for o, t in want_in - have_in],
                removed=[(o, t, False) for o, t in have_out - want_out]
                + [(o, t, True) for o, t in have_in - want_in],
                where=mirror,
            )
        # Both notes may write the same link (A: discusses::[[B]], B: discussed_by::[[A]]),
        # which is stored once, under whichever text came first. When one text drops it, the
        # other note's text may still declare it: let that note put it back.
        if follow:
            for other in dropped:
                row = self.conn.execute(
                    "SELECT body FROM notes WHERE id = ? AND deleted = 0", (other,)
                ).fetchone()
                if row is not None:
                    self._sync_inline_links(Note(id=other, body=row["body"]), follow=False)

    def _mirror_line(self, note: Note, other: str, type_id: str, reverse: bool) -> str | None:
        """The line *other* would write for the link *note* writes to it (reverse: written
        with the type's reverse name), or None if it can't be written unambiguously."""
        types = self.link_types()
        lt = next((t for t in types if t.id == type_id), None)
        if lt is None:
            return None
        # Seen from the other end, a forward link reads backwards and a reverse one forwards.
        token = lt.id if reverse else reverse_token(lt, types)
        if token is None:
            return None
        title = (note.title or "").strip()
        same = self.conn.execute(
            "SELECT COUNT(*) FROM notes WHERE deleted = 0 AND title = ? COLLATE NOCASE", (title,)
        ).fetchone()[0]
        plain = title and same == 1 and not re.search(r"[\[\]|#\n]", title)
        return f"{token}::[[{title if plain else note.id}]]"

    def _mirror_links(
        self,
        note: Note,
        added: list[tuple[str, str, bool]],
        removed: list[tuple[str, str, bool]],
        where: str,
    ) -> None:
        """Write links added to *note*'s text into the linked notes' texts, and take out
        the lines written that way for links that left it."""
        undirected = {t.id for t in self.link_types() if not t.directed}
        changed: dict[str, Note] = {}
        for other, type_id, reverse, adding in [(*a, True) for a in added] + [
            (*r, False) for r in removed
        ]:
            target = changed.get(other) or self.get_note(other)
            if target is None or target.deleted:
                continue
            line = self._mirror_line(note, other, type_id, reverse)
            if line is None:
                continue
            if adding:
                # Already said there, in either direction for an undirected type?
                out, inc = self._text_links(target)
                said = inc if not reverse else out
                if (note.id, type_id) in said or (
                    type_id in undirected and (note.id, type_id) in out | inc
                ):
                    continue
                target.body = _add_line(target.body, line, where)
            else:
                body = _remove_line(target.body, line)
                if body == target.body:
                    continue
                target.body = body
            changed[other] = target
        for target in changed.values():
            self._write_note(target, touch=True)
        if changed:
            self._changed("notes")

    # --- assets -----------------------------------------------------------

    def add_image(self, data: bytes, original_name: str = "") -> str:
        """Store image bytes content-addressed; returns the asset name."""
        if len(data) > MAX_IMAGE_BYTES:
            raise UnsafeInputError(_("Images larger than 25 MB are not supported."))
        ext = sniff_image_type(data)
        if ext is None:
            raise UnsafeInputError(_("Unsupported image format. Use PNG, JPEG, GIF, WebP or BMP."))
        name = hashlib.sha256(data).hexdigest()[:20] + "." + ext
        path = self.assets_dir / name
        with self.transaction():
            if not path.exists():
                tmp = path.with_suffix(path.suffix + ".tmp")
                tmp.write_bytes(data)
                os.replace(tmp, path)
                self._rollback_paths.add(path)
            self.conn.execute(
                "INSERT OR IGNORE INTO assets (name, original_name, size, created) VALUES (?, ?, ?, ?)",
                (name, Path(original_name).name[:200], len(data), utc_now()),
            )
        return name

    def add_image_file(self, path: str | Path) -> str:
        path = Path(path)
        if path.stat().st_size > MAX_IMAGE_BYTES:
            raise UnsafeInputError(_("Images larger than 25 MB are not supported."))
        return self.add_image(path.read_bytes(), path.name)

    def asset_path(self, name: str) -> Path | None:
        if not is_valid_asset_name(name):
            return None
        path = self.assets_dir / name
        return path if path.is_file() else None

    # --- flashcards -------------------------------------------------------

    @staticmethod
    def _row_to_card(r: sqlite3.Row) -> Flashcard:
        return Flashcard(
            r["id"], r["note_id"], r["front"], r["back"], r["kind"], r["source"], r["anki_note_id"]
        )

    def cards_for(self, note_id: str) -> list[Flashcard]:
        return [
            self._row_to_card(r)
            for r in self.conn.execute(
                "SELECT * FROM flashcards WHERE note_id = ? ORDER BY source DESC, id", (note_id,)
            )
        ]

    def cards_for_notes(self, note_ids: Iterable[str] | None = None) -> list[Flashcard]:
        rows = self.conn.execute(
            "SELECT c.* FROM flashcards c JOIN notes n ON n.id = c.note_id WHERE n.deleted = 0 ORDER BY c.note_id, c.id"
        )
        wanted = None if note_ids is None else set(note_ids)
        return [self._row_to_card(r) for r in rows if wanted is None or r["note_id"] in wanted]

    def card_counts(self) -> dict[str, int]:
        return {
            r["note_id"]: r["n"]
            for r in self.conn.execute(
                "SELECT note_id, COUNT(*) AS n FROM flashcards GROUP BY note_id"
            )
        }

    def save_card(self, card: Flashcard) -> Flashcard:
        card.kind = "cloze" if card.kind == "cloze" else "basic"
        with self.transaction():
            if card.id is None:
                cur = self.conn.execute(
                    "INSERT INTO flashcards (note_id, front, back, kind, source) VALUES (?, ?, ?, ?, ?)",
                    (card.note_id, card.front, card.back, card.kind, card.source),
                )
                card.id = cur.lastrowid
            else:
                self.conn.execute(
                    "UPDATE flashcards SET front = ?, back = ?, kind = ? WHERE id = ?",
                    (card.front, card.back, card.kind, card.id),
                )
        self._changed("cards")
        return card

    def delete_card(self, card_id: int) -> None:
        with self.transaction():
            self.conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))
        self._changed("cards")

    def set_anki_note_id(self, card_id: int, anki_note_id: int | None) -> None:
        with self.transaction():
            self.conn.execute(
                "UPDATE flashcards SET anki_note_id = ? WHERE id = ?", (anki_note_id, card_id)
            )

    def _sync_inline_cards(self, note: Note) -> None:
        found = {(c.kind, c.front): c.back for c in extract_inline_cards(note.body)}
        existing = {
            (r["kind"], r["front"]): (r["id"], r["back"])
            for r in self.conn.execute(
                "SELECT id, kind, front, back FROM flashcards WHERE note_id = ? AND source = 'inline'",
                (note.id,),
            )
        }
        for key, (card_id, back) in existing.items():
            if key not in found:
                self.conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))
            elif found[key] != back:
                self.conn.execute(
                    "UPDATE flashcards SET back = ? WHERE id = ?", (found[key], card_id)
                )
        for (kind, front), back in found.items():
            if (kind, front) not in existing:
                self.conn.execute(
                    "INSERT INTO flashcards (note_id, front, back, kind, source) VALUES (?, ?, ?, ?, 'inline')",
                    (note.id, front, back, kind),
                )

    # --- spaced repetition state -----------------------------------------

    def review_state(self, card_id: int) -> ReviewState:
        r = self.conn.execute("SELECT * FROM reviews WHERE card_id = ?", (card_id,)).fetchone()
        if r is None:
            return ReviewState(card_id)
        return ReviewState(card_id, r["ease"], r["interval"], r["reps"], r["lapses"], r["due"])

    def save_review(self, state: ReviewState) -> None:
        with self.transaction():
            self.conn.execute(
                "INSERT OR REPLACE INTO reviews (card_id, ease, interval, reps, lapses, due) VALUES (?, ?, ?, ?, ?, ?)",
                (state.card_id, state.ease, state.interval, state.reps, state.lapses, state.due),
            )
        self._changed("reviews")

    def due_cards(
        self, today: date | None = None, note_ids: Iterable[str] | None = None
    ) -> list[Flashcard]:
        today_s = (today or date.today()).isoformat()
        due_ids = {
            r["id"]
            for r in self.conn.execute(
                "SELECT c.id FROM flashcards c LEFT JOIN reviews r ON r.card_id = c.id "
                "WHERE r.card_id IS NULL OR r.due <= ?",
                (today_s,),
            )
        }
        return [c for c in self.cards_for_notes(note_ids) if c.id in due_ids]

    # --- link-suggestion feedback ----------------------------------------

    def record_feedback(self, a: str, b: str, label: int) -> None:
        a, b = _pair(a, b)
        with self.transaction():
            self.conn.execute(
                "INSERT OR REPLACE INTO suggestion_feedback (a, b, label, created) VALUES (?, ?, ?, ?)",
                (a, b, int(bool(label)), utc_now()),
            )
        self._changed("feedback")

    def feedback(self) -> dict[tuple[str, str], int]:
        return {
            (r["a"], r["b"]): r["label"]
            for r in self.conn.execute("SELECT a, b, label FROM suggestion_feedback")
        }

    def reset_feedback(self) -> None:
        with self.transaction():
            self.conn.execute("DELETE FROM suggestion_feedback")
        self._changed("feedback")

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

    # --- backups ----------------------------------------------------------

    def backup(self, dest_dir: Path, keep: int = 10) -> Path:
        """Write a consistent copy of the database and prune old copies."""
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / f"zettel-{datetime.now():%Y%m%d-%H%M%S}.db"
        out = sqlite3.connect(dest)
        try:
            self.conn.backup(out)
        finally:
            out.close()
        backups = sorted(dest_dir.glob("zettel-*.db"))
        for old in backups[:-keep] if keep > 0 else []:
            with contextlib.suppress(OSError):
                old.unlink()
        return dest

    @staticmethod
    def last_backup_date(dest_dir: Path) -> date | None:
        backups = sorted(dest_dir.glob("zettel-*.db"))
        if not backups:
            return None
        try:
            return datetime.strptime(backups[-1].stem[7:15], "%Y%m%d").date()
        except ValueError:
            return None
