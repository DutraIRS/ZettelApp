"""The schema: the tables of a vault's database, the migrations that bring an older vault up
to date, and the meta table (the schema version, the vault's id)."""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import replace

from zettelapp.core.models import DEFAULT_LINK_TYPES, LEGACY_ARROW, LEGACY_LINE_STYLES, utc_now
from zettelapp.core.textutil import extract_hashtags
from zettelapp.core.vault.base import VaultBase, VaultError
from zettelapp.i18n import _

# 2: tags.source tells tags added by hand from #tags written in the text
# 3: link_types.line_style and link_types.arrow store how each link type is drawn
# 4: notes.alarm and notes.alarm_fired remind the user of a note at a chosen time
# 5: tag_relationships stores the optional tag ontology
# 6: link_types.start_arrow stores the tip at a link's start (both ends when undirected)
# 7: links lost their PRIMARY KEY, so Options can allow the same link twice
# 8: changes, the journal of every change to notes and links (docs/change-journal.md)
SCHEMA_VERSION = 8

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
    start_arrow TEXT NOT NULL DEFAULT 'none',
    transitive INTEGER NOT NULL DEFAULT 0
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


class SchemaMixin(VaultBase):
    """Creating and upgrading the database, and the meta table."""

    def _table_exists(self, name: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type IN ('table','view') AND name = ?", (name,)
        ).fetchone()
        return row is not None

    def _migrate(self) -> None:
        # executescript() commits any open transaction first, so the idempotent
        # CREATE ... IF NOT EXISTS scripts run on their own; upgrades run in one transaction.
        self.conn.executescript(_SCHEMA)
        # Columns that older versions do without: they still open the vault, so the schema's
        # version stays. The first came with sync conflicts, the second with transitive types.
        self._add_column("changes", "flag", "TEXT NOT NULL DEFAULT ''")
        self._add_column("link_types", "transitive", "INTEGER NOT NULL DEFAULT 0")
        try:
            self.conn.executescript(_FTS_SCHEMA)
        except sqlite3.OperationalError:
            pass  # SQLite built without FTS5: search falls back to LIKE.
        with self.transaction():
            version = self.get_meta("schema_version")
            if version is None:
                self._start_new_vault()
            elif int(version) > SCHEMA_VERSION:
                raise VaultError(_("This vault was created by a newer version of ZettelApp."))
            elif int(version) < SCHEMA_VERSION:
                self._upgrade_from(int(version))
                self._set_meta("schema_version", str(SCHEMA_VERSION))

    def _add_column(self, table: str, name: str, kind: str) -> None:
        columns = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})")}
        if name not in columns:
            self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}")
            self.conn.commit()

    def _start_new_vault(self) -> None:
        """A new vault's version, identity and date, and the default link types."""
        self._set_meta("schema_version", str(SCHEMA_VERSION))
        self._set_meta("vault_id", uuid.uuid4().hex)
        self._set_meta("created", utc_now())
        for pos, lt in enumerate(DEFAULT_LINK_TYPES):
            names = {"label": _(lt.label), "inverse_label": _(lt.inverse_label)}
            self._insert_link_type(replace(lt, **names), pos)

    def _upgrade_from(self, version: int) -> None:
        """Each upgrade from *version* on, in order (inside the caller's transaction)."""
        if version < 2:
            self._upgrade_to_v2()
        if version < 3:
            self._upgrade_to_v3()
        if version < 4:
            self._upgrade_to_v4()
        # 5 only adds tag_relationships, which _SCHEMA has just created.
        if version < 6:
            self._upgrade_to_v6()
        if version < 7:
            self._upgrade_to_v7()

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

    @property
    def vault_id(self) -> str:
        return self.get_meta("vault_id") or "unknown"
