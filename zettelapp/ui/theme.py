"""Light/dark themes in the spirit of Windows 11 (Fluent) design.

The accent colour follows the desktop's personalisation setting (Windows, or
GNOME, KDE or the settings portal on Linux), as zettelapp.platforms reads it. Chart and graph
colours come from a categorical palette
validated for colour-vision deficiencies in both modes (fixed order; never
cycled - extra groups fold into a neutral "other" colour).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from contextlib import contextmanager
from dataclasses import dataclass, field, replace

from PySide6.QtCore import SLOT, QEvent, QObject, Qt, Slot
from PySide6.QtDBus import QDBusMessage
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPalette
from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QLineEdit

from zettelapp import platforms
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

# The interface, italic and code fonts, best first (code: the preview's, and \texttt in
# formulas). On Linux the desktop's own fonts go first (adopt_desktop_fonts).
_FONTS = platforms.current().fonts()
UI_FONTS, ITALIC_FONTS, CODE_FONTS = _FONTS.ui, _FONTS.italic, _FONTS.code
_FALLBACK_FONTS = (tuple(UI_FONTS), tuple(CODE_FONTS))


def desktop_font_lists(
    platform: str, ui_family: str, code_family: str
) -> tuple[list[str], list[str]]:
    """The UI and code font lists for a desktop whose fonts Qt reports as *ui_family* and
    *code_family* on Qt platform *platform*: the desktop's choice first, then the fallbacks."""

    def lead(family: str, fallbacks: tuple[str, ...]) -> list[str]:
        if platform in platforms.NO_DESKTOP or not family:
            return list(fallbacks)
        return [family] + [f for f in fallbacks if f.casefold() != family.casefold()]

    return lead(ui_family, _FALLBACK_FONTS[0]), lead(code_family, _FALLBACK_FONTS[1])


def adopt_desktop_fonts() -> None:
    """On Linux, use the desktop's own fonts: the families its settings (GNOME, KDE, Xfce…)
    give through Qt's platform theme, which the app's own setFont() leaves untouched. Sizes stay
    the app's, so layouts match Windows. Elsewhere the lists above stay as they are."""
    if not platforms.current().xdg_desktop:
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


def _read_desktop_accent(dark: bool) -> str | None:
    return platforms.current().accent_color(dark)


_accent_used: str | None = None  # the desktop accent the current theme was built with


def _desktop_accent(dark: bool) -> str | None:
    global _accent_used
    _accent_used = _read_desktop_accent(dark)
    return _accent_used


def desktop_accent_changed() -> bool:
    """Whether the desktop's accent colour is no longer the one the theme was built with."""
    return _read_desktop_accent(current().dark) != _accent_used


def _on_gnome() -> bool:
    import os

    if not platforms.current().xdg_desktop or QGuiApplication.instance() is None:
        return False
    if QGuiApplication.platformName() in platforms.NO_DESKTOP:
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
    Linux.prefers_dark in zettelapp.platforms.linux), so the portal is listened to
    directly. False elsewhere."""
    return _on_gnome() and _watch_portal("color-scheme", callback, parent)


def watch_desktop_accent(callback: Callable[[], None], parent: QObject) -> bool:
    """On a Linux desktop, call *callback* when the settings portal announces a new accent
    colour (GNOME 47+, KDE Plasma 6). Windows announces it as a theme change to the windows,
    which the main window passes on. False without a desktop."""
    if (
        not platforms.current().xdg_desktop
        or QGuiApplication.platformName() in platforms.NO_DESKTOP
    ):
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
    chosen = (
        platforms.current().xdg_desktop
        and "kde" in desktops
        and "QT_QPA_PLATFORMTHEME" not in environ
    )
    if chosen:
        environ["QT_QPA_PLATFORMTHEME"] = "xdgdesktopportal"
    try:
        yield
    finally:
        if chosen:
            environ.pop("QT_QPA_PLATFORMTHEME", None)


def system_prefers_dark() -> bool:
    """The desktop's light/dark setting. On GNOME its dark style setting (see
    Linux.prefers_dark); elsewhere what Qt's platform theme reports: on Xfce that is the GTK
    theme (what other apps show), on KDE its colour scheme. GNOME's color-scheme key, which the
    settings portal also answers on Xfce, isn't consulted there."""
    dark = platforms.current().prefers_dark()
    if dark is not None:
        return dark
    hints = QGuiApplication.styleHints()
    try:
        return hints.colorScheme() == Qt.ColorScheme.Dark
    except AttributeError:  # pragma: no cover - Qt < 6.5
        return False


