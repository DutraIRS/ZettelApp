"""Windows, by its own conventions:

- notes (user documents) live in the Documents known folder, which may be redirected to
  OneDrive, so it is resolved through SHGetKnownFolderPath;
- logs, backups and caches are machine-local, under %LOCALAPPDATA%;
- preferences are stored by QSettings in the registry (HKCU\\Software);
- zettelapp:// links are registered for the user under HKCU (no admin rights), unless the
  Microsoft Store package's manifest registers them.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from zettelapp import APP_NAME, APP_USER_MODEL_ID, URL_SCHEME
from zettelapp.platforms import Platform

PROTOCOL_KEY = rf"Software\Classes\{URL_SCHEME}"
# Lets Windows show toasts for an app without a Start menu shortcut (the portable copy).
APP_ID_KEY = rf"Software\Classes\AppUserModelId\{APP_USER_MODEL_ID}"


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

    # --- zettelapp:// links ---------------------------------------------------------------

    def packaged(self) -> bool:
        return is_packaged()

    def register_links(self) -> None:
        import winreg

        command = launch_command()
        icon_source = sys.executable if getattr(sys, "frozen", False) else command.split('"')[1]
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, PROTOCOL_KEY) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f"URL:{APP_NAME} note link")
            winreg.SetValueEx(key, "URL Protocol", 0, winreg.REG_SZ, "")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, PROTOCOL_KEY + r"\DefaultIcon") as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, f'"{icon_source}",0')
        with winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, PROTOCOL_KEY + r"\shell\open\command"
        ) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)
        # The app's name and icon for its alarm toasts, which open notes through these links.
        from zettelapp.paths import resource_path

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APP_ID_KEY) as key:
            winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
            icon = resource_path("icon-256.png")
            if icon.exists():
                winreg.SetValueEx(key, "IconUri", 0, winreg.REG_SZ, str(icon))

    def unregister_links(self) -> None:
        import winreg

        for sub in (r"\shell\open\command", r"\shell\open", r"\shell", r"\DefaultIcon", ""):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, PROTOCOL_KEY + sub)
            except OSError:
                pass
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, APP_ID_KEY)
        except OSError:
            pass

    def links_command(self) -> str | None:
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, PROTOCOL_KEY + r"\shell\open\command"
            ) as key:
                return winreg.QueryValueEx(key, "")[0]
        except OSError:
            return None


def is_packaged() -> bool:
    """True when running from an MSIX package (the Microsoft Store build): Windows then
    registers zettelapp:// links from the package's manifest, and the Store updates the app."""
    import ctypes
    from ctypes import wintypes

    length = wintypes.UINT(0)
    try:
        # ERROR_INSUFFICIENT_BUFFER (122) means there is a package name to fetch;
        # APPMODEL_ERROR_NO_PACKAGE (15700) means an ordinary process.
        result = ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(length), None)
    except (AttributeError, OSError):
        return False
    return result == 122


def launch_command() -> str:
    """The command line Windows runs for zettelapp:// links."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" "%1"'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else Path(sys.executable)
    return f'"{exe}" -m zettelapp "%1"'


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
