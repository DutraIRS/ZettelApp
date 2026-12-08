"""API keys and other secrets, kept in the system's secret store.

The platform says which store that is (Platform.secret_store): Windows keeps secrets as generic
credentials named "ZettelApp/<name>" in Windows Credential Manager, for the current user on
this computer (they do not roam); Linux keeps them in the freedesktop Secret Service (GNOME
Keyring, KWallet and others implement it) through libsecret; Android encrypts them with a key
the Android Keystore holds. This module checks names and values and adds the "ZettelApp/"
prefix.

Nothing is written to the registry, settings or vault by this module, and
secret values are never logged. When no secret store is available, secrets live
in memory for the current session only.
"""

from __future__ import annotations

import re

from zettelapp import platforms
from zettelapp.i18n import _

PREFIX = "ZettelApp/"
_NAME_RE = re.compile(r"^[\w./-]{1,100}$")
_MAX_CHARS = 4096  # in memory, as generous as the Secret Service
_memory: dict[str, str] = {}


def secrets_available() -> bool:
    """True when secrets persist securely (Credential Manager or the Secret Service)."""
    store = platforms.current().secret_store()
    return store is not None and store.available()


def _store() -> platforms.SecretStore | None:
    """Where secrets go: the system's store, or None to keep them in memory."""
    return platforms.current().secret_store() if secrets_available() else None


def _target(name: str) -> str:
    if not isinstance(name, str) or not _NAME_RE.match(name):
        raise ValueError(_("Invalid secret name."))
    return PREFIX + name


def _checked(name: str, value: str | None) -> str:
    target = _target(name)
    if not isinstance(value, str) or not value:
        raise ValueError(_("The secret is empty."))
    store = platforms.current().secret_store()
    if store.too_long(value) if store is not None else len(value) > _MAX_CHARS:
        raise ValueError(_("The secret is too long."))
    return target


def set_secret(name: str, value: str) -> None:
    target = _checked(name, value)
    store = _store()
    if store is None:
        _memory[target] = value
    else:
        store.set(target, value)


def get_secret(name: str) -> str | None:
    target = _target(name)
    store = _store()
    return _memory.get(target) if store is None else store.get(target)


def delete_secret(name: str) -> None:
    target = _target(name)
    store = _store()
    if store is None:
        _memory.pop(target, None)
    else:
        store.delete(target)


def delete_all() -> int:
    """Remove every ZettelApp secret (when the user deletes their data). Returns how many."""
    store = _store()
    if store is not None:
        return store.delete_all(PREFIX)
    doomed = [t for t in _memory if t.startswith(PREFIX)]
    for target in doomed:
        del _memory[target]
    return len(doomed)