def system_prefers_contrast() -> bool:
    """The desktop asks for high contrast: a Windows contrast theme, GNOME's High Contrast,
    macOS's Increase contrast."""
    try:
        hints = QGuiApplication.styleHints()  # held: a temporary is deleted under its child
        accessibility = hints.accessibility()
        preference = accessibility.contrastPreference()
        return preference == Qt.ContrastPreference.HighContrast
    except AttributeError:  # pragma: no cover - Qt < 6.10
        return False


def system_prefers_reduced_motion() -> bool:
    """The desktop asks for less motion: Windows' *Animation effects* off, GNOME's
    *Reduce animation*, macOS's *Reduce motion*."""
    try:
        hints = QGuiApplication.styleHints()  # held: a temporary is deleted under its child
        accessibility = hints.accessibility()
        return accessibility.motionPreference() == Qt.MotionPreference.ReducedMotion
    except AttributeError:  # pragma: no cover - Qt < 6.10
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


def _system_contrast() -> Theme:
    """High contrast while the system asks for it: the system's contrast theme in its own
    colours where it gives them (Desert stays light, Night sky dark), else the app's own
    High contrast."""
    system = platforms.current().contrast_colours()
    if not system:
        return customised(_high_contrast(_dark_theme()), {})
    window, text, muted = system["window"], system["text"], system["muted"]
    dark = QColor(window).lightness() < 128
    t = _with_accent(_dark_theme() if dark else _light_theme(), system["highlight"])
    shade = "ffffff" if dark else "000000"
    return replace(
        t,
        window=window,
        surface=window,
        surface_alt=window,
        sidebar=window,
        hover=f"#2a{shade}",
        pressed=f"#1f{shade}",
        border=text,
        border_strong=text,
        grid=muted,
        axis=text,
        text=text,
        text_secondary=text,
        text_muted=text,
        on_accent=system["on_highlight"],
        link=system["link"],
        highlight=system["highlight"],
        on_highlight=system["on_highlight"],
    )


def build_theme(mode: str = "system", colours: Mapping[str, str] | None = None) -> Theme:
    """The theme for *mode* (one of MODES), with the user's chosen colours over it. On
    *system* while the system asks for high contrast, its contrast theme wins over the
    chosen colours: those colours are the user's choice too, made for every app."""
    if mode == "system" and system_prefers_contrast():
        return _system_contrast()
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


def ui_font(
    point_size: float = 10.0,
    weight: QFont.Weight = QFont.Weight.Normal,
    family: str = "",
) -> QFont:
    font = QFont()
    if family:
        font.setFamilies([family, *(f for f in UI_FONTS if f.casefold() != family.casefold())])
    else:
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
QCheckBox::indicator:checked:disabled {{ border-color: {t.text_muted}; background: {t.text_muted};
    }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {t.text_muted}; }}
QRadioButton::indicator {{ width: 16px; height: 16px; border: 1px solid {t.border_strong};
    border-radius: 9px;
    background: {t.surface}; }}
QRadioButton::indicator:checked {{ width: 8px; height: 8px; border: 5px solid {t.accent};
    background: {t.on_accent}; }}
