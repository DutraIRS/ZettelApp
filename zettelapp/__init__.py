"""ZettelApp: a Zettelkasten note-taking app."""

import os
import sys
from pathlib import Path

__version__ = "1.6.2"

# A copy run from a git checkout keeps everything in the checkout's .dev-profile folder.
DEV_PROFILE = ".dev-profile"


def isolate_source_runs(environ=os.environ, root: Path | None = None, frozen=None) -> bool:
    """Run from a git checkout (python -m zettelapp, a test, a probe, a screenshot), ZettelApp
    keeps its settings, logs, backups, caches and default vault in the checkout's .dev-profile
    folder, so it never opens, migrates or rewrites the vault, settings or app data of the
    ZettelApp installed on the same computer. Paths a caller set on purpose are kept; the
    system's own defaults are not. Built copies (frozen) and the Android app are untouched.
    Returns True when the profile is in use."""
    root = root or Path(__file__).resolve().parent.parent
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    if frozen or not (root / ".git").exists():
        return False
    profile = root / DEV_PROFILE
    home = Path.home()
    system_defaults = {  # where an installed ZettelApp keeps its things
        "LOCALAPPDATA": home / "AppData" / "Local",
        "XDG_DATA_HOME": home / ".local" / "share",
        "XDG_CACHE_HOME": home / ".cache",
        "XDG_CONFIG_HOME": home / ".config",
    }
    wanted = {
        "ZETTELAPP_SETTINGS_FILE": profile / "settings.ini",  # not the registry or ~/.config
        "ZETTELAPP_DOCUMENTS_DIR": profile / "Documents",
        "LOCALAPPDATA": profile / "Local",
        "XDG_DATA_HOME": profile / "share",
        "XDG_CACHE_HOME": profile / "cache",
        "XDG_CONFIG_HOME": profile / "config",
    }
    for name, path in wanted.items():
        current = environ.get(name)
        default = system_defaults.get(name)
        if not current or (default is not None and Path(current) == default):
            environ[name] = str(path)
    return True


isolate_source_runs()

APP_NAME = "ZettelApp"
ORG_NAME = "ZettelApp"
# AppUserModelID: groups windows and pinned shortcuts on the Windows taskbar.
APP_USER_MODEL_ID = "ZettelApp.Desktop"
URL_SCHEME = "zettelapp"
# Linux: the desktop entry's name (and AppStream id), so desktops match windows to it.
DESKTOP_ID = "io.github.dutrairs.zettelapp"

REPO_URL = "https://github.com/DutraIRS/ZettelApp"
HOMEPAGE_URL = "https://dutrairs.github.io/ZettelApp/"
DOCS_URL = HOMEPAGE_URL + "docs/"
ISSUES_URL = REPO_URL + "/issues"
RELEASES_URL = REPO_URL + "/releases/latest"
# Where an update comes from: the stores sign what they hand out, the release's builds aren't.
MS_STORE_URL = "https://apps.microsoft.com/detail/9PB0HCDXF63D"
SNAP_STORE_URL = "https://snapcraft.io/zettelapp"
SPONSOR_URL = "https://ko-fi.com/dutrairs"
