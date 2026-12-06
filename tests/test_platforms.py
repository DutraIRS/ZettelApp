"""The platform interface: which system's module the app picks, and where each puts files.

The Linux paths have their own tests in test_linux_port.py, the Android ones in
test_android_integration.py. A test picks a platform by setting platforms._current.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from zettelapp import paths, platforms
from zettelapp.platforms import Platform
from zettelapp.platforms.android import Android
from zettelapp.platforms.linux import Linux
from zettelapp.platforms.windows import Windows, _known_folder_documents


@pytest.mark.parametrize(
    ("system", "android", "chosen"),
    [
        ("win32", False, Windows),
        ("linux", False, Linux),
        ("android", False, Android),
        ("linux", True, Android),  # Chaquopy's Python before 3.13 says "linux"
        ("darwin", False, Platform),
        ("freebsd14", False, Platform),
    ],
)
def test_each_system_gets_its_own_module(monkeypatch, system, android, chosen) -> None:
    monkeypatch.setattr(sys, "platform", system)
    if android:
        monkeypatch.setattr(sys, "getandroidapilevel", lambda: 35, raising=False)
    else:
        monkeypatch.delattr(sys, "getandroidapilevel", raising=False)
    assert type(platforms._detect()) is chosen


def test_the_platform_is_chosen_once(monkeypatch) -> None:
    monkeypatch.setattr(platforms, "_current", None)
    first = platforms.current()
    assert platforms.current() is first
    assert type(first) is type(platforms._detect())


def test_windows_keeps_data_and_cache_in_local_app_data(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(platforms, "_current", Windows())
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert paths.local_data_dir() == tmp_path / "ZettelApp"
    assert paths.cache_dir() == tmp_path / "ZettelApp" / "Cache"
    assert paths.logs_dir() == tmp_path / "ZettelApp" / "Logs"
    assert paths.backups_dir() == tmp_path / "ZettelApp" / "Backups"
    assert paths.runtime_dir() == tmp_path / "ZettelApp"  # pipes and events need no folder
    assert paths.config_dir() is None  # the registry
    paths.make_private_dirs()  # nothing to do: %LOCALAPPDATA% is the user's own
    assert not (tmp_path / "ZettelApp").exists()
    monkeypatch.delenv("LOCALAPPDATA")
    assert paths.local_data_dir() == Path.home() / "AppData" / "Local" / "ZettelApp"


def test_the_tests_documents_folder_wins_on_windows(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(platforms, "_current", Windows())
    monkeypatch.setenv("ZETTELAPP_DOCUMENTS_DIR", str(tmp_path))
    assert paths.default_vault_dir() == tmp_path / "ZettelApp"


@pytest.mark.skipif(sys.platform != "win32", reason="the Windows known folders")
def test_windows_finds_the_documents_known_folder(monkeypatch) -> None:
    monkeypatch.setattr(platforms, "_current", Windows())
    monkeypatch.delenv("ZETTELAPP_DOCUMENTS_DIR")
    known = _known_folder_documents()  # through SHGetKnownFolderPath, wherever it was moved
    assert known is not None and known.is_absolute()
    assert paths.documents_dir() == known
