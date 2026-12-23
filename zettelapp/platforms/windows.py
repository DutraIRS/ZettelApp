"""Windows, by its own conventions:

- notes (user documents) live in the Documents known folder, which may be redirected to
  OneDrive, so it is resolved through SHGetKnownFolderPath;
- logs, backups and caches are machine-local, under %LOCALAPPDATA%;
- preferences are stored by QSettings in the registry (HKCU\\Software);
- zettelapp:// links are registered for the user under HKCU (no admin rights), unless the
  Microsoft Store package's manifest registers them;
- alarms are toasts, whose click opens the note through its zettelapp:// link;
- API keys are generic credentials in Windows Credential Manager (windows_credentials.py);
- the accent colour is the one chosen in Settings > Personalisation (the registry);
- the taskbar groups the app's windows by its AppUserModelID, and DWM draws their frames dark or
  light to match the theme.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from zettelapp import APP_NAME, APP_USER_MODEL_ID, MS_STORE_URL, URL_SCHEME
from zettelapp.platforms import Alarm, Fonts, Platform, SecretStore

PROTOCOL_KEY = rf"Software\Classes\{URL_SCHEME}"
# Lets Windows show toasts for an app without a Start menu shortcut (the portable copy).
APP_ID_KEY = rf"Software\Classes\AppUserModelId\{APP_USER_MODEL_ID}"

# GetSysColor indexes of the colours a contrast theme sets, by the role ZettelApp gives them.
SYSTEM_COLOURS = {
    "window": 5,  # COLOR_WINDOW
    "text": 8,  # COLOR_WINDOWTEXT
    "highlight": 13,  # COLOR_HIGHLIGHT
    "on_highlight": 14,  # COLOR_HIGHLIGHTTEXT
    "muted": 17,  # COLOR_GRAYTEXT
    "link": 26,  # COLOR_HOTLIGHT
}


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
        elif (folder := path if path.is_dir() else path.parent).is_dir():
            os.startfile(str(folder))  # noqa: S606 - a folder: anything else would be run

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

    # --- notifications --------------------------------------------------------------------

    def alarm_notifier(
        self, on_click: Callable[[str], None], parent: object | None = None
    ) -> Toasts:
        return Toasts()

    # --- secrets --------------------------------------------------------------------------

    def secret_store(self) -> SecretStore:
        from zettelapp.platforms.windows_credentials import CredentialManager

        return CredentialManager()

    # --- the desktop's look ---------------------------------------------------------------

    def fonts(self) -> Fonts:
        return Fonts(
            ui=["Segoe UI Variable Text", "Segoe UI", "Arial"],
            # Segoe UI Variable has no italic faces, and Qt draws its bold italic as a
            # regular-weight slant, so **bold** inside *italics* would look plain. Segoe UI has
            # real italic faces.
            italic=["Segoe UI", "Arial"],
            code=["Cascadia Code", "Consolas"],
            math=[
                "Cambria Math",
                "STIX Two Math",
                "Times New Roman",
                "Segoe UI Symbol",
                "Segoe UI",
            ],
            math_code=["Consolas"],
            graph="Segoe UI",
        )

    def accent_color(self, dark: bool) -> str | None:
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent",
            ) as key:
                data, _ = winreg.QueryValueEx(key, "AccentPalette")
            # Eight RGBA entries from lightest to darkest; Windows uses entry 1 on
            # dark backgrounds and entry 4 on light ones.
            r, g, b = data[4 * (1 if dark else 4) : 4 * (1 if dark else 4) + 3]
            return f"#{r:02x}{g:02x}{b:02x}"
        except (OSError, ValueError, TypeError):
            return None

    def contrast_colours(self) -> dict[str, str] | None:
        # The contrast theme's colours (Aquatic, Desert, Dusk, Night sky or the user's own)
        # are the system colours while it is on.
        import ctypes

        user32 = ctypes.windll.user32

        def colour(index: int) -> str:
            bgr = user32.GetSysColor(index)
            return f"#{bgr & 0xFF:02x}{(bgr >> 8) & 0xFF:02x}{(bgr >> 16) & 0xFF:02x}"

        return {role: colour(index) for role, index in SYSTEM_COLOURS.items()}

    def message_seconds(self) -> float:
        import ctypes

        seconds = ctypes.c_uint(0)
        SPI_GETMESSAGEDURATION = 0x2016  # Settings ▸ Accessibility ▸ Visual effects
        if not ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETMESSAGEDURATION, 0, ctypes.byref(seconds), 0
        ):
            return 0.0
        return float(seconds.value)

    def text_scale(self) -> float:
        import winreg

        # Settings ▸ Accessibility ▸ Text size, 100–225 %. Qt doesn't apply it itself.
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Accessibility"
            ) as key:
                percent, _ = winreg.QueryValueEx(key, "TextScaleFactor")
            return min(max(int(percent), 100), 225) / 100
        except (OSError, ValueError, TypeError):
            return 1.0

    # --- the MCP server -------------------------------------------------------------------

    def mcp_alias(self) -> Path | None:
        """Where the packaged app's execution alias for the MCP server lives: files inside
        WindowsApps can't be started by their path, the alias can."""
        if not self.packaged():
            return None
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
        return base / "Microsoft" / "WindowsApps" / "zettelapp-mcp.exe"

    # --- the app's windows ----------------------------------------------------------------

    def set_app_id(self) -> None:
        import ctypes

        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except (AttributeError, OSError):
            pass

    def set_frame_dark(self, win_id: int, dark: bool) -> None:
        """Ask DWM to draw the title bar in dark or light mode (Windows 10 2004+)."""
        import ctypes
        from ctypes import wintypes

        value = ctypes.c_int(1 if dark else 0)
        for attribute in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (and its pre-20H1 id)
            try:
                if (
                    ctypes.windll.dwmapi.DwmSetWindowAttribute(
                        wintypes.HWND(win_id), attribute, ctypes.byref(value), ctypes.sizeof(value)
                    )
                    == 0
                ):
                    return
            except (AttributeError, OSError):
                return

    def allow_foreground_switch(self) -> None:
        """Let the already-running instance bring itself to the front."""
        import ctypes

        try:
            ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        except (AttributeError, OSError):
            pass

    # --- other apps and updates -----------------------------------------------------------

    def app_settings_root(self) -> Path:
        return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))

    def download_url(self, version: str | None) -> str:
        """The Microsoft Store, for every copy: what it installs is signed and it keeps it
        up to date, while the release's installer and zip are not signed."""
        return MS_STORE_URL

    def release_key(self) -> str:
        """The version the Microsoft Store offers ("windows"), which it has only once Microsoft
        has certified it, hours to days after the release: the website's workflow asks the Store
        every hour (tools/microsoft_store.py). The Store's own copy doesn't check at all."""
        return "windows"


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


