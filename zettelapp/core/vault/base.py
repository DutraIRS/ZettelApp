"""What the parts of the vault share.

Each part is a mixin: a class of Vault's methods for one concern, which only works as part of
Vault (zettelapp/core/storage.py), the class that inherits them all.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any


class VaultError(RuntimeError):
    pass


def _like_escape(text: str) -> str:
    """*text* inside a LIKE pattern with ESCAPE '\\': its \\, % and _ match only themselves."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class VaultBase:
    """The base of every part: the state Vault.__init__ sets up, declared for type checkers."""

    folder: Path
    conn: sqlite3.Connection
    readonly: bool
    generation: int
    listeners: list[Callable[[str], None]]
    has_fts: bool
    _transaction_depth: int
    _pending_changes: set[str]
    _rollback_paths: set[Path]
    _owners: tuple[int, dict[str, list[str]]] | None
    _ids_taken: tuple[str, datetime] | None
    _bulk: tuple[set[str], set[str]] | None
    actor: str
    via: str
    batch: str
    batch_fixed: bool
    _operation: int
    _batch_operation: int
    _session_row: int | None
    _flag: str

    if TYPE_CHECKING:
        # A part calls what other parts define, and they only meet in Vault: a type checker
        # looking at one part alone takes those calls on trust.
        def __getattr__(self, name: str) -> Any: ...