QComboBox::down-arrow {{ image: url({images}/down.png); width: 10px; height: 10px; }}
QSpinBox, QDoubleSpinBox {{ padding-right: 22px; }}
QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button
{{
    border: none; background: transparent; width: 20px; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::up-button:hover,
QDoubleSpinBox::down-button:hover {{ background: {t.hover}; border-radius: 3px; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({images}/up.png); width: 9px;
    height: 9px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({images}/down.png); width: 9px;
    height: 9px; }}
QToolButton::menu-indicator {{ image: url({images}/down.png); width: 8px; height: 8px;
    subcontrol-origin: padding; subcontrol-position: right center; }}
QToolButton[noindicator="true"]::menu-indicator {{ image: none; width: 0; }}
QToolButton[popupMode="1"] {{ padding-right: 18px; }}
QToolButton::menu-button {{ border: none; width: 16px; }}
QToolButton::menu-arrow {{ image: url({images}/down.png); width: 8px; height: 8px; }}
QMainWindow, QDialog {{ background: {t.window}; }}
QWidget {{ color: {t.text}; }}
QWidget#Page, QWidget#Pane {{ background: {t.window}; }}
QFrame#Card, QWidget#Card {{ background: {t.surface}; border: 1px solid {t.border};
    border-radius: 8px; }}
QFrame#ruleLine {{ border: none; border-top: 1px solid {t.border}; max-height: 1px;
    background: transparent; }}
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
    border-radius: 4px; padding: 5px 8px; selection-background-color: {t.highlight};
        selection-color: {t.on_highlight};
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{ background: {t.surface_alt}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {{
    border-bottom: 2px solid {t.accent}; padding-bottom: 4px;
}}
QLineEdit#TitleEdit {{ border: none; background: transparent; font-size: 20pt; font-weight: 600;
    padding: 0; }}
QLineEdit#TitleEdit:focus {{ border: none; padding: 0; }}
QLineEdit#Search {{ padding-left: 30px; border-radius: 6px; }}
QPlainTextEdit#BodyEdit, QTextBrowser#Preview {{ border: none; background: {t.surface};
    padding: 0; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {t.surface}; border: 1px solid {t.border};
    border-radius: 6px;
    padding: 4px; selection-background-color: {t.hover}; selection-color: {t.text}; outline: 0; }}
QPushButton {{ background: {t.surface}; border: 1px solid {t.border};
    border-bottom-color: {t.border_strong};
    border-radius: 4px; padding: 5px 14px; min-height: 20px; }}
QPushButton:hover {{ background: {t.surface_alt}; }}
QPushButton:pressed {{ background: {t.window}; color: {t.text_secondary}; }}
QPushButton:disabled {{ color: {t.text_muted}; }}
QPushButton[accent="true"] {{ background: {t.accent}; color: {t.on_accent};
    border: 1px solid {t.accent}; font-weight: 600; }}
QPushButton[accent="true"]:hover {{ background: {t.accent_hover}; border-color: {t.accent_hover}; }}
QPushButton[accent="true"]:disabled {{ background: {t.border}; border-color: {t.border};
    color: {t.text_muted}; }}
QPushButton[flat="true"] {{ background: transparent; border: none; color: {t.link};
    padding: 4px 6px; }}
QPushButton[flat="true"]:hover {{ background: {t.hover}; }}
QPushButton[flat="true"]:disabled {{ color: {t.text_muted}; background: transparent; }}
QToolButton {{ background: transparent; border: none; border-radius: 4px; padding: 5px; }}
QToolButton:hover {{ background: {t.hover}; }}
QToolButton:pressed {{ background: {t.pressed}; }}
QToolButton:checked {{ background: {t.accent_subtle}; }}
QToolButton#NavButton {{ border-radius: 6px; padding: 6px 2px; font-size: 8pt;
    color: {t.text_secondary}; }}
