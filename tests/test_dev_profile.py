"""A copy run from a git checkout never reaches the installed ZettelApp's vault, settings or
app data: its paths go to the checkout's .dev-profile folder."""

import os
from pathlib import Path

import zettelapp
from zettelapp import DEV_PROFILE, isolate_source_runs

HOME = Path.home()


def checkout(tmp_path: Path) -> Path:
    (tmp_path / ".git").mkdir()
    return tmp_path


def test_this_test_run_itself_is_isolated():
    # pytest imports zettelapp from this checkout: whatever the shell had, nothing points at
    # the real profile.
    assert os.environ["ZETTELAPP_SETTINGS_FILE"]
    assert Path(os.environ["LOCALAPPDATA"]) != HOME / "AppData" / "Local"
    assert Path(os.environ["ZETTELAPP_DOCUMENTS_DIR"]) != HOME / "Documents"


def test_a_checkout_run_with_the_system_defaults_gets_the_dev_profile(tmp_path):
    root = checkout(tmp_path)
    env = {
        "LOCALAPPDATA": str(HOME / "AppData" / "Local"),  # Windows always sets it
        "XDG_CONFIG_HOME": str(HOME / ".config"),  # set to its default by some desktops
    }
    assert isolate_source_runs(env, root, frozen=False)
    profile = root / DEV_PROFILE
    assert env == {
        "ZETTELAPP_SETTINGS_FILE": str(profile / "settings.ini"),
        "ZETTELAPP_DOCUMENTS_DIR": str(profile / "Documents"),
        "LOCALAPPDATA": str(profile / "Local"),
        "XDG_DATA_HOME": str(profile / "share"),
        "XDG_CACHE_HOME": str(profile / "cache"),
        "XDG_CONFIG_HOME": str(profile / "config"),
    }


def test_paths_a_caller_chose_are_kept(tmp_path):
    root = checkout(tmp_path)
    chosen = {
        "ZETTELAPP_SETTINGS_FILE": str(tmp_path / "elsewhere" / "s.ini"),
        "ZETTELAPP_DOCUMENTS_DIR": str(tmp_path / "docs"),
        "LOCALAPPDATA": str(tmp_path / "local"),
    }
    env = dict(chosen)
    isolate_source_runs(env, root, frozen=False)
    assert {name: env[name] for name in chosen} == chosen


def test_built_copies_and_copies_outside_a_checkout_keep_the_real_profile(tmp_path):
    real = {"LOCALAPPDATA": str(HOME / "AppData" / "Local")}
    frozen_env = dict(real)
    assert not isolate_source_runs(frozen_env, checkout(tmp_path), frozen=True)
    assert frozen_env == real  # the installed app, the Store and Linux packages
    plain_env = dict(real)
    assert not isolate_source_runs(plain_env, tmp_path / "no-git", frozen=False)
    assert plain_env == real  # e.g. the Android app's bundled copy of the core


def test_the_profile_is_ignored_by_git():
    root = Path(zettelapp.__file__).resolve().parent.parent
    ignored = (root / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert f"{DEV_PROFILE}/" in ignored
