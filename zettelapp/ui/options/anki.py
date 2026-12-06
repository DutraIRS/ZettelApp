"""Tools ▸ Options ▸ Anki."""

from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QLineEdit, QSpinBox, QVBoxLayout

from zettelapp import settings
from zettelapp.i18n import _
from zettelapp.ui.widgets import label


class AnkiPage:
    """The Anki page of OptionsDialog."""

    def _anki(self, lay: QVBoxLayout) -> None:
        form = QFormLayout()
        self.anki_port = QSpinBox()
        self.anki_port.setRange(1024, 65535)
        self.anki_port.setValue(settings.get(settings.ANKI_PORT))
        form.addRow(_("AnkiConnect port"), self.anki_port)
        self.anki_deck = QLineEdit(settings.get(settings.ANKI_DECK))
        form.addRow(_("Default deck"), self.anki_deck)
        lay.addLayout(form)
        lay.addWidget(
            label(
                _("ZettelApp only connects to AnkiConnect on this computer (127.0.0.1)."),
                "caption",
                wrap=True,
            )
        )
