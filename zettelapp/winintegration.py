"""Windows shell integration (no-ops elsewhere).

- AppUserModelID so the Windows taskbar groups windows and shows the app icon;
- dark/light window frames that match the app theme.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from zettelapp import APP_USER_MODEL_ID

IS_WINDOWS = sys.platform == "win32"


def set_app_user_model_id() -> None:
    if IS_WINDOWS:
        import ctypes

        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except (AttributeError, OSError):
            pass


def mcp_alias() -> Path:
    """Where the packaged app's execution alias for the MCP server lives: files inside
    WindowsApps can't be started by their path, the alias can."""
    base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return base / "Microsoft" / "WindowsApps" / "zettelapp-mcp.exe"


def set_window_frame_dark(win_id: int, dark: bool) -> None:
    """Ask DWM to draw the title bar in dark or light mode (Windows 10 2004+)."""
    if not IS_WINDOWS:
        return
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


def allow_foreground_switch() -> None:
    """Let the already-running instance bring itself to the front."""
    if IS_WINDOWS:
        import ctypes

        try:
            ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        except (AttributeError, OSError):
            pass
