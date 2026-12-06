"""Android, where everything is app-private (scoped storage):

- notes live in the app's private storage too (see Android.documents_dir);
- logs, backups and preferences live under the app's private data directory, which the
  Android shell hands over at start-up (Chaquopy: the files directory);
- the small UI cache lives under the app's private cache directory;
- API keys are encrypted with a key kept in the Android Keystore (core/Secrets.kt).
"""

from __future__ import annotations

import os
from pathlib import Path

from zettelapp import APP_NAME, URL_SCHEME
from zettelapp.platforms import Platform, SecretStore

# The Android shell registers its private directories at start-up (Python inside Chaquopy
# cannot discover them on its own); they override the environment's.
_BASE: Path | None = None
_CACHE: Path | None = None


def set_dirs(base: str | Path | None, cache: str | Path | None) -> None:
    """Register the app's private data and cache directories (the Android shell)."""
    global _BASE, _CACHE
    _BASE = Path(base) if base else None
    _CACHE = Path(cache) if cache else None


def _base() -> Path:
    """The app's private storage root, as handed over by the shell or the environment."""
    if _BASE:
        return _BASE
    for var in ("ANDROID_PRIVATE", "ANDROID_ARGUMENT"):
        value = os.environ.get(var)
        if value:
            return Path(value)
    return Path.home()


class KeystoreSecrets:
    """API keys through the app's Secrets object (Kotlin), which encrypts each one with a key
    the Android Keystore holds: the values persist, and only this app can read them."""

    MAX_CHARS = 4096

    def _secrets(self):
        from java import jclass  # type: ignore[import-not-found]  # Chaquopy's bridge

        return jclass("com.dutrairs.zettelapp.core.Secrets")

    def available(self) -> bool:
        try:
            return bool(self._secrets().available())
        except Exception:  # not under Chaquopy, or the class isn't there
            return False

    def too_long(self, value: str) -> bool:
        return len(value) > self.MAX_CHARS

    def set(self, target: str, value: str) -> None:
        self._secrets().set(target, value)

    def get(self, target: str) -> str | None:
        value = self._secrets().get(target)
        return None if value is None else str(value)

    def delete(self, target: str) -> None:
        self._secrets().delete(target)

    def delete_all(self, prefix: str) -> int:
        return int(self._secrets().deleteAll(prefix))


class Android(Platform):
    """Android, under the app's native shell."""

    # --- where files go -------------------------------------------------------------------

    def documents_dir(self) -> Path:
        # App-private storage, always (the tests' override included): scoped storage mounts the
        # shared Documents folder but denies SQLite the locking it needs, and a ZettelApp folder
        # left there by an older install (different UID) is permanently inaccessible. Shared
        # access can return via the Storage Access Framework if ever needed.
        return _base() / "Documents"

    def local_data_dir(self) -> Path:
        return _base() / APP_NAME

    def cache_dir(self) -> Path:
        base = _CACHE or Path(os.environ.get("CACHE_DIR") or str(_base() / "cache"))
        return base / APP_NAME

    def config_dir(self) -> Path | None:
        return None  # preferences are a JSON file in local_data_dir() (settings.py)

    def make_private_dirs(self) -> None:
        pass  # the app's storage is its own already

    # --- the file manager -----------------------------------------------------------------

    def reveal(self, path: str | Path) -> None:
        """Nothing: no screen of the phone app shows a file in another app, and Android 7+
        refuses to hand one over by its file:// path (that takes a FileProvider)."""

    # --- zettelapp:// links ---------------------------------------------------------------

    def register_links(self) -> None:
        pass  # AndroidManifest.xml registers them, as the app installs

    def unregister_links(self) -> None:
        pass  # they go with the app

    def links_command(self) -> str | None:
        return f"{URL_SCHEME}://note/%s"

    # --- secrets --------------------------------------------------------------------------

    def secret_store(self) -> SecretStore | None:
        return KeystoreSecrets()
