"""What the vault keeps as files beside its database: images, in the assets folder, and
backups of the database."""

from __future__ import annotations

import contextlib
import hashlib
import os
import sqlite3
from datetime import date, datetime
from pathlib import Path

from zettelapp.core.models import utc_now
from zettelapp.core.security import (
    MAX_IMAGE_BYTES,
    UnsafeInputError,
    is_valid_asset_name,
    sniff_image_type,
)
from zettelapp.core.vault.base import VaultBase
from zettelapp.i18n import _


class FilesMixin(VaultBase):
    """Images, stored content-addressed in the assets folder, and backups of the database."""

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
                "INSERT OR IGNORE INTO assets (name, original_name, size, created) "
                "VALUES (?, ?, ?, ?)",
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
