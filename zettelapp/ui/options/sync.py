"""Tools ▸ Options ▸ Sync: the synced folder and Wi-Fi sync, as the Tools menu offers them."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout

from zettelapp import settings
from zettelapp.core.wifi_sync import PSK_AVAILABLE
from zettelapp.i18n import _
from zettelapp.ui.widgets import label


class SyncPage:
    """The Sync page of OptionsDialog."""

    def _sync(self, lay: QVBoxLayout) -> None:
        lay.addWidget(label(_("Synced folder"), "section"))
        self.sync_folder_label = label("", "caption", wrap=True)
        lay.addWidget(self.sync_folder_label)
        row = QHBoxLayout()
        self.sync_choose = QPushButton()
        self.sync_choose.clicked.connect(self._choose_sync_folder)
        self.sync_now = QPushButton(_("Sync now"))
        self.sync_now.clicked.connect(self._sync_now)
        self.sync_stop = QPushButton(_("Stop syncing"))
        self.sync_stop.clicked.connect(self._stop_syncing)
        for button in (self.sync_choose, self.sync_now, self.sync_stop):
            row.addWidget(button)
        row.addStretch(1)
        lay.addLayout(row)
        self._show_sync_folder()

        lay.addSpacing(12)
        lay.addWidget(label(_("Sync over Wi-Fi"), "section"))
        if not PSK_AVAILABLE:
            lay.addWidget(
                label(_("Wi-Fi sync needs Python 3.13 or newer on this machine."), wrap=True)
            )
            return
        from zettelapp.ui.wifi_sync import WifiSyncPanel

        self.wifi_panel = WifiSyncPanel(self.window.wifi)  # acts at once, as the buttons above
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(self.wifi_panel)
        lay.addWidget(scroll, 100)  # the rest of the page, before the stretch below it

    def _show_sync_folder(self) -> None:
        folder = settings.get(settings.SYNC_FOLDER, "")
        self.sync_folder_label.setText(
            folder or _("Choose the folder your devices keep synchronised")
        )
        self.sync_choose.setText(_("Change folder…") if folder else _("Sync through a folder"))
        self.sync_now.setEnabled(bool(folder) and self.window.vault is not None)
        self.sync_stop.setVisible(bool(folder))

    def _choose_sync_folder(self) -> None:
        folder = self.window.choose_sync_folder(self)
        if folder is not None:
            self._show_sync_folder()

    def _sync_now(self) -> None:
        folder = settings.get(settings.SYNC_FOLDER, "")
        if folder:
            self.window.sync_with_folder(Path(folder))

    def _stop_syncing(self) -> None:
        settings.put(settings.SYNC_FOLDER, "")
        self._show_sync_folder()
