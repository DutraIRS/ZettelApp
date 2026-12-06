"""Linux, by the freedesktop conventions, which the base Platform already follows for files:

- notes live in ~/Documents (or xdg-user-dir DOCUMENTS, which follows the desktop's
  localisation and redirections);
- logs, backups and the semantic search model live under $XDG_DATA_HOME/ZettelApp (default
  ~/.local/share/ZettelApp);
- the small UI cache lives under $XDG_CACHE_HOME/ZettelApp (default ~/.cache/ZettelApp);
- preferences are stored by QSettings as ~/.config/ZettelApp/ZettelApp.conf;
- the single-instance socket and the MCP switch's lock live in the private
  $XDG_RUNTIME_DIR/ZettelApp, which ends with the user's session;
- zettelapp:// links (on Anki cards) open the app through a user-local desktop entry, what a
  system package's own desktop file does by itself.

A file is shown in the file manager selected: with Dolphin on KDE Plasma when it is the default
file manager, else through the org.freedesktop.FileManager1 D-Bus service, which another file
manager may own (a plain folder opens otherwise).

Alarms go to the desktop's notification service (org.freedesktop.Notifications, see
zettelapp.ui.notifications), which every desktop has, unlike a tray (GNOME has none). API keys go
to the Secret Service through libsecret (linux_secrets.py).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from zettelapp import APP_NAME, URL_SCHEME
from zettelapp.platforms import AlarmNotifier, Platform, SecretStore

DESKTOP_FILE_CONTENT = """[Desktop Entry]
Type=Application
Version=1.0
Name=ZettelApp
GenericName=Zettelkasten
Comment=A Zettelkasten that helps you connect ideas
Exec={exec} %u
Terminal=false
NoDisplay=true
Categories=Office;ProjectManagement;
MimeType=x-scheme-handler/{scheme};
StartupWMClass=ZettelApp
"""


class Linux(Platform):
    """A Linux desktop: GNOME, KDE Plasma, Xfce and the others."""

    # --- the file manager -----------------------------------------------------------------

    def reveal(self, path: str | Path) -> None:
        path = Path(path)
        if not path.is_dir() and path.exists():
            if _dolphin_select(path) or _file_manager_show_items(path):
                return
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path if path.is_dir() else path.parent)))

    # --- zettelapp:// links ---------------------------------------------------------------

    def register_links(self) -> None:
        """Install a user-local desktop entry and make it the zettelapp:// handler."""
        path = desktop_file_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            DESKTOP_FILE_CONTENT.format(exec=launch_command(), scheme=URL_SCHEME), encoding="utf-8"
        )
        _set_mime_handler(path.name)
        _update_desktop_database(path.parent)

    def unregister_links(self) -> None:
        """Remove the user-local desktop entry, if it is ours."""
        path = desktop_file_path()
        if path.exists() and f"x-scheme-handler/{URL_SCHEME}" in path.read_text(encoding="utf-8"):
            path.unlink(missing_ok=True)
            _update_desktop_database(path.parent)

    def links_command(self) -> str | None:
        """The Exec line of the desktop entry handling zettelapp:// links, if any."""
        for directory in _applications_dirs():
            for name in (
                f"{APP_NAME.lower()}.desktop",
                "io.github.dutrairs.zettelapp.desktop",
                "com.dutrairs.ZettelApp.desktop",
            ):
                entry = directory / name
                if not entry.is_file():
                    continue
                text = entry.read_text(encoding="utf-8", errors="replace")
                if f"x-scheme-handler/{URL_SCHEME}" not in text:
                    continue
                for line in text.splitlines():
                    if line.startswith("Exec="):
                        return line.removeprefix("Exec=").strip()
        return None

    # --- notifications --------------------------------------------------------------------

    def alarm_notifier(
        self, on_click: Callable[[str], None], parent: object | None = None
    ) -> AlarmNotifier | None:
        from zettelapp.ui.notifications import DesktopNotifier

        return DesktopNotifier(on_click, parent)

    # --- secrets --------------------------------------------------------------------------

    def secret_store(self) -> SecretStore:
        from zettelapp.platforms.linux_secrets import SecretService

        return SecretService()


