# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""Options ▸ Accessibility ▸ Interface size: the whole interface scaled at start-up."""

from __future__ import annotations

import sys
import types

import pytest

from tests.test_ui_smoke import window  # noqa: F401  (fixture)
from zettelapp import app, platforms, settings
from zettelapp.platforms import Platform
from zettelapp.platforms.windows import Windows


def fake_winreg(value):
    """A winreg whose Accessibility key holds TextScaleFactor = *value* (None: no such value)."""

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def query(_key, name):
        if value is None:
            raise FileNotFoundError(name)
        return value, 4

    return types.SimpleNamespace(HKEY_CURRENT_USER=0, OpenKey=lambda *a: Key(), QueryValueEx=query)


@pytest.mark.parametrize(
    ("stored", "scale"), [(None, 1.0), (100, 1.0), (150, 1.5), (225, 2.25), (300, 2.25), (50, 1.0)]
)
def test_windows_reads_its_text_size(monkeypatch, stored, scale):
    monkeypatch.setitem(sys.modules, "winreg", fake_winreg(stored))
    assert Windows().text_scale() == scale


def test_other_systems_have_no_text_size_of_their_own():
    assert Platform().text_scale() == 1.0


class Scaled(Platform):
    def text_scale(self) -> float:
        return 1.25


def test_the_interface_follows_the_system_until_a_size_is_chosen(monkeypatch):
    monkeypatch.setattr(platforms, "current", Scaled)
    assert app.interface_scale() == 1.25
    settings.put(settings.UI_SCALE, 175)
    assert app.interface_scale() == 1.75
    settings.put(settings.UI_SCALE, 900)  # a hand-edited setting stays in range
    assert app.interface_scale() == 2.0


def test_the_scale_reaches_qt_before_it_starts(monkeypatch):
    monkeypatch.setenv("QT_SCALE_FACTOR", "")  # so the test's own value is undone after
    monkeypatch.delenv("QT_SCALE_FACTOR")
    settings.put(settings.UI_SCALE, 150)
    app.apply_interface_scale()
    assert app.os.environ["QT_SCALE_FACTOR"] == "1.5"


def test_normal_size_leaves_qt_alone(monkeypatch):
    monkeypatch.setenv("QT_SCALE_FACTOR", "")  # so the test's own value is undone after
    monkeypatch.delenv("QT_SCALE_FACTOR")
    monkeypatch.setattr(platforms, "current", Platform)
    app.apply_interface_scale()
    assert "QT_SCALE_FACTOR" not in app.os.environ


def test_a_scale_factor_set_by_hand_wins(monkeypatch):
    monkeypatch.setenv("QT_SCALE_FACTOR", "1.1")
    settings.put(settings.UI_SCALE, 200)
    app.apply_interface_scale()
    assert app.os.environ["QT_SCALE_FACTOR"] == "1.1"


def test_the_options_page_stores_the_size_and_asks_for_a_restart(window, monkeypatch):
    from zettelapp.ui import settings_dialog
    from zettelapp.ui.settings_dialog import OptionsDialog

    told = []
    monkeypatch.setattr(
        settings_dialog.QMessageBox, "information", lambda _p, _t, text: told.append(text)
    )
    options = OptionsDialog(window, "Accessibility")
    assert options.pages.currentIndex() == 1
    size = options.interface_size
    assert size.currentData() == 0  # Use system setting
    size.setCurrentIndex(size.findData(150))
    assert options.apply()
    assert settings.get(settings.UI_SCALE) == 150
    assert told == ["Restart ZettelApp to apply the new interface size."]
    assert options.apply()  # nothing changed since: no second message
    assert len(told) == 1
    options.close()
