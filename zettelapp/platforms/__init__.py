"""What differs between the systems the app runs on, behind one interface.

`current()` is the platform the app runs on, chosen at its first call: `Windows`, `Linux` or
`Android`, each in its own module here, or the plain `Platform` on any other system. The rest of
the app asks it instead of testing `sys.platform`, so a new port is one more module here; a test
picks a platform by setting `_current` (monkeypatch).

`Platform` is what a system gets unless its module says otherwise: the freedesktop conventions
(the XDG base directories), which Linux follows and an unknown Unix comes closest to.

No module here imports Qt when it loads: the core, the MCP server and the Android app use this
package too.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from zettelapp import APP_NAME, HOMEPAGE_URL

# Qt platforms without a desktop (tests, screenshots, the self-test): no desktop settings to read.
NO_DESKTOP = frozenset({"offscreen", "minimal", "minimalegl"})


@dataclass(frozen=True, kw_only=True)
class Alarm:
    """An alarm's notification, its words in the interface language."""

    note_id: str  # the note a click opens
    title: str
    body: str
    open: str  # the button that opens the note
    dismiss: str  # the button that closes the notification
    caption: str  # the small line under the text, e.g. "ZettelApp · Alarm"
    icon: Path | None = None  # the app's icon


# Formulas: a serif with real italics for letters and digits, close to Cambria; then a maths font
# (fonts-stix, fonts-lmodern or fonts-noto-core) for all the symbols the serif lacks.
MATH_FONTS = (
    "Noto Serif",
    "STIX Two Math",
    "Latin Modern Math",
    "Noto Sans Math",
    "DejaVu Serif",
    "Liberation Serif",
    "DejaVu Sans",
    "Symbola",
)


@dataclass(frozen=True)
class Fonts:
    """Font families for each kind of text, best first."""

    ui: list[str]
    italic: list[str]  # the interface's italics
    code: list[str]
    math: list[str]  # formulas
    math_code: list[str] | None  # \texttt in formulas; None for the code fonts
    graph: str  # Graphviz's fontname in the DOT export


class AlarmNotifier(Protocol):
    def notify(self, alarm: Alarm, on_error: Callable[[], None]) -> bool:
        """Show *alarm*; False when it can't be shown at all, and the caller shows the tray
        icon's balloon instead. *on_error* runs later if it turns out it couldn't be shown."""
        ...


class SecretStore(Protocol):
    """A system's store for API keys. Each secret's name arrives checked and prefixed
    ("ZettelApp/<name>", see core.secrets)."""

    def available(self) -> bool:
        """Whether secrets persist there securely (a keyring answers, say)."""
        ...

    def too_long(self, value: str) -> bool: ...

    def set(self, target: str, value: str) -> None: ...

    def get(self, target: str) -> str | None: ...

    def delete(self, target: str) -> None: ...

    def delete_all(self, prefix: str) -> int:
        """Remove every secret whose name starts with *prefix*; how many there were."""
        ...


