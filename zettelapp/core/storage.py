"""The vault: a folder holding a SQLite database and an assets directory.

All SQL uses bound parameters. Text that reaches the full-text index is
turned into quoted tokens, so user input never forms query syntax.

Vault is put together from parts, one module per concern in zettelapp/core/vault/: the schema
and its migrations (schema.py), notes and the trash (notes.py), tags and the tag ontology
(tags.py), links and link types (links.py), search (search.py), alarms (alarms.py), review
data (review.py), the change journal (journal.py), and images and backups (files.py). This
module opens and closes a vault, groups writes into transactions and tells listeners what
changed; it is also where the rest of the program imports the vault from.
"""

from __future__ import annotations

import contextlib
import sqlite3
import uuid
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from zettelapp.core.vault.alarms import AlarmsMixin
from zettelapp.core.vault.base import VaultError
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
from zettelapp.core.vault.notes import MAX_BODY, MAX_TITLE, NotesMixin
from zettelapp.core.vault.review import ReviewMixin
from zettelapp.core.vault.schema import SCHEMA_VERSION, SchemaMixin
from zettelapp.core.vault.search import SearchMixin, split_query
from zettelapp.core.vault.tags import TagsMixin
from zettelapp.i18n import _

# What other modules import from here. Most of it is defined in the parts Vault inherits, and
# stays importable from here all the same; tests/test_journal.py builds journal rows with _pack.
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


class Vault(
    SchemaMixin,
    NotesMixin,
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
        self._owners: tuple[int, dict[str, list[str]]] | None = None  # see _title_owners
        self._ids_taken: tuple[str, datetime] | None = None  # see new_note_id
        self._bulk: tuple[set[str], set[str]] | None = None  # see bulk_writes
        # Who the journal says made the changes: the user, unless a caller says otherwise
        # (see acting). What the user does directly is a batch per operation (an outermost
        # transaction), so "undo this batch" takes back that one thing; a fixed batch (an
        # agent's session, an import, a sync round) holds everything done until it ends.
        self.actor = "user"
        self.via = ""
        self.batch = uuid.uuid4().hex
        self.batch_fixed = False
        self._operation = 0  # counts outermost transactions
        self._batch_operation = -1  # the operation self.batch was started for
        self._session_row: int | None = None  # the journal row saves may still fold into
        self._flag = ""  # marks the rows journaled meanwhile: restored, undone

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
            vault._watch_titles()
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
            self._operation += 1
            self.conn.execute("BEGIN")
            self._pending_changes.clear()
            self._rollback_paths.clear()
        self._transaction_depth += 1
        try:
            yield
        except BaseException:
            self._transaction_depth -= 1
            if outermost:
                self._roll_back()
            raise
        else:
            self._transaction_depth -= 1
            if outermost:
                try:
                    self.conn.commit()
                except BaseException:
                    self._roll_back()
                    raise
                changes = tuple(sorted(self._pending_changes))
                self._pending_changes.clear()
                self._rollback_paths.clear()
                for kind in changes:
                    self._emit_changed(kind)

    def _roll_back(self) -> None:
        self.conn.rollback()
        for path in self._rollback_paths:
            path.unlink(missing_ok=True)
        self._pending_changes.clear()
        self._rollback_paths.clear()
        self._forget_titles()  # what was read or counted meanwhile may no longer be so
        self._ids_taken = None

    def _changed(self, kind: str) -> None:
        if self._transaction_depth:
            self._pending_changes.add(kind)
            return
        self._emit_changed(kind)

    def _emit_changed(self, kind: str) -> None:
        self.generation += 1
        for listener in list(self.listeners):
            listener(kind)
        # a purge can't be undone: nothing of the note was kept
