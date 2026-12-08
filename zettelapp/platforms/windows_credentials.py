"""Secrets as generic credentials named "ZettelApp/<name>" in Windows Credential Manager, for the
current user on this computer (they do not roam). Windows only: Windows.secret_store() loads it.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from zettelapp.i18n import _

CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168
_MAX_BLOB = 5 * 512  # CRED_MAX_CREDENTIAL_BLOB_SIZE


class _CREDENTIAL(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


_PCREDENTIAL = ctypes.POINTER(_CREDENTIAL)
_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
_CredWrite = _advapi32.CredWriteW
_CredWrite.argtypes = [_PCREDENTIAL, wintypes.DWORD]
_CredWrite.restype = wintypes.BOOL
_CredRead = _advapi32.CredReadW
_CredRead.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.POINTER(_PCREDENTIAL),
]
_CredRead.restype = wintypes.BOOL
_CredDelete = _advapi32.CredDeleteW
_CredDelete.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_CredDelete.restype = wintypes.BOOL
_CredFree = _advapi32.CredFree
_CredFree.argtypes = [ctypes.c_void_p]
_CredFree.restype = None
_CredEnumerate = _advapi32.CredEnumerateW
_CredEnumerate.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(ctypes.POINTER(_PCREDENTIAL)),
]
_CredEnumerate.restype = wintypes.BOOL


class CredentialManager:
    """Windows Credential Manager, which every Windows has."""

    def available(self) -> bool:
        return True

    def too_long(self, value: str) -> bool:
        return len(value.encode("utf-16-le")) > _MAX_BLOB  # as Credential Manager's UI stores it

    def set(self, target: str, value: str) -> None:
        blob = value.encode("utf-16-le")  # same encoding as Credential Manager's own UI
        buffer = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
        try:
            cred = _CREDENTIAL()
            cred.Type = CRED_TYPE_GENERIC
            cred.TargetName = target
            cred.CredentialBlobSize = len(blob)
            cred.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
            cred.Persist = CRED_PERSIST_LOCAL_MACHINE
            cred.UserName = "ZettelApp"
            if not _CredWrite(ctypes.byref(cred), 0):
                raise OSError(
                    ctypes.get_last_error(), _("Could not save to Windows Credential Manager.")
                )
        finally:
            ctypes.memset(buffer, 0, len(blob))

    def get(self, target: str) -> str | None:
        pointer = _PCREDENTIAL()
        if not _CredRead(target, CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
            error = ctypes.get_last_error()
            if error == ERROR_NOT_FOUND:
                return None
            raise OSError(error, _("Could not read from Windows Credential Manager."))
        try:
            cred = pointer.contents
            blob = ctypes.string_at(cred.CredentialBlob, cred.CredentialBlobSize)
        finally:
            _CredFree(pointer)
        try:
            return blob.decode("utf-16-le")
        except UnicodeDecodeError:  # written by another tool as UTF-8
            return blob.decode("utf-8", errors="replace")

    def delete(self, target: str) -> None:
        if not _CredDelete(target, CRED_TYPE_GENERIC, 0):
            error = ctypes.get_last_error()
            if error != ERROR_NOT_FOUND:
                raise OSError(error, _("Could not remove from Windows Credential Manager."))

    def delete_all(self, prefix: str) -> int:
        count = wintypes.DWORD()
        found = ctypes.POINTER(_PCREDENTIAL)()
        if not _CredEnumerate(prefix + "*", 0, ctypes.byref(count), ctypes.byref(found)):
            return 0  # none stored (ERROR_NOT_FOUND)
        try:
            targets = [
                found[i].contents.TargetName
                for i in range(count.value)
                if found[i].contents.Type == CRED_TYPE_GENERIC
            ]
        finally:
            _CredFree(found)
        return sum(
            1
            for t in targets
            if t and t.startswith(prefix) and _CredDelete(t, CRED_TYPE_GENERIC, 0)
        )