class Platform:
    """The services that differ between systems, as an unknown Unix provides them."""

    # --- where files go -------------------------------------------------------------------

    def documents_dir(self) -> Path:
        """The user's Documents folder, which holds the default vault."""
        # Tests point it elsewhere, as they do the settings (ZETTELAPP_SETTINGS_FILE).
        override = os.environ.get("ZETTELAPP_DOCUMENTS_DIR")
        return Path(override) if override else self.system_documents_dir()

    def system_documents_dir(self) -> Path:
        """The desktop's Documents folder: ~/Documents, or the localised or redirected folder
        xdg-user-dir names."""
        return _xdg_documents() or Path.home() / "Documents"

    def local_data_dir(self) -> Path:
        """Machine-local data (logs, backups, the semantic search model):
        $XDG_DATA_HOME/ZettelApp, by default ~/.local/share/ZettelApp."""
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        return Path(base) / APP_NAME

    def cache_dir(self) -> Path:
        """Files the app can rebuild (theme indicator images): $XDG_CACHE_HOME/ZettelApp, by
        default ~/.cache/ZettelApp."""
        base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
        return Path(base) / APP_NAME

    def runtime_dir(self) -> Path:
        """The private per-user folder for sockets and locks, $XDG_RUNTIME_DIR/ZettelApp (the
        kernel empties it when the user's last session on this machine ends). Flatpak shares
        only $XDG_RUNTIME_DIR/app/<app id> between the app's instances, so that part is used
        there. Without a runtime folder (rare), local_data_dir()."""
        base = os.environ.get("XDG_RUNTIME_DIR")
        if not base or not os.path.isdir(base):
            return self.local_data_dir()
        flatpak_id = os.environ.get("FLATPAK_ID")
        root = Path(base) / "app" / flatpak_id if flatpak_id else Path(base)
        return root / APP_NAME

    def config_dir(self) -> Path | None:
        """Where QSettings keeps ZettelApp.conf ($XDG_CONFIG_HOME/ZettelApp, by default
        ~/.config/ZettelApp); None where preferences live elsewhere."""
        base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
        return Path(base) / APP_NAME

    def make_private_dirs(self) -> None:
        """Make settings, logs, backups, the search index and the cache readable by this user
        only (0700 folders), whatever the umask. Notes stay in the Documents folder with the
        user's own permissions."""
        for folder in (self.config_dir(), self.local_data_dir(), self.cache_dir()):
            if folder is None:
                continue
            try:
                folder.mkdir(mode=0o700, parents=True, exist_ok=True)
                folder.chmod(0o700)  # also folders an earlier version created with the umask
            except OSError:
                pass  # a read-only or foreign location: the app still runs

    # --- the file manager -----------------------------------------------------------------

    def reveal(self, path: str | Path) -> None:
        """Show *path* in the file manager: a file selected in its folder, a folder opened.
        Without a file manager it knows, the system opens the path itself."""
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    # --- zettelapp:// links ---------------------------------------------------------------

    def packaged(self) -> bool:
        """Whether a store package installed the app (the Microsoft Store's): it registers
        zettelapp:// links itself, and the store keeps the app up to date."""
        return False

    def register_links(self) -> None:
        """Make zettelapp:// links (on Anki cards, say) open the app, for this user. Each
        registration accepts only zettelapp://note/<id> (see core.security)."""

    def unregister_links(self) -> None:
        """Take back what register_links() did."""

    def links_command(self) -> str | None:
        """The command the system runs for zettelapp:// links; None when none is registered."""
        return None

    # --- the MCP server -------------------------------------------------------------------

    def mcp_alias(self) -> Path | None:
        """What MCP clients start the MCP server by when the app's own files can't be started
        (a store package's execution alias); None to start them directly."""
        return None

    # --- the app's windows ----------------------------------------------------------------

    def set_app_id(self) -> None:
        """Name the app to the desktop before its first window: the taskbar groups its windows
        under it and finds its name and icon by it."""

    def set_frame_dark(self, win_id: int, dark: bool) -> None:
        """Draw window *win_id*'s frame (title bar) dark or light, where the system draws it."""

    def allow_foreground_switch(self) -> None:
        """Let the running instance come to the front when this one hands it a message."""

    def use_activation_token(self, token: object) -> bool:
        """Hand over the token that lets a window come to the front (Wayland's), from the
        launch that asked for it or the notification that was clicked; False if none applies."""
        return False

    def single_instance_dir(self) -> Path | None:
        """A private folder for the socket that finds the running instance, which ends with the
        session; None for the system's own namespace (Windows' named pipes)."""
        return None

    # --- other apps and updates -----------------------------------------------------------

    def app_settings_root(self) -> Path:
        """Where desktop apps keep their per-user settings (Claude Desktop's among them): the
        host's, even from inside a Flatpak or Snap sandbox."""
        if os.environ.get("FLATPAK_ID"):  # XDG_CONFIG_HOME points inside ~/.var/app here
            return Path(os.environ.get("HOST_XDG_CONFIG_HOME") or (Path.home() / ".config"))
        if os.environ.get("SNAP"):  # HOME is the snap's own folder here
            home = os.environ.get("SNAP_REAL_HOME") or str(Path.home())
            return Path(home) / ".config"
        return Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))

    def download_url(self, version: str | None) -> str:
        """Where to get *version* of the app (the latest when None) for this copy: a store,
        a package or, where neither applies, the website."""
        return HOMEPAGE_URL

    def release_key(self) -> str:
        """The key of the website's version.json that holds the newest version download_url()
        offers: "version", the release's, which the website and packages have once it is out."""
        return "version"

    # --- notifications --------------------------------------------------------------------

    def alarm_notifier(
        self, on_click: Callable[[str], None], parent: object | None = None
    ) -> AlarmNotifier | None:
        """What shows alarms as the system's own notifications, whose click opens the note
        (*on_click* gets its id); None where the tray icon's balloon is all there is."""
        return None

    # --- secrets --------------------------------------------------------------------------

    def secret_store(self) -> SecretStore | None:
        """The system's store for API keys; None where there is none, and they live in memory
        for the session (core.secrets)."""
        return None

    # --- the desktop's look ---------------------------------------------------------------

    xdg_desktop = False
    """Whether the desktop follows the freedesktop.org specifications beyond files: it names
    itself in XDG_CURRENT_DESKTOP, Qt's platform theme gives its fonts, and the XDG settings
    portal announces its accent colour and dark style (ui.theme listens)."""

    def fonts(self) -> Fonts:
        """The font families for each kind of text."""
        return Fonts(
            ui=["Segoe UI", "Arial"],
            italic=["Segoe UI", "Arial"],
            code=["Menlo", "Courier New"],
            math=list(MATH_FONTS),
            math_code=None,
            # Graphviz looks the font up where the diagram is drawn, and SVG viewers show a font
            # they lack in their default serif: without Segoe UI, the system's sans-serif.
            graph="Segoe UI,sans-serif",
        )

    def accent_color(self, dark: bool) -> str | None:
        """The desktop's accent colour ("#rrggbb") for a light or *dark* theme; None where it
        has none or it can't be read, and the app's default accent applies."""
        return None

    def text_scale(self) -> float:
        """The desktop's own text size setting as a factor (1.0 for normal), which the
        interface size follows until the user sets one; 1.0 where there is none or Qt
        already applies it."""
        return 1.0

    def contrast_colours(self) -> dict[str, str] | None:
        """The colours of the system's contrast theme while one is on ("#rrggbb" by role:
        window, text, muted, highlight, on_highlight, link); None where the system has none
        to give, and the app's own High contrast theme applies."""
        return None

    def message_seconds(self) -> float:
        """How long the desktop keeps its notifications up, for people who need longer to read
        them (Windows' *Dismiss notifications after*); 0 where it has no such setting. Messages
        that go away by themselves stay at least this long."""
        return 0.0

    def prefers_dark(self) -> bool | None:
        """The desktop's light/dark setting where Qt's platform theme can't be trusted with it;
        None to go by Qt's."""
        return None


def _xdg_documents() -> Path | None:
    """The desktop's Documents folder (localised or redirected), via xdg-user-dir."""
    try:
        result = subprocess.run(  # noqa: S603 - fixed argument list
            ["xdg-user-dir", "DOCUMENTS"],  # noqa: S607 - always on PATH on Linux desktops
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    path = result.stdout.strip()
    # Unset (or misspelt), xdg-user-dir answers the home folder itself: treat that, and the
    # default ~/Documents, as "no answer", so the caller builds the default.
    if not path or path in (str(Path.home()), str(Path.home() / "Documents")):
        return None
    return Path(path)


_current: Platform | None = None


def current() -> Platform:
    """The platform the app runs on."""
    global _current
    if _current is None:
        _current = _detect()
    return _current


def _detect() -> Platform:
    if sys.platform == "android" or hasattr(sys, "getandroidapilevel"):
        from zettelapp.platforms.android import Android

        return Android()
    if sys.platform == "win32":
        from zettelapp.platforms.windows import Windows

        return Windows()
    if sys.platform.startswith("linux"):
        from zettelapp.platforms.linux import Linux

        return Linux()
    return Platform()
