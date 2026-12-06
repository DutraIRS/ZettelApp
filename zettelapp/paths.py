"""Where the app keeps its files: each system's own places, which zettelapp.platforms knows
(Windows' known folders and %LOCALAPPDATA%, the XDG base directories, Android's app-private
storage), under the names the rest of the app uses.
"""

from __future__ import annotations

import sys
from pathlib import Path

from zettelapp import APP_NAME, platforms


def documents_dir() -> Path:
    """The user's Documents folder, which holds the default vault."""
    return platforms.current().documents_dir()


def local_data_dir() -> Path:
    """Machine-local data: logs, backups, the semantic search model."""
    return platforms.current().local_data_dir()


def cache_dir() -> Path:
    """Non-essential files the app can rebuild (theme indicator images)."""
    return platforms.current().cache_dir()


def runtime_dir() -> Path:
    """The private per-user folder for sockets and locks."""
    return platforms.current().runtime_dir()


def default_vault_dir() -> Path:
    return documents_dir() / APP_NAME


def logs_dir() -> Path:
    return local_data_dir() / "Logs"


def backups_dir() -> Path:
    return local_data_dir() / "Backups"


def config_dir() -> Path | None:
    """Where QSettings keeps ZettelApp.conf on Linux; None where preferences live elsewhere."""
    return platforms.current().config_dir()


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def make_private_dirs() -> None:
    """Linux: settings, logs, backups, the search index and the cache are readable by this
    user only (0700 folders), whatever the umask; Windows gives %LOCALAPPDATA% the same
    protection. Notes stay in the Documents folder with the user's own permissions."""
    platforms.current().make_private_dirs()


def resource_path(*parts: str) -> Path:
    """Path to a bundled resource, both from source and in a PyInstaller build."""
    base = getattr(sys, "_MEIPASS", None)
    root = Path(base) / "zettelapp" if base else Path(__file__).resolve().parent
    return root.joinpath("resources", *parts)
