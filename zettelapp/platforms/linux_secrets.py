"""Secrets in the freedesktop Secret Service (GNOME Keyring, KWallet and others implement
it) through libsecret, as items with the attributes ``application=ZettelApp`` and
``name=ZettelApp/<name>``. Linux only: Linux.secret_store() loads it.
"""

from __future__ import annotations

import ctypes

from zettelapp.i18n import _

_MAX_CHARS = 4096  # generous: D-Bus carries far more than any API key

# The freedesktop Secret Service through libsecret (GNOME Keyring, KWallet, …).
_lib = None
for _name in ("libsecret-1.so.0", "libsecret-1.so"):
    try:
        _lib = ctypes.CDLL(_name)
        break
    except OSError:
        continue

_SERVICE_OK: bool | None = None  # answered once a keyring daemon has been asked

if _lib is not None:
    _SECRET_SCHEMA_ATTRIBUTE_STRING = 0
    _SECRET_SERVICE_OPEN_SESSION = 1 << 1
    _SECRET_SEARCH_ALL = 1 << 0
    _SECRET_SEARCH_UNLOCK = 1 << 1
    _SECRET_SEARCH_LOAD_SECRETS = 1 << 2

    class _GList(ctypes.Structure):
        pass

    _GList._fields_ = [
        ("data", ctypes.c_void_p),
        ("next", ctypes.POINTER(_GList)),
        ("prev", ctypes.POINTER(_GList)),
    ]

    class _GError(ctypes.Structure):
        _fields_ = [
            ("domain", ctypes.c_uint32),  # GQuark
            ("code", ctypes.c_int),
            ("message", ctypes.c_char_p),
        ]

    _lib.g_object_unref.argtypes = [ctypes.c_void_p]
    _lib.g_object_unref.restype = None
    _lib.g_free.argtypes = [ctypes.c_void_p]
    _lib.g_free.restype = None
    _lib.g_error_free.argtypes = [ctypes.POINTER(_GError)]
    _lib.g_error_free.restype = None
    _lib.g_list_free.argtypes = [ctypes.c_void_p]
    _lib.g_list_free.restype = None
    _lib.g_hash_table_lookup.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    _lib.g_hash_table_lookup.restype = ctypes.c_char_p

    _lib.secret_schema_new.restype = ctypes.c_void_p
    _lib.secret_schema_new.argtypes = [ctypes.c_char_p, ctypes.c_int]

    # SecretSchema is a ref-counted boxed type, not a GObject: release with
    # secret_schema_unref (older libsecret builds name it secret_schema_free).
    if hasattr(_lib, "secret_schema_unref"):
        _free_schema = _lib.secret_schema_unref
    else:
        _free_schema = _lib.secret_schema_free
    _free_schema.restype = None
    _free_schema.argtypes = [ctypes.c_void_p]
    _lib._free_schema = _free_schema

    _lib.secret_service_get_sync.restype = ctypes.c_void_p
    _lib.secret_service_get_sync.argtypes = [
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.POINTER(_GError)),
    ]

    _lib.secret_password_store_sync.restype = ctypes.c_int
    _lib.secret_password_store_sync.argtypes = [
        ctypes.c_void_p,  # schema
        ctypes.c_char_p,  # collection
        ctypes.c_char_p,  # label
        ctypes.c_char_p,  # password
        ctypes.c_void_p,  # cancellable
        ctypes.POINTER(ctypes.POINTER(_GError)),
    ]  # then attribute pairs, NULL-terminated (variadic)

    _lib.secret_password_lookup_sync.restype = ctypes.c_void_p
    _lib.secret_password_lookup_sync.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.POINTER(_GError)),
    ]  # then attribute pairs, NULL-terminated (variadic)
    # Every function used needs its argtypes: without them ctypes passes the schema
    # pointer as a 32-bit int, which cuts off pointers above 4 GB (memory allocated by
    # another thread, or the heap of a PIE Python such as most distributions' builds).
    _lib.secret_password_clear_sync.restype = ctypes.c_int
    _lib.secret_password_clear_sync.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.POINTER(_GError)),
    ]  # then attribute pairs, NULL-terminated (variadic)
    _lib.secret_password_free.restype = None
    _lib.secret_password_free.argtypes = [ctypes.c_void_p]  # wipes, then frees
    _lib.g_hash_table_unref.restype = None
    _lib.g_hash_table_unref.argtypes = [ctypes.c_void_p]

    _lib.secret_password_search_sync.restype = ctypes.POINTER(_GList)
    _lib.secret_password_search_sync.argtypes = [
        ctypes.c_void_p,
        ctypes.c_int,  # SecretSearchFlags
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.POINTER(_GError)),
    ]  # then attribute pairs, NULL-terminated (variadic)

    _lib.secret_item_get_attributes.restype = ctypes.c_void_p
    _lib.secret_item_get_attributes.argtypes = [ctypes.c_void_p]

    _lib.secret_item_delete_sync.restype = ctypes.c_int
    _lib.secret_item_delete_sync.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.POINTER(_GError)),
    ]


