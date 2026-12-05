"""Light/dark themes in the spirit of Windows 11 (Fluent) design.

The accent colour follows the desktop's personalisation setting (Windows, or
GNOME, KDE or the settings portal on Linux). Chart and graph colours come from a categorical palette
validated for colour-vision deficiencies in both modes (fixed order; never
cycled - extra groups fold into a neutral "other" colour).
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

from PySide6.QtCore import SLOT, QObject, Qt, Slot
from PySide6.QtDBus import QDBusMessage
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication

from zettelapp.settings import THEME_COLOURS

CATEGORICAL_LIGHT = [
    "#2a78d6",
    "#eb6834",
    "#1baf7a",
    "#eda100",
    "#e87ba4",
    "#008300",
    "#6250d6",
    "#e34948",
]
CATEGORICAL_DARK = [
    "#3987e5",
    "#d95926",
    "#199e70",
    "#c98500",
    "#d55181",
    "#008300",
    "#9085e9",
    "#e66767",
]
_DARK_STEP = {
    light.lower(): dark for light, dark in zip(CATEGORICAL_LIGHT, CATEGORICAL_DARK, strict=True)
}

UI_FONTS = {
    "win32": ["Segoe UI Variable Text", "Segoe UI", "Arial"],
    # Linux keeps the desktop's own UI font, put first by adopt_desktop_fonts(); these are the
    # fallbacks, and the whole list where no desktop reports a font (offscreen).
    "linux": [
        "Adwaita Sans",
        "Cantarell",
        "Ubuntu",
        "Noto Sans",
        "DejaVu Sans",
        "Inter",
        "Liberation Sans",
        "Arial",
        "Sans Serif",
    ],
    "darwin": ["SF Pro Text", "Helvetica Neue", "Arial"],
}.get(sys.platform, ["Segoe UI", "Arial"])
# Segoe UI Variable has no italic faces, and Qt draws its bold italic as a regular-weight
# slant, so **bold** inside *italics* would look plain. Segoe UI has real italic faces.
ITALIC_FONTS = {
    "win32": ["Segoe UI", "Arial"],
    "linux": UI_FONTS,
    "darwin": UI_FONTS,
}.get(sys.platform, ["Segoe UI", "Arial"])
# Code in the preview and \texttt in formulas. On Linux the desktop's monospace font goes first.
CODE_FONTS = {
    "win32": ["Cascadia Code", "Consolas"],
    "linux": ["DejaVu Sans Mono", "Liberation Mono", "Noto Sans Mono", "Ubuntu Mono"],
}.get(sys.platform, ["Menlo", "Courier New"])
_FALLBACK_FONTS = (tuple(UI_FONTS), tuple(CODE_FONTS))
_NO_DESKTOP = {"offscreen", "minimal", "minimalegl"}  # Qt platforms without a desktop theme


def desktop_font_lists(
    platform: str, ui_family: str, code_family: str
) -> tuple[list[str], list[str]]:
    """The UI and code font lists for a desktop whose fonts Qt reports as *ui_family* and
    *code_family* on Qt platform *platform*: the desktop's choice first, then the fallbacks."""

    def lead(family: str, fallbacks: tuple[str, ...]) -> list[str]:
        if platform in _NO_DESKTOP or not family:
            return list(fallbacks)
        return [family] + [f for f in fallbacks if f.casefold() != family.casefold()]

    return lead(ui_family, _FALLBACK_FONTS[0]), lead(code_family, _FALLBACK_FONTS[1])


def adopt_desktop_fonts() -> None:
    """On Linux, use the desktop's own fonts: the families its settings (GNOME, KDE, Xfce…)
    give through Qt's platform theme, which the app's own setFont() leaves untouched. Sizes stay
    the app's, so layouts match Windows. Elsewhere the lists above stay as they are."""
    if sys.platform != "linux":
        return
    from PySide6.QtGui import QFontDatabase, QFontInfo

    general = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
    # The monospace setting is often an alias ("Monospace"), which Qt only resolves when it is
    # the first family of a list: name the real family.
    fixed = QFontInfo(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)).family()
    ui, code = desktop_font_lists(QGuiApplication.platformName(), general.family(), fixed)
    UI_FONTS[:] = ui  # in place: ITALIC_FONTS is the same list on Linux
    CODE_FONTS[:] = code
    # Qt resolves no generic CSS family when it isn't the first, so the "monospace" ending the
    # code font stacks in rich text would fall back to the proportional UI font.
    QFont.removeSubstitutions("monospace")
    QFont.insertSubstitutions("monospace", CODE_FONTS)


