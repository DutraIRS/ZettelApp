"""Tools ▸ Options ▸ Accessibility."""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFormLayout, QVBoxLayout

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

    def _apply_accessibility(self) -> bool:
        """Store the page's choices; True if one of them needs a restart."""
        size = self.interface_size.currentData()
        if size == self._interface_size_before:
            return False
        settings.put(settings.UI_SCALE, size)
        self._interface_size_before = size
        return True