class Toasts:
    """Alarms as toasts. A click opens the note through its zettelapp:// link, which reaches
    the running window as a message (MainWindow.handle_message): no callback is needed."""

    def notify(self, alarm: Alarm, on_error: Callable[[], None]) -> bool:
        return show_toast(alarm)


def show_toast(alarm: Alarm) -> bool:
    """Show a Windows toast for an alarm; clicking it opens the note through its zettelapp://
    link, which brings the running window forward (see MainWindow.handle_message).

    Qt's tray balloon isn't used where this works: Windows 11 shows it as a toast too, but a
    click on it never reaches the app (it shows the desktop instead). False when a toast can't
    be shown or clicked through (no app id, links not registered), so the caller falls back
    to the balloon. The toast goes through Windows' own notification API, from PowerShell."""
    app_id = _toast_app_id()
    if app_id is None or not _links_open_the_app():
        return False
    import base64

    script = toast_script(toast_xml(alarm), app_id)
    root = os.environ.get("SystemRoot", r"C:\Windows")
    powershell = Path(root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    try:
        subprocess.Popen(
            [
                str(powershell),
                "-NoProfile",
                "-NonInteractive",
                "-WindowStyle",
                "Hidden",
                "-EncodedCommand",
                base64.b64encode(script.encode("utf-16-le")).decode("ascii"),
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError:
        return False
    return True


def toast_xml(alarm: Alarm) -> str:
    """A reminder toast like Windows' own: the app's icon, the note's title and text, a caption,
    and side-by-side Open note / Dismiss buttons. A click on the toast or on Open note opens
    the note's zettelapp://note/<id> link; it stays on screen until one or the other."""
    from xml.sax.saxutils import escape, quoteattr

    url = f"{URL_SCHEME}://note/{alarm.note_id}"

    logo = (
        f'<image placement="appLogoOverride" hint-crop="none" '
        f"src={quoteattr(alarm.icon.as_uri())}/>"
        if alarm.icon is not None
        else ""
    )
    return (
        f'<toast activationType="protocol" scenario="reminder" launch={quoteattr(url)}>'
        '<visual><binding template="ToastGeneric">'
        f"<text>{escape(alarm.title)}</text><text>{escape(alarm.body)}</text>"
        f'<text placement="attribution">{escape(alarm.caption)}</text>{logo}'
        "</binding></visual>"
        "<actions>"
        f'<action content={quoteattr(alarm.open)} activationType="protocol" '
        f"arguments={quoteattr(url)}/>"
        f'<action content={quoteattr(alarm.dismiss)} activationType="system" arguments="dismiss"/>'
        "</actions>"
        '<audio src="ms-winsoundevent:Notification.Reminder"/>'
        "</toast>"
    )


def toast_script(xml: str, app_id: str) -> str:
    """The PowerShell that shows *xml* as a toast from *app_id*.

    Neither value is put in the script as text: PowerShell also ends a single-quoted string at
    the typographic quotes U+2018 to U+201B, so a note title could close the string and run
    commands. Both go in base64 (letters, digits, + / =) and are decoded inside PowerShell."""
    import base64

    def decoded(value: str) -> str:
        data = base64.b64encode(value.encode("utf-8")).decode("ascii")
        return f"[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{data}'))"

    return (
        "$ErrorActionPreference = 'Stop';"
        "[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications,"
        " ContentType = WindowsRuntime];"
        "[void][Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = "
        "WindowsRuntime];"
        "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument;"
        f"$xml.LoadXml({decoded(xml)});"
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml);"
        "[Windows.UI.Notifications.ToastNotificationManager]::"
        f"CreateToastNotifier({decoded(app_id)})"
        ".Show($toast)"
    )


def _toast_app_id() -> str | None:
    """The AppUserModelID Windows shows a toast under, or None when there is none to use.

    The package has its own; the installed app's comes from its Start menu shortcut (an
    unpackaged app needs one, or Windows drops its toasts); the portable copy registers it with
    the zettelapp:// links (Windows.register_links)."""
    if is_packaged():
        family = _package_family_name()
        return f"{family}!{APP_NAME}" if family else None
    for base in (os.environ.get("APPDATA"), os.environ.get("PROGRAMDATA")):
        if (
            base
            and (Path(base) / "Microsoft/Windows/Start Menu/Programs" / f"{APP_NAME}.lnk").exists()
        ):
            return APP_USER_MODEL_ID
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APP_ID_KEY):
            return APP_USER_MODEL_ID
    except OSError:
        return None


def _package_family_name() -> str | None:
    import ctypes
    from ctypes import wintypes

    length = wintypes.UINT(256)
    buffer = ctypes.create_unicode_buffer(length.value)
    try:
        result = ctypes.windll.kernel32.GetCurrentPackageFamilyName(ctypes.byref(length), buffer)
    except (AttributeError, OSError):
        return None
    return buffer.value if result == 0 else None


def _links_open_the_app() -> bool:
    """Whether zettelapp:// links are handled, by the package or a registration."""
    if is_packaged():
        return True
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"{URL_SCHEME}\shell\open\command"):
            return True
    except OSError:
        return False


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