@dataclass(frozen=True)
class Theme:
    dark: bool
    window: str
    surface: str
    surface_alt: str
    sidebar: str
    hover: str
    pressed: str
    border: str
    border_strong: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    on_accent: str
    accent_subtle: str
    grid: str
    axis: str
    danger: str
    success: str
    link: str = ""  # links in notes and labels; the accent unless chosen
    highlight: str = ""  # selected text and find matches; the accent unless chosen
    on_highlight: str = ""
    categorical: list[str] = field(default_factory=list)

    def q(self, name: str) -> QColor:
        return QColor(getattr(self, name))

    def category(self, index: int) -> QColor:
        """Colour for group *index*; groups beyond the palette share a neutral grey."""
        if 0 <= index < len(self.categorical):
            return QColor(self.categorical[index])
        return QColor(self.text_muted)

    def entity(self, hex_color: str) -> QColor:
        """A stored entity colour (e.g. a link type), stepped for dark mode when known."""
        if self.dark:
            return QColor(_DARK_STEP.get(hex_color.lower(), hex_color))
        return QColor(hex_color)


def _windows_accent(dark: bool) -> str | None:
    if sys.platform != "win32":
        return None
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\Accent"
        ) as key:
            data, _ = winreg.QueryValueEx(key, "AccentPalette")
        # Eight RGBA entries from lightest to darkest; Windows uses entry 1 on
        # dark backgrounds and entry 4 on light ones.
        r, g, b = data[4 * (1 if dark else 4) : 4 * (1 if dark else 4) + 3]
        return f"#{r:02x}{g:02x}{b:02x}"
    except (OSError, ValueError, TypeError):
        return None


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


