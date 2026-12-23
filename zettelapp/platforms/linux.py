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

The desktop's own fonts, accent colour (GNOME's, KDE's or the settings portal's) and, on GNOME,
its dark style are read here; zettelapp.ui.theme listens to the portal for changes.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from zettelapp import (
    APP_NAME,
    DESKTOP_ID,
    HOMEPAGE_URL,
    REPO_URL,
    SNAP_STORE_URL,
    URL_SCHEME,
    platforms,
)
from zettelapp.platforms import MATH_FONTS, AlarmNotifier, Fonts, Platform, SecretStore

DEB_INSTALL_DIR = Path("/usr/lib/ZettelApp")  # where the .deb puts the app (build-linux.sh)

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

        if (folder := path if path.is_dir() else path.parent).is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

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

    # --- the desktop's look ---------------------------------------------------------------

    xdg_desktop = True

    def fonts(self) -> Fonts:
        # The desktop's own UI font goes first (theme.adopt_desktop_fonts); these are the
        # fallbacks, and the whole list where no desktop reports a font (offscreen). Italics
        # use the same list, which adopt_desktop_fonts changes in place.
        ui = [
            "Adwaita Sans",
            "Cantarell",
            "Ubuntu",
            "Noto Sans",
            "DejaVu Sans",
            "Inter",
            "Liberation Sans",
            "Arial",
            "Sans Serif",
        ]
        return Fonts(
            ui=ui,
            italic=ui,
            code=["DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono", "Ubuntu Mono"],
            math=list(MATH_FONTS),
            math_code=None,
            graph="Segoe UI,sans-serif",
        )

    def accent_color(self, dark: bool) -> str | None:
        """GNOME's only on GNOME, KDE's only on KDE, the settings portal's where it provides one.
        None elsewhere (Xfce has no accent setting) and without a desktop, so the Windows
        default accent applies."""
        if not _has_desktop():
            return None
        desktops = _desktops()
        if "gnome" in desktops:
            color = _portal_accent() or _gnome_accent()
        elif "kde" in desktops:
            color = _kde_accent() or _portal_accent()
        else:
            color = _portal_accent()
        return _accent_shade(color, dark) if color else None

    def prefers_dark(self) -> bool | None:
        """On GNOME, its dark style setting (see _gnome_color_scheme); None elsewhere."""
        if not _has_desktop() or "gnome" not in _desktops():
            return None
        return _gnome_color_scheme()

    # --- the app's windows ----------------------------------------------------------------

    def set_app_id(self) -> None:
        # The Wayland app id and X11's _GTK_APPLICATION_ID: desktops find the window's desktop
        # entry (name, icon, taskbar grouping) by it. WM_CLASS stays "ZettelApp". Qt keeps it
        # until the first window, so it can be set before the QApplication exists.
        from PySide6.QtGui import QGuiApplication

        QGuiApplication.setDesktopFileName(DESKTOP_ID)

    def use_activation_token(self, token: object) -> bool:
        """Hand a Wayland activation token to Qt, which uses it once on the next activateWindow():
        GNOME and KWin only bring a window forward that presents one. It comes from the launch
        that asked for the window, or from the notification that was clicked."""
        if not (isinstance(token, str) and 0 < len(token) <= 512 and token.isprintable()):
            return False
        os.environ["XDG_ACTIVATION_TOKEN"] = token
        return True

    def single_instance_dir(self) -> Path | None:
        # The user's private runtime folder rather than the shared /tmp, where another account
        # could take the name first.
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        return self.runtime_dir() if runtime and os.path.isdir(runtime) else None

    # --- updates --------------------------------------------------------------------------

    def download_url(self, version: str | None) -> str:
        """The Snap Store for the Snap and the software centre for Flatpak; *version*'s .deb
        for the .deb install and its .tar.gz for the portable folder, as no store carries
        those; else the website, which lists every package."""
        if os.environ.get("SNAP"):
            return SNAP_STORE_URL
        if os.environ.get("FLATPAK_ID"):
            return f"appstream://{DESKTOP_ID}"
        if not getattr(sys, "frozen", False) or not version:
            return HOMEPAGE_URL
        release = f"{REPO_URL}/releases/download/v{version}/"
        if Path(sys.executable).resolve().parent == DEB_INSTALL_DIR:
            return release + "ZettelApp-Linux-amd64.deb"
        return release + "ZettelApp-Linux-x86_64.tar.gz"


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


# --- the desktop's look -----------------------------------------------------------------------


def _has_desktop() -> bool:
    """Whether the app runs on a desktop whose settings can be read (not offscreen)."""
    from PySide6.QtGui import QGuiApplication

    return (
        QGuiApplication.instance() is not None
        and QGuiApplication.platformName() not in platforms.NO_DESKTOP
    )


