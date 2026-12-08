# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)
"""High contrast: the system's contrast theme followed in its own colours, and the switch on
Options ▸ Accessibility tied to App theme ▸ High contrast."""

from __future__ import annotations

import pytest

from tests.test_ui_smoke import window  # noqa: F401  (fixture)
from zettelapp import platforms
from zettelapp.platforms import Platform
from zettelapp.ui import theme

# Two of Windows 11's contrast themes, as GetSysColor reports them.
DESERT = {
    "window": "#fffaef",
    "text": "#3d3d3d",
    "highlight": "#903909",
    "on_highlight": "#fff5e3",
    "muted": "#676767",
    "link": "#1c5e75",
}
NIGHT_SKY = {
    "window": "#000000",
    "text": "#ffffff",
    "highlight": "#d6b4fd",
    "on_highlight": "#2b2b2b",
    "muted": "#a6a6a6",
    "link": "#8080ff",
}


def contrast_on(monkeypatch, colours):
    class System(Platform):
        def contrast_colours(self):
            return colours

    monkeypatch.setattr(platforms, "current", System)
    monkeypatch.setattr(theme, "system_prefers_contrast", lambda: True)


@pytest.mark.parametrize(("colours", "dark"), [(DESERT, False), (NIGHT_SKY, True)])
def test_the_systems_contrast_theme_is_followed_in_its_own_colours(monkeypatch, colours, dark):
    contrast_on(monkeypatch, colours)
    t = theme.build_theme("system", {"primary": "#ff0000"})  # the system's choice wins
    assert t.dark is dark
    assert (t.window, t.surface, t.text, t.text_muted) == (
        colours["window"],
        colours["window"],
        colours["text"],
        colours["text"],
    )
    assert (t.accent, t.highlight, t.on_highlight, t.link) == (
        colours["highlight"],
        colours["highlight"],
        colours["on_highlight"],
        colours["link"],
    )
    assert t.border_strong == colours["text"]


def test_without_system_colours_the_apps_own_high_contrast_applies(monkeypatch):
    contrast_on(monkeypatch, None)
    assert theme.build_theme("system") == theme.build_theme("contrast")


def test_a_theme_the_user_picked_stays_under_a_contrast_theme(monkeypatch):
    contrast_on(monkeypatch, DESERT)
    assert theme.build_theme("light").window != DESERT["window"]


def test_without_a_contrast_preference_the_system_theme_is_the_usual_one(monkeypatch):
    monkeypatch.setattr(theme, "system_prefers_contrast", lambda: False)
    assert theme.build_theme("system").window in (
        theme.build_theme("light").window,
        theme.build_theme("dark").window,
    )


def test_the_high_contrast_switch_follows_and_sets_the_app_theme(window):
    from zettelapp.ui.settings_dialog import OptionsDialog

    options = OptionsDialog(window, "Accessibility")
    switch, combo = options.high_contrast, options.theme
    assert not switch.isChecked() and combo.currentData() == "system"
    combo.setCurrentIndex(combo.findData("dark"))
    switch.setChecked(True)
    assert combo.currentData() == "contrast"
    switch.setChecked(False)
    assert combo.currentData() == "dark"  # back to the theme it had
    combo.setCurrentIndex(combo.findData("contrast"))
    assert switch.isChecked()
    combo.setCurrentIndex(combo.findData("light"))
    assert not switch.isChecked()
    options.close()
