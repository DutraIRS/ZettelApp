"""Tools ▸ Options ▸ Zotero."""

from __future__ import annotations

from PySide6.QtWidgets import QFormLayout, QHBoxLayout, QPushButton, QSpinBox, QVBoxLayout

from zettelapp import settings
from zettelapp.i18n import _
from zettelapp.ui import icons
from zettelapp.ui.widgets import label
from zettelapp.ui.workers import run_task


class ZoteroPage:
    """The Zotero page of OptionsDialog."""

    def _zotero(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "Cite Zotero items in notes (Insert ▸ Zotero Reference) and create "
                    "literature notes linked to them. "
                    "ZettelApp reads your library through Zotero's local API, which "
                    "never leaves this computer and is "
                    "read-only. Turn it on in Zotero 7 or later: Settings ▸ Advanced ▸ "
                    "“Allow other applications on this "
                    "computer to communicate with Zotero”. Clicking a zotero:// link "
                    "opens the item or PDF in Zotero."
                ),
                "caption",
                wrap=True,
            )
        )
        form = QFormLayout()
        self.zotero_port = QSpinBox()
        self.zotero_port.setRange(1024, 65535)
        self.zotero_port.setValue(settings.get(settings.ZOTERO_PORT))
        form.addRow(_("Zotero port"), self.zotero_port)
        lay.addLayout(form)
        test = QPushButton(_("Test connection"))
        test.setIcon(icons.icon("check"))
        self.zotero_status = label("", "secondary", wrap=True)
        test.clicked.connect(self._test_zotero)
        row = QHBoxLayout()
        row.addWidget(test)
        row.addWidget(self.zotero_status, 1)
        lay.addLayout(row)

    def _test_zotero(self) -> None:
        from zettelapp.core.zotero import ZoteroClient

        self.zotero_status.setText(_("Testing…"))
        run_task(
            lambda: ZoteroClient(self.zotero_port.value()).search("", limit=1),
            on_done=lambda items: self.zotero_status.setText(_("Connected to Zotero.")),
            on_error=lambda msg: self.zotero_status.setText(msg),
        )
