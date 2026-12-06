"""Tools ▸ Options ▸ Accessibility."""

from __future__ import annotations

from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QVBoxLayout

from zettelapp import platforms, settings
from zettelapp.i18n import _
from zettelapp.ui.widgets import label

INTERFACE_SIZES = (100, 125, 150, 175, 200)


class AccessibilityPage:
    """The Accessibility page of OptionsDialog: what low vision and the keyboard need."""

    def _accessibility(self, lay: QVBoxLayout) -> None:
        form = QFormLayout()
        self.interface_size = QComboBox()
        system = round(platforms.current().text_scale() * 100)
        self.interface_size.addItem(_("Use system setting ({percent} %)").format(percent=system), 0)
        for percent in INTERFACE_SIZES:
            self.interface_size.addItem(f"{percent} %", percent)
        self.interface_size.setToolTip(
            _("Makes text, icons and buttons larger together, so nothing is cut off")
        )
        chosen = self.interface_size.findData(settings.get(settings.UI_SCALE))
        self.interface_size.setCurrentIndex(max(0, chosen))
        self._interface_size_before = self.interface_size.currentData()
        form.addRow(_("Interface size"), self.interface_size)
        lay.addLayout(form)
        self.high_contrast = QCheckBox(_("High contrast colours"))
        self.high_contrast.setToolTip(
            _(
                "The same as App theme ▸ High contrast on the General page. On Use system "
                "setting, ZettelApp follows the system's contrast theme, in its colours."
            )
        )
        self.high_contrast.setChecked(self.theme.currentData() == "contrast")
        self._theme_before_contrast = "system"
        self.high_contrast.toggled.connect(self._high_contrast_toggled)
        self.theme.currentIndexChanged.connect(
            lambda: self.high_contrast.setChecked(self.theme.currentData() == "contrast")
        )
        lay.addWidget(self.high_contrast)
        self.tab_moves = QCheckBox(_("Tab moves to the next control"))
        self.tab_moves.setToolTip(
            _(
                "Also in the note text and the mind map, where Tab otherwise indents and "
                "adds an idea. Insert still adds an idea to the map."
            )
        )
        self.tab_moves.setChecked(settings.get(settings.TAB_MOVES_FOCUS))
        lay.addWidget(self.tab_moves)
        lay.addWidget(
            label(
                _(
                    "The interface size applies when ZettelApp starts again. The editor's text "
                    "size and the spacing of the Reading view are on the General page."
                ),
                "caption",
                wrap=True,
            )
        )

    def _high_contrast_toggled(self, on: bool) -> None:
        """Set App theme to High contrast, or back to the theme it had before."""
        current = self.theme.currentData()
        if on and current != "contrast":
            self._theme_before_contrast = current
            self.theme.setCurrentIndex(self.theme.findData("contrast"))
        elif not on and current == "contrast":
            self.theme.setCurrentIndex(self.theme.findData(self._theme_before_contrast))

    def _apply_accessibility(self) -> bool:
        """Store the page's choices; True if one of them needs a restart."""
        settings.put(settings.TAB_MOVES_FOCUS, self.tab_moves.isChecked())
        size = self.interface_size.currentData()
        if size == self._interface_size_before:
            return False
        settings.put(settings.UI_SCALE, size)
        self._interface_size_before = size
        return True
