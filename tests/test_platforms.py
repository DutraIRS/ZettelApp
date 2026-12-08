"""The platform interface: which system's module the app picks, and where each puts files.

The Linux paths have their own tests in test_linux_port.py, the Android ones in
test_android_integration.py. A test picks a platform by setting platforms._current.
"""

from __future__ import annotations

import os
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


class _Store:
    """A secret store in a dict, with a short length limit."""

    def __init__(self) -> None:
        self.items: dict[str, str] = {}

    def available(self) -> bool:
        return True

    def too_long(self, value: str) -> bool:
        return len(value) > 3

    def set(self, target: str, value: str) -> None:
        self.items[target] = value

    def get(self, target: str) -> str | None:
        return self.items.get(target)

    def delete(self, target: str) -> None:
        self.items.pop(target, None)

    def delete_all(self, prefix: str) -> int:
        doomed = [target for target in self.items if target.startswith(prefix)]
        for target in doomed:
            del self.items[target]
        return len(doomed)


def test_secrets_go_to_the_platforms_store(monkeypatch):
    from zettelapp.core import secrets

    store = _Store()
    monkeypatch.setattr(platforms, "_current", platforms.Platform())
    monkeypatch.setattr(platforms.current(), "secret_store", lambda: store)
    assert secrets.secrets_available()
    secrets.set_secret("llm/x", "abc")
    assert store.items == {"ZettelApp/llm/x": "abc"}
    assert secrets.get_secret("llm/x") == "abc"
    with pytest.raises(ValueError):
        secrets.set_secret("llm/x", "abcd")  # the store's own limit
    assert secrets.delete_all() == 1 and store.items == {}


def test_secrets_stay_in_memory_where_the_platform_has_no_store(monkeypatch):
    from zettelapp.core import secrets

    monkeypatch.setattr(platforms, "_current", platforms.Platform())
    assert platforms.current().secret_store() is None
    assert not secrets.secrets_available()
    secrets.set_secret("llm/y", "k")
    assert secrets.get_secret("llm/y") == "k"
    assert secrets.delete_all() == 1
    assert secrets.get_secret("llm/y") is None


def test_only_linux_hands_over_activation_tokens(monkeypatch):
    from zettelapp.platforms.linux import Linux

    monkeypatch.setenv("XDG_ACTIVATION_TOKEN", "before")
    assert not Platform().use_activation_token("t")
    assert not Linux().use_activation_token("bad\ntoken")
    assert not Linux().use_activation_token(None)
    assert os.environ["XDG_ACTIVATION_TOKEN"] == "before"
    assert Linux().use_activation_token("kwin-1")
    assert os.environ["XDG_ACTIVATION_TOKEN"] == "kwin-1"


def test_the_single_instance_socket_lives_in_linuxs_runtime_folder(monkeypatch, tmp_path):
    from zettelapp.platforms.linux import Linux

    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.delenv("FLATPAK_ID", raising=False)
    assert Platform().single_instance_dir() is None
    assert Linux().single_instance_dir() == tmp_path / "ZettelApp"
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path / "missing"))
    assert Linux().single_instance_dir() is None
