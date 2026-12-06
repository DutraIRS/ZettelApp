"""Windows, by its own conventions:

- notes (user documents) live in the Documents known folder, which may be redirected to
  OneDrive, so it is resolved through SHGetKnownFolderPath;
- logs, backups and caches are machine-local, under %LOCALAPPDATA%;
- preferences are stored by QSettings in the registry (HKCU\\Software).
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from zettelapp import APP_NAME
from zettelapp.platforms import Platform


class Windows(Platform):
    """Windows 10 and 11."""

    # --- where files go -------------------------------------------------------------------

    def system_documents_dir(self) -> Path:
        return _known_folder_documents() or Path.home() / "Documents"

    def local_data_dir(self) -> Path:
        base = os.environ.get("LOCALAPPDATA")
        root = Path(base) if base else Path.home() / "AppData" / "Local"
        return root / APP_NAME

    def cache_dir(self) -> Path:
        return self.local_data_dir() / "Cache"

    def runtime_dir(self) -> Path:
        return self.local_data_dir()  # pipes and events have names, not files

    def config_dir(self) -> Path | None:
        return None  # the registry

    def make_private_dirs(self) -> None:
        pass  # %LOCALAPPDATA% is the user's own already

    # --- the file manager -----------------------------------------------------------------

    def reveal(self, path: str | Path) -> None:
        path = Path(path)
        if path.is_file():
            # Full path: a bare "explorer" would be looked up in the current folder first.
            explorer = Path(os.environ.get("WINDIR", r"C:\Windows")) / "explorer.exe"
            subprocess.Popen([str(explorer), "/select,", str(path)])  # noqa: S603 - list args
        else:
            os.startfile(str(path if path.is_dir() else path.parent))  # noqa: S606


def _known_folder_documents() -> Path | None:
    import ctypes
    from ctypes import wintypes

    class GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

    # FOLDERID_Documents {FDD39AD0-238F-46AF-ADB4-6C85480369C7}
    folder_id = GUID(
        0xFDD39AD0,
        0x238F,
        0x46AF,
        (ctypes.c_ubyte * 8)(0xAD, 0xB4, 0x6C, 0x85, 0x48, 0x03, 0x69, 0xC7),
    )
    path_ptr = ctypes.c_wchar_p()
    try:
        result = ctypes.windll.shell32.SHGetKnownFolderPath(
            ctypes.byref(folder_id), 0, None, ctypes.byref(path_ptr)
        )
        if result != 0 or not path_ptr.value:
            return None
        return Path(path_ptr.value)
    except OSError:
        return None
    finally:
        if path_ptr:
            ctypes.windll.ole32.CoTaskMemFree(path_ptr)