def _dolphin_select(target: Path) -> bool:
    """On KDE Plasma with Dolphin as the default file manager, select *target* in Dolphin: the
    FileManager1 name may belong to another file manager (Nautilus, say, installed alongside)."""
    desktops = {d.strip().casefold() for d in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")}
    dolphin = shutil.which("dolphin")
    if "kde" not in desktops or dolphin is None:
        return False
    if _default_folder_handler() != "org.kde.dolphin.desktop":
        return False
    from PySide6.QtCore import QProcess

    return QProcess.startDetached(dolphin, ["--select", str(target.absolute())])[0]


def _default_folder_handler() -> str:
    """The desktop file that opens folders (inode/directory), as xdg-mime reports it."""
    try:
        result = subprocess.run(  # noqa: S603 - fixed argument list
            ["xdg-mime", "query", "default", "inode/directory"],  # noqa: S607
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip()


def _file_manager_show_items(target: str | Path) -> bool:
    """Select *target* through org.freedesktop.FileManager1, the standard "show and select"
    service, when a file manager provides it: already running, or started on demand by D-Bus,
    which is how Thunar, Nautilus, Dolphin and Nemo install it."""
    try:
        from PySide6.QtCore import QUrl
        from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage
    except ImportError:  # pragma: no cover - QtDBus ships with PySide6-Essentials
        return False

    connection = QDBusConnection.sessionBus()
    if not connection.isConnected():
        return False
    service = "org.freedesktop.FileManager1"

    def ask_bus(method: str, *args):
        message = QDBusMessage.createMethodCall(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", method
        )
        message.setArguments(list(args))
        reply = connection.call(message, QDBus.CallMode.Block, 2000)
        if reply.type() != QDBusMessage.MessageType.ReplyMessage or not reply.arguments():
            return None
        return reply.arguments()[0]

    if ask_bus("NameHasOwner", service) is not True and service not in (
        ask_bus("ListActivatableNames") or []
    ):
        return False
    message = QDBusMessage.createMethodCall(
        service, "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1", "ShowItems"
    )
    uri = bytes(QUrl.fromLocalFile(str(Path(target).absolute())).toEncoded()).decode("ascii")
    message.setArguments([[uri], ""])
    connection.asyncCall(message)  # fire and forget: a file manager is opening
    return True


def _applications_dirs() -> list[Path]:
    """Where desktop entries may live, user-local first."""
    data_dirs = [os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")]
    data_dirs += os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    return [Path(d) / "applications" for d in data_dirs if d]


def desktop_file_path() -> Path:
    """The user-local desktop entry this registration writes."""
    return _applications_dirs()[0] / f"{APP_NAME.lower()}.desktop"


def _exec_argument(arg: str) -> str:
    """*arg* quoted for a desktop entry's Exec key: double quotes with \\ " ` $ escaped, %
    doubled, then backslashes doubled again because the key is itself an escaped string."""
    quoted = '"' + re.sub(r'([\\"`$])', r"\\\1", arg).replace("%", "%%") + '"'
    return quoted.replace("\\", "\\\\")


def launch_command() -> str:
    """Command a desktop entry should run for zettelapp:// links."""
    executable = _exec_argument(str(Path(sys.executable)))
    if getattr(sys, "frozen", False):
        return executable
    return f"{executable} -m {APP_NAME.lower()}"


def _set_mime_handler(entry_name: str) -> None:
    try:
        subprocess.run(  # noqa: S603 - fixed argument list
            ["xdg-mime", "default", entry_name, f"x-scheme-handler/{URL_SCHEME}"],  # noqa: S607
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass  # the desktop file alone is enough for most desktops


def _update_desktop_database(directory: Path) -> None:
    try:
        subprocess.run(  # noqa: S603 - fixed argument list
            ["update-desktop-database", str(directory)],  # noqa: S607
            capture_output=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass  # optional; desktops re-scan their application folders anyway