def _run_quietly(argv: list[str]) -> str | None:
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

    out = _run_quietly(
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
    out = _run_quietly(["gsettings", "get", "org.gnome.desktop.interface", "accent-color"])
    return _GNOME_ACCENTS.get((out or "").strip().strip("'\"").lower())


def _kde_accent() -> str | None:
    """KDE Plasma's accent colour: the chosen one, else its colour scheme's selection colour."""
    import configparser
    import os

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


def _accent_shade(color: str, dark: bool) -> str:
    """*color* with its OKLab lightness limited for the light or dark theme; hue and chroma kept
    (chroma reduced only as far as needed to stay displayable)."""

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


def _linux_accent(dark: bool) -> str | None:
    """The desktop's accent colour, shaded for the light or dark theme: GNOME's only on GNOME,
    KDE's only on KDE, the settings portal's where it provides one. None elsewhere (Xfce has
    no accent setting) and without a desktop, so the Windows default accent applies."""
    if sys.platform != "linux" or QGuiApplication.instance() is None:
        return None
    if QGuiApplication.platformName() in _NO_DESKTOP:
        return None
    import os

    desktops = {d.strip().casefold() for d in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")}
    if "gnome" in desktops:
        color = _portal_accent() or _gnome_accent()
    elif "kde" in desktops:
        color = _kde_accent() or _portal_accent()
    else:
        color = _portal_accent()
    return _accent_shade(color, dark) if color else None


def _read_desktop_accent(dark: bool) -> str | None:
    if sys.platform == "win32":
        return _windows_accent(dark)
    return _linux_accent(dark)


_accent_used: str | None = None  # the desktop accent the current theme was built with


def _desktop_accent(dark: bool) -> str | None:
    global _accent_used
    _accent_used = _read_desktop_accent(dark)
    return _accent_used


def desktop_accent_changed() -> bool:
    """Whether the desktop's accent colour is no longer the one the theme was built with."""
    return _read_desktop_accent(current().dark) != _accent_used


def _gnome_color_scheme() -> bool | None:
    """GNOME's dark style setting: True dark, False light ("default" is GNOME's light style),
    None when neither the settings portal nor gsettings answers. Asked only on GNOME, whose Qt
    platform theme guesses from the GTK theme at start (light for Adwaita, whatever the style)
    and catches up only when the setting changes."""
    import re

    out = _run_quietly(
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
    out = _run_quietly(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"])
    value = (out or "").strip().strip("'\"")
    return value == "prefer-dark" if value else None


def _on_gnome() -> bool:
    import os

    if sys.platform != "linux" or QGuiApplication.instance() is None:
        return False
    if QGuiApplication.platformName() in _NO_DESKTOP:
        return False
    desktops = {d.strip().casefold() for d in os.environ.get("XDG_CURRENT_DESKTOP", "").split(":")}
    return "gnome" in desktops


class _PortalWatch(QObject):
    """Calls back when the settings portal announces a change to one appearance setting."""

    def __init__(self, key: str, callback: Callable[[], None], parent: QObject | None = None):
        super().__init__(parent)
        self.key = key
        self.callback = callback

    @Slot(QDBusMessage)
    def changed(self, message: QDBusMessage) -> None:
        if message.arguments()[:2] == ["org.freedesktop.appearance", self.key]:
            self.callback()


def _watch_portal(key: str, callback: Callable[[], None], parent: QObject) -> bool:
    from PySide6.QtDBus import QDBusConnection

    watch = _PortalWatch(key, callback, parent)
    return QDBusConnection.sessionBus().connect(
        "org.freedesktop.portal.Desktop",
        "/org/freedesktop/portal/desktop",
        "org.freedesktop.portal.Settings",
        "SettingChanged",
        watch,
        SLOT("changed(QDBusMessage)"),
    )


def watch_gnome_dark_style(callback: Callable[[], None], parent: QObject) -> bool:
    """On GNOME, call *callback* whenever the dark style is switched. Qt's own
    colorSchemeChanged misses the switch to light when it started out guessing light (see
    _gnome_color_scheme), so the portal is listened to directly. False elsewhere."""
    return _on_gnome() and _watch_portal("color-scheme", callback, parent)


def watch_desktop_accent(callback: Callable[[], None], parent: QObject) -> bool:
    """On a Linux desktop, call *callback* when the settings portal announces a new accent
    colour (GNOME 47+, KDE Plasma 6). Windows announces it as a theme change to the windows,
    which the main window passes on. False without a desktop."""
    if sys.platform != "linux" or QGuiApplication.platformName() in _NO_DESKTOP:
        return False
    return _watch_portal("accent-color", callback, parent)


@contextmanager
def kde_file_dialogs(environ: MutableMapping[str, str] | None = None) -> Iterator[None]:
    """Create the QApplication inside this on KDE Plasma to get KDE's file dialogs: Qt's KDE
    platform theme isn't part of PySide6, and without it Qt shows its own dialog. Qt's portal
    theme asks xdg-desktop-portal-kde instead, and keeps the colour scheme, fonts and icons
    Qt reads from KDE. A platform theme the user chose wins. The variable is removed again
    once Qt has read it, so programs the app starts keep their own platform theme."""
    environ = os.environ if environ is None else environ
    desktops = {d.strip().casefold() for d in environ.get("XDG_CURRENT_DESKTOP", "").split(":")}
    chosen = sys.platform == "linux" and "kde" in desktops and "QT_QPA_PLATFORMTHEME" not in environ
    if chosen:
        environ["QT_QPA_PLATFORMTHEME"] = "xdgdesktopportal"
    try:
        yield
    finally:
        if chosen:
            environ.pop("QT_QPA_PLATFORMTHEME", None)


def system_prefers_dark() -> bool:
    """The desktop's light/dark setting. On GNOME its dark style setting (see
    _gnome_color_scheme); elsewhere what Qt's platform theme reports: on Xfce that is the GTK
    theme (what other apps show), on KDE its colour scheme. GNOME's color-scheme key, which the
    settings portal also answers on Xfce, isn't consulted there."""
    if _on_gnome():
        dark = _gnome_color_scheme()
        if dark is not None:
            return dark
    hints = QGuiApplication.styleHints()
    try:
        return hints.colorScheme() == Qt.ColorScheme.Dark
    except AttributeError:  # pragma: no cover - Qt < 6.5
        return False


MODES = ("system", "light", "dark", "black", "contrast")
"""The app themes: follow the system, light, dark, black for OLED screens, or a
high-contrast one for low vision."""

CUSTOM_COLOURS = THEME_COLOURS
"""The colours a user may choose over any theme: primary (the accent), secondary (links),
highlight (selected text and find matches) and text."""


def _readable_on(color: str) -> str:
    """Black or white, whichever reads better on *color*."""
    c = QColor(color)
    luminance = 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
    return "#000000" if luminance > 0.5 else "#ffffff"


def _mix(color: str, background: str, share: float) -> str:
    """*color* at *share* over *background*, as one opaque colour."""
    a, b = QColor(color), QColor(background)
    return QColor(
        round(a.red() * share + b.red() * (1 - share)),
        round(a.green() * share + b.green() * (1 - share)),
        round(a.blue() * share + b.blue() * (1 - share)),
    ).name()


def _with_accent(t: Theme, accent: str) -> Theme:
    a = QColor(accent)
    return replace(
        t,
        accent=accent,
        accent_hover=a.lighter(112 if t.dark else 115).name(),
        on_accent=_readable_on(accent),
        accent_subtle=f"#{0x33 if t.dark else 0x24:02x}{a.red():02x}{a.green():02x}{a.blue():02x}",
    )


def customised(t: Theme, colours: Mapping[str, str]) -> Theme:
    """The theme with the user's chosen colours over its own; invalid or empty ones are ignored."""
    chosen = {
        k: v for k, v in colours.items() if k in CUSTOM_COLOURS and QColor.isValidColorName(v)
    }
    if "primary" in chosen:
        t = _with_accent(t, chosen["primary"])
    if "text" in chosen:
        text = chosen["text"]
        t = replace(
            t,
            text=text,
            text_secondary=_mix(text, t.window, 0.75),
            text_muted=_mix(text, t.window, 0.55),
        )
    highlight = chosen.get("highlight", t.accent)
    return replace(
        t,
        link=chosen.get("secondary", t.accent),
        highlight=highlight,
        on_highlight=_readable_on(highlight),
    )


def _black(t: Theme) -> Theme:
    """The dark theme on true black, for OLED screens: black pixels are switched off."""
    return replace(
        t,
        window="#000000",
        surface="#000000",
        surface_alt="#0a0a0a",
        sidebar="#000000",
        hover="#1affffff",
        pressed="#12ffffff",
        border="#262626",
        border_strong="#3d3d3d",
        grid="#1f1f1f",
        axis="#333333",
    )


def _high_contrast(t: Theme) -> Theme:
    """The dark theme pushed to the strongest contrast there is: pure black under pure
    white, borders that state themselves, one loud accent."""
    t = _with_accent(t, "#ffd60a")  # yellow on black reads from across the room
    return replace(
        t,
        window="#000000",
        surface="#000000",
        surface_alt="#0d0d0d",
        sidebar="#000000",
        hover="#2affffff",
        pressed="#1fffffff",
        border="#8a8a8a",
        border_strong="#ffffff",
        grid="#4d4d4d",
        axis="#8a8a8a",
        text="#ffffff",
        text_secondary="#e6e6e6",
        text_muted="#cccccc",
        danger="#ff6b6b",
        success="#4fe04f",
    )


def build_theme(mode: str = "system", colours: Mapping[str, str] | None = None) -> Theme:
    """The theme for *mode* (one of MODES), with the user's chosen colours over it."""
    dark = system_prefers_dark() if mode == "system" else mode in ("dark", "black", "contrast")
    base = _dark_theme() if dark else _light_theme()
    if mode == "black":
        base = _black(base)
    if mode == "contrast":
        base = _high_contrast(base)
    return customised(base, colours or {})


def _dark_theme() -> Theme:
    accent = _desktop_accent(True) or "#60cdff"
    return _with_accent(
        Theme(
            dark=True,
            window="#202020",
            surface="#2b2b2b",
            surface_alt="#272727",
            sidebar="#1c1c1c",
            hover="#12ffffff",
            pressed="#0cffffff",
            border="#3a3a3a",
            border_strong="#4d4d4d",
            text="#f3f3f3",
            text_secondary="#c5c5c5",
            text_muted="#9a9a9a",
            accent=accent,
            accent_hover="",
            on_accent="#000000",
            accent_subtle="",
            grid="#383835",
            axis="#4a4a47",
            danger="#ff99a4",
            success="#6ccb5f",
            categorical=CATEGORICAL_DARK,
        ),
        accent,
    )


def _light_theme() -> Theme:
    accent = _desktop_accent(False) or "#005fb8"
    return _with_accent(
        Theme(
            dark=False,
            window="#f3f3f3",
            surface="#ffffff",
            surface_alt="#fafafa",
            sidebar="#ebebeb",
            hover="#0a000000",
            pressed="#06000000",
            border="#e5e5e5",
            border_strong="#cfcfcf",
            text="#1b1b1b",
            text_secondary="#5d5d5d",
            text_muted="#8a8a8a",
            accent=accent,
            accent_hover="",
            on_accent="#ffffff",
            accent_subtle="",
            grid="#e1e0d9",
            axis="#c3c2b7",
            danger="#c42b1c",
            success="#0f7b0f",
            categorical=CATEGORICAL_LIGHT,
        ),
        accent,
    )


_current: Theme = build_theme("light")


def current() -> Theme:
    return _current


def ui_font(point_size: float = 10.0, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont()
    font.setFamilies(UI_FONTS)
    font.setPointSizeF(point_size)
    font.setWeight(weight)
    return font


def _draw_indicator(name: str, color: str, path) -> None:
    """Paint a check mark or chevron to a 32x32 transparent PNG (no icon font needed)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QImage, QPainter, QPainterPath, QPen

    image = QImage(32, 32, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    points = {
        "check": [(8, 17), (13.5, 22.5), (24, 10.5)],
        "down": [(8, 12), (16, 20), (24, 12)],
        "up": [(8, 20), (16, 12), (24, 20)],
    }[name]
    shape = QPainterPath(QPointF(*points[0]))
    for p in points[1:]:
        shape.lineTo(QPointF(*p))
    pen = QPen(
        QColor(color),
        3.4 if name == "check" else 2.6,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    painter.setPen(pen)
    painter.drawPath(shape)
    painter.end()
    image.save(str(path), "PNG")


def _indicator_images(t: Theme) -> str:
    """Draw check mark and chevrons to PNGs that QSS can reference."""
    from zettelapp.paths import cache_dir

    folder = cache_dir() / f"theme2-{'dark' if t.dark else 'light'}-{t.accent.lstrip('#')}"
    folder.mkdir(parents=True, exist_ok=True)
    for name, color in (
        ("check", t.on_accent),
        ("down", t.text_secondary),
        ("up", t.text_secondary),
    ):
        path = folder / f"{name}.png"
        if not path.exists():
            _draw_indicator(name, color, path)
    return folder.as_posix()


def _css(color: str) -> str:
    """QSS colour; #AARRGGBB values become rgba() so translucency is explicit."""
    c = QColor(color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {c.alpha()})" if c.alpha() < 255 else c.name()


def stylesheet(t: Theme) -> str:
    images = _indicator_images(t)
    t = Theme(
        **{
            k: (_css(v) if isinstance(v, str) and k in ("hover", "pressed", "accent_subtle") else v)
            for k, v in t.__dict__.items()
        }
    )
    return f"""
QCheckBox::indicator, QGroupBox::indicator, QTableWidget::indicator, QListWidget::indicator,
QTreeWidget::indicator {{ width: 16px; height: 16px;
    border: 1px solid {t.border_strong}; border-radius: 4px; background: {t.surface}; }}
QCheckBox::indicator:hover, QTableWidget::indicator:hover, QListWidget::indicator:hover,
QTreeWidget::indicator:hover {{ border-color: {t.text_secondary}; }}
QCheckBox::indicator:checked, QGroupBox::indicator:checked, QTableWidget::indicator:checked,
QListWidget::indicator:checked, QTreeWidget::indicator:checked {{
    background: {t.accent}; border-color: {t.accent}; image: url({images}/check.png); }}
QCheckBox::indicator:disabled {{ border-color: {t.border}; background: {t.surface_alt}; }}
QCheckBox::indicator:checked:disabled {{ border-color: {t.text_muted}; background: {t.text_muted}; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {t.text_muted}; }}
QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid {t.border_strong}; border-radius: 9px;
    background: {t.surface}; }}
QRadioButton::indicator:checked {{ width: 8px; height: 8px; border: 5px solid {t.accent}; background: {t.on_accent}; }}
QComboBox::down-arrow {{ image: url({images}/down.png); width: 10px; height: 10px; }}
QSpinBox, QDoubleSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
    border: none; background: transparent; width: 20px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::up-button:hover,
QDoubleSpinBox::down-button:hover {{ background: {t.hover}; border-radius: 3px; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({images}/up.png); width: 9px; height: 9px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({images}/down.png); width: 9px; height: 9px; }}
QToolButton::menu-indicator {{ image: url({images}/down.png); width: 8px; height: 8px;
    subcontrol-origin: padding; subcontrol-position: right center; }}
QToolButton[noindicator="true"]::menu-indicator {{ image: none; width: 0; }}
QToolButton[popupMode="1"] {{ padding-right: 18px; }}
QToolButton::menu-button {{ border: none; width: 16px; }}
QToolButton::menu-arrow {{ image: url({images}/down.png); width: 8px; height: 8px; }}
QMainWindow, QDialog {{ background: {t.window}; }}
QWidget {{ color: {t.text}; }}
QWidget#Page, QWidget#Pane {{ background: {t.window}; }}
QFrame#Card, QWidget#Card {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 8px; }}
QFrame#ruleLine {{ border: none; border-top: 1px solid {t.border}; max-height: 1px; background: transparent; }}
QWidget#NavRail {{ background: {t.sidebar}; }}
QWidget#ListPane {{ background: {t.surface_alt}; border-right: 1px solid {t.border}; }}
QWidget#EditorPane {{ background: {t.surface}; }}
QWidget#SidePane {{ background: {t.surface_alt}; border-left: 1px solid {t.border}; }}
QLabel {{ background: transparent; }}
QLabel[role="title"] {{ font-size: 20pt; font-weight: 600; }}
QLabel[role="heading"] {{ font-size: 13pt; font-weight: 600; }}
QLabel[role="section"] {{ font-size: 10pt; font-weight: 600; }}
QLabel[role="secondary"] {{ color: {t.text_secondary}; }}
QLabel[role="caption"] {{ color: {t.text_muted}; font-size: 8.5pt; }}
QLabel[role="hero"] {{ font-size: 24pt; font-weight: 600; }}
QLabel[role="danger"] {{ color: {t.danger}; }}
QLabel a {{ color: {t.link}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {t.surface}; border: 1px solid {t.border}; border-bottom-color: {t.border_strong};
    border-radius: 4px; padding: 5px 8px; selection-background-color: {t.highlight}; selection-color: {t.on_highlight};
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{ background: {t.surface_alt}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border-bottom: 2px solid {t.accent}; padding-bottom: 4px;
}}
QLineEdit#TitleEdit {{ border: none; background: transparent; font-size: 20pt; font-weight: 600; padding: 0; }}
QLineEdit#TitleEdit:focus {{ border: none; padding: 0; }}
QLineEdit#Search {{ padding-left: 30px; border-radius: 6px; }}
QPlainTextEdit#BodyEdit, QTextBrowser#Preview {{ border: none; background: {t.surface}; padding: 0; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 6px;
    padding: 4px; selection-background-color: {t.hover}; selection-color: {t.text}; outline: 0; }}
QPushButton {{ background: {t.surface}; border: 1px solid {t.border}; border-bottom-color: {t.border_strong};
    border-radius: 4px; padding: 5px 14px; min-height: 20px; }}
QPushButton:hover {{ background: {t.surface_alt}; }}
QPushButton:pressed {{ background: {t.window}; color: {t.text_secondary}; }}
QPushButton:disabled {{ color: {t.text_muted}; }}
QPushButton[accent="true"] {{ background: {t.accent}; color: {t.on_accent}; border: 1px solid {t.accent}; font-weight: 600; }}
QPushButton[accent="true"]:hover {{ background: {t.accent_hover}; border-color: {t.accent_hover}; }}
QPushButton[accent="true"]:disabled {{ background: {t.border}; border-color: {t.border}; color: {t.text_muted}; }}
QPushButton[flat="true"] {{ background: transparent; border: none; color: {t.link}; padding: 4px 6px; }}
QPushButton[flat="true"]:hover {{ background: {t.hover}; }}
QPushButton[flat="true"]:disabled {{ color: {t.text_muted}; background: transparent; }}
QToolButton {{ background: transparent; border: none; border-radius: 4px; padding: 5px; }}
QToolButton:hover {{ background: {t.hover}; }}
QToolButton:pressed {{ background: {t.pressed}; }}
QToolButton:checked {{ background: {t.accent_subtle}; }}
QToolButton#NavButton {{ border-radius: 6px; padding: 6px 2px; font-size: 8pt; color: {t.text_secondary}; }}
QToolButton#NavButton:checked {{ background: {t.surface}; color: {t.text}; }}
QToolButton#Chip {{ background: {t.accent_subtle}; border-radius: 11px; padding: 2px 10px; }}
QToolButton#Chip:hover {{ background: {t.hover}; }}
QFrame#Toast {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 8px; }}
QToolButton#Chip[inline="true"], QToolButton#Chip[inline="true"]:hover {{ background: transparent;
    border: 1px dashed {t.border_strong}; color: {t.text_secondary}; padding: 1px 9px; }}
QListView, QListWidget, QTreeView, QTreeWidget, QTableView, QTableWidget {{ background: transparent; border: none;
    outline: 0; alternate-background-color: {t.surface_alt}; }}
QListWidget::item, QTreeWidget::item {{ border-radius: 4px; padding: 5px 6px; }}
QListWidget::item:hover, QTreeWidget::item:hover {{ background: {t.hover}; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {{ background: {t.accent_subtle}; color: {t.text}; }}
QTreeView {{ show-decoration-selected: 0; }}
QHeaderView::section {{ background: transparent; border: none; border-bottom: 1px solid {t.border};
    padding: 6px 8px; color: {t.text_secondary}; font-weight: 600; }}
QTabWidget::pane {{ border: none; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{ background: transparent; border: none; padding: 7px 14px; margin-right: 2px; color: {t.text_secondary}; }}
QTabBar::tab:hover {{ color: {t.text}; }}
QTabBar::tab:selected {{ color: {t.text}; border-bottom: 2px solid {t.accent}; font-weight: 600; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {t.border_strong}; border-radius: 3px; min-height: 28px; min-width: 28px; }}
QScrollBar::handle:hover {{ background: {t.text_muted}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ width: 0; height: 0; background: none; }}
QMenuBar {{ background: {t.window}; padding: 2px 4px; }}
QMenuBar::item {{ padding: 5px 10px; border-radius: 4px; background: transparent; }}
QMenuBar::item:selected {{ background: {t.hover}; }}
QWidget#TitleBar {{ background: {t.sidebar}; }}
QWidget#TitleBar QMenuBar {{ background: transparent; padding: 0; }}
QLabel#TitleText {{ color: {t.text_muted}; }}
QWidget#TitleBar QToolButton {{ border: none; border-radius: 0; background: transparent;
    color: {t.text}; padding: 0; }}
QWidget#TitleBar QToolButton:hover {{ background: {t.hover}; }}
QWidget#TitleBar QToolButton#TitleButton_close:hover {{ background: #c42b1c; color: #ffffff; }}
QMenu {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 8px; padding: 4px; }}
QMenu::item {{ padding: 6px 28px 6px 12px; border-radius: 4px; }}
QMenu::item:selected {{ background: {t.hover}; color: {t.text}; }}
QMenu::item:disabled {{ color: {t.text_muted}; }}
QMenu::separator {{ height: 1px; background: {t.border}; margin: 4px 8px; }}
QMenu::icon {{ padding-left: 8px; }}
QMenu::indicator {{ width: 16px; height: 16px; margin-left: 6px; border: 1px solid {t.border_strong};
    border-radius: 4px; background: {t.surface}; }}
QMenu::indicator:checked {{ background: {t.accent}; border-color: {t.accent}; image: url({images}/check.png); }}
QMenu::indicator:exclusive {{ border-radius: 9px; }}
QStatusBar {{ background: {t.window}; color: {t.text_secondary}; border-top: 1px solid {t.border}; }}
QStatusBar::item {{ border: none; }}
QSplitter::handle {{ background: transparent; }}
QToolTip {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.border}; padding: 6px 8px; border-radius: 4px; }}
QProgressBar {{ background: {t.border}; border: none; border-radius: 2px; max-height: 4px; text-align: center; }}
QProgressBar::chunk {{ background: {t.accent}; border-radius: 2px; }}
QSlider::groove:horizontal {{ height: 4px; background: {t.border_strong}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {t.accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {t.surface}; border: 4px solid {t.accent}; width: 12px; height: 12px;
    margin: -7px 0; border-radius: 10px; }}
QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QGroupBox {{ border: 1px solid {t.border}; border-radius: 8px; margin-top: 14px; padding: 12px; background: {t.surface}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; font-weight: 600; }}
QGraphicsView {{ border: none; background: {t.surface}; }}
"""


def apply_theme(
    app: QApplication,
    mode: str = "system",
    font_size: float = 10.0,
    colours: Mapping[str, str] | None = None,
) -> Theme:
    global _current
    t = build_theme(mode, colours)
    _current = t
    # Following the system leaves Qt's scheme unset: pinned (even to the scheme the system has),
    # Qt stops tracking the desktop and never announces the next switch (dark to light on KDE
    # and Windows). Only a theme the user picked is pinned, for native dialogs and title bars.
    try:
        QGuiApplication.styleHints().setColorScheme(
            Qt.ColorScheme.Unknown
            if mode == "system"
            else Qt.ColorScheme.Dark
            if t.dark
            else Qt.ColorScheme.Light
        )
    except AttributeError:  # pragma: no cover - Qt < 6.8
        pass
    app.setStyle("Fusion")
    pal = QPalette()
    roles = {
        QPalette.ColorRole.Window: t.window,
        QPalette.ColorRole.WindowText: t.text,
        QPalette.ColorRole.Base: t.surface,
        QPalette.ColorRole.AlternateBase: t.surface_alt,
        QPalette.ColorRole.Text: t.text,
        QPalette.ColorRole.Button: t.surface,
        QPalette.ColorRole.ButtonText: t.text,
        QPalette.ColorRole.Highlight: t.highlight,
        QPalette.ColorRole.HighlightedText: t.on_highlight,
        QPalette.ColorRole.ToolTipBase: t.surface,
        QPalette.ColorRole.ToolTipText: t.text,
        QPalette.ColorRole.PlaceholderText: t.text_muted,
        QPalette.ColorRole.Link: t.accent,
        QPalette.ColorRole.Mid: t.border_strong,
        QPalette.ColorRole.Midlight: t.border,
        QPalette.ColorRole.Light: t.surface,
        QPalette.ColorRole.Dark: t.border_strong,
        QPalette.ColorRole.Shadow: "#000000",
    }
    for role, color in roles.items():
        pal.setColor(role, QColor(color))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(t.text_muted))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(t.text_muted))
    pal.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(t.text_muted))
    if hasattr(QPalette.ColorRole, "Accent"):
        pal.setColor(QPalette.ColorRole.Accent, QColor(t.accent))
    app.setPalette(pal)
    adopt_desktop_fonts()
    app.setFont(ui_font(font_size))
    app.setStyleSheet(stylesheet(t))
    from zettelapp.ui import icons

    icons.clear_cache()
    return t
