"""Tools ▸ Options ▸ General."""

from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from zettelapp import i18n, settings
from zettelapp.i18n import N_, _
from zettelapp.ui import theme
from zettelapp.ui.widgets import (
    font_family_box,
    label,
    link_button,
    select_font_family,
)

COLOUR_CHOICES = (
    ("primary", N_("Primary colour"), N_("Buttons, check boxes, tabs and the other accents")),
    ("secondary", N_("Secondary colour"), N_("Links, in notes and in the program")),
    ("highlight", N_("Highlight colour"), N_("Selected text and find matches")),
    ("text", N_("Text colour"), N_("The text of the whole program")),
)


class ColourChoice(QWidget):
    """A colour swatch that opens a colour picker, and a link back to the theme's own colour."""

    def __init__(self, name: str, title: str, value: str):
        super().__init__()
        self.name, self.title, self.value = name, title, value
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.swatch = QPushButton()
        self.swatch.setAccessibleName(title)
        self.swatch.clicked.connect(self._pick)
        self.reset = link_button(_("Use the theme's colour"), lambda: self._set(""))
        row.addWidget(self.swatch)
        row.addWidget(self.reset)
        row.addStretch(1)
        self._set(value)

    def _shown(self) -> str:
        theme_colour = {"primary": "accent", "secondary": "link"}.get(self.name, self.name)
        return self.value or getattr(theme.current(), theme_colour)

    def _set(self, value: str) -> None:
        self.value = value
        swatch = QPixmap(28, 16)
        swatch.fill(QColor(self._shown()))
        self.swatch.setIcon(QIcon(swatch))
        self.swatch.setIconSize(QSize(28, 16))
        self.swatch.setText(value.upper() if value else _("Theme"))
        self.reset.setVisible(bool(value))

    def _pick(self) -> None:
        colour = QColorDialog.getColor(QColor(self._shown()), self, self.title)
        if colour.isValid():
            self._set(colour.name())


class GeneralPage:
    """The General page of OptionsDialog."""

    def _general(self, lay: QVBoxLayout) -> None:
        form = QFormLayout()
        self.theme = QComboBox()
        for text, key in (
            (_("Use system setting"), "system"),
            (_("Light"), "light"),
            (_("Dark"), "dark"),
            (_("Black (OLED)"), "black"),
            (_("High contrast"), "contrast"),
        ):
            self.theme.addItem(text, key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(settings.get(settings.THEME))))
        form.addRow(_("App theme"), self.theme)
        chosen = settings.theme_colours()
        self.colours = []
        for name, title, tip in COLOUR_CHOICES:
            choice = ColourChoice(name, _(title), chosen.get(name, ""))
            choice.setToolTip(_(tip))
            self.colours.append(choice)
            form.addRow(_(title), choice)
        self.language = QComboBox()
        self.language.addItem(_("Use system setting"), "system")
        for code, name in i18n.LANGUAGES.items():
            self.language.addItem(name, code)
        stored = i18n.setting_code(settings.get(settings.UI_LANGUAGE))
        self.language.setCurrentIndex(max(0, self.language.findData(stored)))
        self._language_before = self.language.currentData()
        form.addRow(_("Language"), self.language)
        self.font_size = QSpinBox()
        self.font_size.setRange(9, 20)
        self.font_size.setValue(settings.get(settings.EDITOR_FONT_SIZE))
        self.font_size.setSuffix(" pt")
        form.addRow(_("Editor text size"), self.font_size)
        self.font_family = font_family_box()
        select_font_family(self.font_family, settings.get(settings.EDITOR_FONT_FAMILY))
        form.addRow(_("Editor text font"), self.font_family)
        self.autosave = QSpinBox()
        self.autosave.setRange(300, 10000)
        self.autosave.setSingleStep(100)
        self.autosave.setSuffix(" ms")
        self.autosave.setValue(settings.get(settings.AUTOSAVE_MS))
        form.addRow(_("Save after typing stops for"), self.autosave)
        form.addRow(label(_("Preview and Reading view"), "section"))
        self.line_breaks = QComboBox()
        self.line_breaks.addItem(_("A single line break starts a new line"), True)
        self.line_breaks.addItem(_("Lines join into one paragraph (standard Markdown)"), False)
        self.line_breaks.setCurrentIndex(0 if settings.get(settings.PREVIEW_LINE_BREAKS) else 1)
        form.addRow(_("Line breaks"), self.line_breaks)
        self.text_align = QComboBox()
        self.text_align.addItem(_("Start"), "start")
        self.text_align.addItem(_("Justified"), "justify")
        self.text_align.setCurrentIndex(
            max(0, self.text_align.findData(settings.get(settings.PREVIEW_ALIGN)))
        )
        form.addRow(_("Alignment"), self.text_align)
        self.line_spacing = QSpinBox()
        self.line_spacing.setRange(100, 250)
        self.line_spacing.setSingleStep(5)
        self.line_spacing.setSuffix(" %")
        self.line_spacing.setValue(settings.get(settings.PREVIEW_LINE_SPACING))
        form.addRow(_("Line spacing"), self.line_spacing)
        self.paragraph_spacing = QSpinBox()
        self.paragraph_spacing.setRange(0, 250)
        self.paragraph_spacing.setSingleStep(5)
        self.paragraph_spacing.setSuffix(" %")
        self.paragraph_spacing.setToolTip(
            _("The space under each paragraph, as a share of the text size")
        )
        self.paragraph_spacing.setValue(settings.get(settings.PREVIEW_PARAGRAPH_SPACING))
        form.addRow(_("Space between paragraphs"), self.paragraph_spacing)
        lay.addLayout(form)
        self.update_check = QCheckBox(_("Check for updates when ZettelApp starts"))
        self.update_check.setToolTip(
            _(
                "Downloads a small version file from the ZettelApp website. Nothing about you "
                "or your notes is sent, and a new version is announced only once."
            )
        )
        self.update_check.setChecked(settings.get(settings.UPDATE_CHECK))
        lay.addWidget(self.update_check)
        lay.addWidget(
            label(
                _(
                    "Notes are saved automatically. Your vault is a folder with a SQLite database "
                    "and an assets folder; open another one from File ▸ Open Vault."
                ),
                "caption",
                wrap=True,
            )
        )