def _schema() -> int:
    """The ZettelApp schema; the Secret Service matches items by its attributes."""
    schema = _lib.secret_schema_new(
        b"org.zettelapp.Secret",
        0,
        b"application",
        _SECRET_SCHEMA_ATTRIBUTE_STRING,
        b"name",
        _SECRET_SCHEMA_ATTRIBUTE_STRING,
        None,
    )
    if not schema:
        raise OSError(_("Could not talk to the system keyring."))
    return schema


def _raise_gerror(error, fallback: str) -> None:
    """Raise OSError for the GError libsecret set in *error* (a GError**), freeing it."""
    detail = ""
    if error:  # not NULL
        message = error.contents.message
        detail = message.decode("utf-8", errors="replace") if message else ""
        _lib.g_error_free(error)
    raise OSError(f"{fallback} ({detail})" if detail else fallback)


class SecretService:
    """The desktop's Secret Service, when libsecret is installed and a keyring answers."""

    def available(self) -> bool:
        global _SERVICE_OK
        if _lib is None:
            return False
        if _SERVICE_OK is None:
            error = ctypes.POINTER(_GError)()
            # OPEN_SESSION talks to the service (starting it if D-Bus can): a bus without any
            # Secret Service then means memory-only keys, not an error on every save.
            service = _lib.secret_service_get_sync(
                _SECRET_SERVICE_OPEN_SESSION, None, ctypes.byref(error)
            )
            if service:
                _lib.g_object_unref(service)
                _SERVICE_OK = True
            else:
                if error:
                    _lib.g_error_free(error)
                _SERVICE_OK = False
        return _SERVICE_OK

    def too_long(self, value: str) -> bool:
        return len(value) > _MAX_CHARS

    def set(self, target: str, value: str) -> None:
        schema = _schema()
        error = ctypes.POINTER(_GError)()
        ok = _lib.secret_password_store_sync(
            schema,
            None,  # the default collection
            f"ZettelApp: {target}".encode(),
            value.encode("utf-8"),
            None,
            ctypes.byref(error),
            b"application",
            b"ZettelApp",
            b"name",
            target.encode("utf-8"),
            None,
        )
        _lib._free_schema(schema)
        if not ok:
            _raise_gerror(error, _("Could not save to the system keyring."))

    def get(self, target: str) -> str | None:
        schema = _schema()
        error = ctypes.POINTER(_GError)()
        pointer = _lib.secret_password_lookup_sync(
            schema,
            None,
            ctypes.byref(error),
            b"application",
            b"ZettelApp",
            b"name",
            target.encode("utf-8"),
            None,
        )
        _lib._free_schema(schema)
        if not pointer:
            if error:
                _raise_gerror(error, _("Could not read from the system keyring."))
            return None  # no such secret
        try:
            return ctypes.string_at(pointer).decode("utf-8")
        finally:
            _lib.secret_password_free(pointer)

    def delete(self, target: str) -> None:
        schema = _schema()
        error = ctypes.POINTER(_GError)()
        ok = _lib.secret_password_clear_sync(
            schema,
            None,
            ctypes.byref(error),
            b"application",
            b"ZettelApp",
            b"name",
            target.encode("utf-8"),
            None,
        )
        _lib._free_schema(schema)
        if not ok:
            _raise_gerror(error, _("Could not remove from the system keyring."))

    def delete_all(self, prefix: str) -> int:
        schema = _schema()
        error = ctypes.POINTER(_GError)()
        # UNLOCK | ALL | LOAD_SECRETS: the item may live in a locked collection and
        # gnome-keyring only returns the full set through the loading search path.
        items = _lib.secret_password_search_sync(
            schema,
            _SECRET_SEARCH_ALL | _SECRET_SEARCH_UNLOCK | _SECRET_SEARCH_LOAD_SECRETS,
            None,
            ctypes.byref(error),
            b"application",
            b"ZettelApp",
            None,
        )
        _lib._free_schema(schema)
        if not items:
            if error:
                _raise_gerror(error, _("Could not read from the system keyring."))
            return 0  # none stored
        wanted = prefix.encode("utf-8")
        count = 0
        node = items
        while node:
            item = node.contents.data
            if item:
                attributes = _lib.secret_item_get_attributes(ctypes.c_void_p(item))
                name_bytes = _lib.g_hash_table_lookup(attributes, b"name") if attributes else None
                if attributes:
                    _lib.g_hash_table_unref(attributes)  # name_bytes is a copy (c_char_p)
                if name_bytes and bytes(name_bytes).startswith(wanted):
                    item_error = ctypes.POINTER(_GError)()
                    if _lib.secret_item_delete_sync(
                        ctypes.c_void_p(item), None, ctypes.byref(item_error)
                    ):
                        count += 1
                    elif item_error:
                        _lib.g_error_free(item_error)
                _lib.g_object_unref(ctypes.c_void_p(item))
            node = node.contents.next
        _lib.g_list_free(items)
        return count