def _desktops() -> set[str]:
    """The desktops XDG_CURRENT_DESKTOP names, casefolded ("ubuntu:GNOME" names two)."""
    return {d.strip().casefold() for d in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")}


_GNOME_ACCENTS = {
    # libadwaita's named accent colours (GNOME 47+), as libadwaita itself defines them.
    "default": "#3584e4",
    "blue": "#3584e4",
    "teal": "#2190a4",
    "green": "#3a944a",
    "yellow": "#c88800",
    "orange": "#ed5b00",
    "red": "#e62d42",
    "pink": "#d56199",
    "purple": "#9141ac",
    "slate": "#6f8396",
}
# OKLab lightness of the Windows default accents (#005fb8 on light, #60cdff on dark): a desktop
# accent is darkened to at most the first on light backgrounds and lightened to at least the
# second on dark ones, as Windows picks a darker or lighter shade of its accent for each mode.
_ACCENT_LIGHTNESS = (0.49, 0.80)


def run_quietly(argv: list[str]) -> str | None:
    """Output of a small desktop tool (gsettings, gdbus), or None if it is missing or fails."""
    import subprocess

    try:
        result = subprocess.run(  # noqa: S603 - fixed argument lists
            argv, capture_output=True, text=True, timeout=2, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return result.stdout if result.returncode == 0 else None


def _portal_accent() -> str | None:
    """org.freedesktop.appearance accent-color from the XDG settings portal, which desktops
    with an accent setting provide (GNOME 47+, KDE Plasma 6…); also inside Flatpak and Snap."""
    import re

    from PySide6.QtGui import QColor

    out = run_quietly(
        [
            "gdbus",
            "call",
            "--session",
            "--timeout=1",
            "--dest=org.freedesktop.portal.Desktop",
            "--object-path=/org/freedesktop/portal/desktop",
            "--method=org.freedesktop.portal.Settings.ReadOne",
            "org.freedesktop.appearance",
            "accent-color",
        ]
    )
    number = r"\s*(-?[\d.]+(?:[eE][-+]?\d+)?)\s*"
    match = re.search(rf"\({number},{number},{number}\)", out or "")
    if not match:
        return None
    rgb = [float(v) for v in match.groups()]
    if not all(0.0 <= v <= 1.0 for v in rgb):  # out of range means "no accent colour set"
        return None
    return QColor.fromRgbF(*rgb).name()


def _gnome_accent() -> str | None:
    """GNOME's accent-color setting (GNOME 47+), by name."""
    out = run_quietly(["gsettings", "get", "org.gnome.desktop.interface", "accent-color"])
    return _GNOME_ACCENTS.get((out or "").strip().strip("'\"").lower())


def _kde_accent() -> str | None:
    """KDE Plasma's accent colour: the chosen one, else its colour scheme's selection colour."""
    import configparser
    import os

    from PySide6.QtGui import QColor

    config = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    kde = configparser.ConfigParser(interpolation=None, strict=True)
    try:
        kde.read(Path(config) / "kdeglobals", encoding="utf-8")
    except configparser.Error:
        pass  # a line configparser can't read; the rest has been read
    except (OSError, UnicodeDecodeError):
        return None
    for section, key in (("General", "AccentColor"), ("Colors:Selection", "BackgroundNormal")):
        value = kde.get(section, key, fallback="").strip()
        parts = value.split(",")
        if len(parts) in (3, 4) and all(p.strip().isdigit() for p in parts):
            r, g, b = (min(int(p), 255) for p in parts[:3])  # "61,174,233"
            return QColor(r, g, b).name()
        if value.startswith("#") and QColor(value).isValid():
            return QColor(value).name()
    return None


def _gnome_color_scheme() -> bool | None:
    """GNOME's dark style setting: True dark, False light ("default" is GNOME's light style),
    None when neither the settings portal nor gsettings answers. Asked only on GNOME, whose Qt
    platform theme guesses from the GTK theme at start (light for Adwaita, whatever the style)
    and catches up only when the setting changes."""
    import re

    out = run_quietly(
        [
            "gdbus",
            "call",
            "--session",
            "--timeout=1",
            "--dest=org.freedesktop.portal.Desktop",
            "--object-path=/org/freedesktop/portal/desktop",
            "--method=org.freedesktop.portal.Settings.ReadOne",
            "org.freedesktop.appearance",
            "color-scheme",
        ]
    )
    match = re.search(r"uint32 (\d+)", out or "")
    if match:
        return int(match.group(1)) == 1  # GNOME's "default" (0) is its light style
    out = run_quietly(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"])
    value = (out or "").strip().strip("'\"")
    return value == "prefer-dark" if value else None


def _accent_shade(color: str, dark: bool) -> str:
    """*color* with its OKLab lightness limited for the light or dark theme; hue and chroma kept
    (chroma reduced only as far as needed to stay displayable)."""
    from PySide6.QtGui import QColor

    def linear(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    def encoded(c: float) -> float:
        c = min(max(c, 0.0), 1.0)
        return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055

    def to_rgb(lightness: float, a: float, b: float) -> tuple[float, float, float]:
        l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
        m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
        s = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
        return (
            4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
        )

    q = QColor(color)
    red, green, blue = (linear(c) for c in (q.redF(), q.greenF(), q.blueF()))
    l = (0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue) ** (1 / 3)
    m = (0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue) ** (1 / 3)
    s = (0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue) ** (1 / 3)
    lightness = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    b = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    if dark:
        lightness = max(lightness, _ACCENT_LIGHTNESS[1])
    else:
        lightness = min(lightness, _ACCENT_LIGHTNESS[0])
    low, high = 0.0, 1.0  # the largest share of the chroma that stays inside sRGB
    for _step in range(20):
        mid = (low + high) / 2
        if all(-1e-4 <= c <= 1 + 1e-4 for c in to_rgb(lightness, a * mid, b * mid)):
            low = mid
        else:
            high = mid
    return QColor.fromRgbF(*(encoded(c) for c in to_rgb(lightness, a * low, b * low))).name()