QToolButton#NavButton:checked {{ background: {t.surface}; color: {t.text}; }}
QToolButton#Chip {{ background: {t.accent_subtle}; border-radius: 11px; padding: 2px 10px; }}
QToolButton#Chip:hover {{ background: {t.hover}; }}
QFrame#Toast {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 8px; }}
QToolButton#Chip[inline="true"], QToolButton#Chip[inline="true"]:hover {{ background: transparent;
    border: 1px solid {t.border_strong}; color: {t.text_secondary}; padding: 1px 9px; }}
QListView, QListWidget, QTreeView, QTreeWidget, QTableView, QTableWidget {{
    background: transparent; border: none;
    outline: 0; alternate-background-color: {t.surface_alt}; }}
QListWidget::item, QTreeWidget::item {{ border-radius: 4px; padding: 5px 6px; }}
QListWidget::item:hover, QTreeWidget::item:hover {{ background: {t.hover}; }}
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {{
    background: {t.accent_subtle}; color: {t.text}; }}
QTreeView {{ show-decoration-selected: 0; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ background: transparent; border: none; border-bottom: 1px solid {t.border};
    padding: 6px 8px; color: {t.text_secondary}; font-weight: 600; }}
QTabWidget::pane {{ border: none; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{ background: transparent; border: none; padding: 7px 14px; margin-right: 2px;
    color: {t.text_secondary}; }}
QTabBar::tab:hover {{ color: {t.text}; }}
QTabBar::tab:selected {{ color: {t.text}; border-bottom: 2px solid {t.accent}; font-weight: 600; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle {{ background: {t.border_strong}; border-radius: 3px; min-height: 28px;
    min-width: 28px; }}
QScrollBar::handle:hover {{ background: {t.text_muted}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    width: 0; height: 0; background: none; }}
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
QMenu::indicator {{ width: 16px; height: 16px; margin-left: 6px;
    border: 1px solid {t.border_strong};
    border-radius: 4px; background: {t.surface}; }}
QMenu::indicator:checked {{ background: {t.accent}; border-color: {t.accent};
    image: url({images}/check.png); }}
QMenu::indicator:exclusive {{ border-radius: 9px; }}
QStatusBar {{ background: {t.window}; color: {t.text_secondary}; border-top: 1px solid {t.border};
    }}
QStatusBar::item {{ border: none; }}
QSplitter::handle {{ background: transparent; }}
QToolTip {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.border};
    padding: 6px 8px; border-radius: 4px; }}
QProgressBar {{ background: {t.border}; border: none; border-radius: 2px; max-height: 4px;
    text-align: center; }}
QProgressBar::chunk {{ background: {t.accent}; border-radius: 2px; }}
QSlider::groove:horizontal {{ height: 4px; background: {t.border_strong}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {t.accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {t.surface}; border: 4px solid {t.accent}; width: 12px;
    height: 12px;
    margin: -7px 0; border-radius: 10px; }}
QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QGroupBox {{ border: 1px solid {t.border}; border-radius: 8px; margin-top: 14px; padding: 12px;
    background: {t.surface}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; font-weight: 600; }}
QGraphicsView {{ border: none; background: {t.surface}; }}
"""


NUMBER_MARGIN = 6  # puts a number field's text where a combo box has its own


class _NumberFields(QObject):
    """Qt drops the side padding of a styled spin box, and no stylesheet rule brings it back
    (6.12): each number or date field gets it as a margin of its line edit, once, when styled."""

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 - Qt API
        if event.type() == QEvent.Type.Polish and isinstance(obj, QAbstractSpinBox):
            line = obj.findChild(QLineEdit)
            if line is not None:
                line.setTextMargins(NUMBER_MARGIN, 0, 0, 0)
        return False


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
    if app.findChild(_NumberFields) is None:
        app.installEventFilter(_NumberFields(app))
    adopt_desktop_fonts()
    app.setFont(ui_font(font_size))
    app.setStyleSheet(stylesheet(t))
    from zettelapp.ui import icons

    icons.clear_cache()
    return t
