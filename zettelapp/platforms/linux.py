"""Linux, by the freedesktop conventions, which the base Platform already follows for files:

- notes live in ~/Documents (or xdg-user-dir DOCUMENTS, which follows the desktop's
  localisation and redirections);
- logs, backups and the semantic search model live under $XDG_DATA_HOME/ZettelApp (default
  ~/.local/share/ZettelApp);
- the small UI cache lives under $XDG_CACHE_HOME/ZettelApp (default ~/.cache/ZettelApp);
- preferences are stored by QSettings as ~/.config/ZettelApp/ZettelApp.conf;
- the single-instance socket and the MCP switch's lock live in the private
  $XDG_RUNTIME_DIR/ZettelApp, which ends with the user's session.

A file is shown in the file manager selected: with Dolphin on KDE Plasma when it is the default
file manager, else through the org.freedesktop.FileManager1 D-Bus service, which another file
manager may own (a plain folder opens otherwise).
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from zettelapp.platforms import Platform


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
