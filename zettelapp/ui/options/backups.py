"""Tools ▸ Options ▸ Backups."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QFormLayout,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from zettelapp import platforms, settings
from zettelapp.i18n import _
from zettelapp.paths import backups_dir
from zettelapp.ui.widgets import label


class BackupsPage:
    """The Backups page of OptionsDialog."""

    def _backups(self, lay: QVBoxLayout) -> None:
        self.backup_on = QCheckBox(_("Back up the vault database once a day when it is opened"))
        self.backup_on.setChecked(settings.get(settings.BACKUP_ENABLED))
        lay.addWidget(self.backup_on)
        form = QFormLayout()
        self.backup_keep = QSpinBox()
        self.backup_keep.setRange(1, 100)
        self.backup_keep.setValue(settings.get(settings.BACKUP_KEEP))
        form.addRow(_("Keep the newest"), self.backup_keep)
        lay.addLayout(form)
        lay.addWidget(
            label(
                _(
                    "Backups are stored in {folder}. Images are content-addressed and "
                    "are never deleted automatically."
                ).format(folder=backups_dir()),
                "caption",
                wrap=True,
            )
        )
        row = QHBoxLayout()
        now = QPushButton(_("Back up now"))
        now.clicked.connect(self.window.backup_now)
        folder = QPushButton(_("Open backups folder"))
        folder.clicked.connect(lambda: platforms.current().reveal(backups_dir()))
        row.addWidget(now)
        row.addWidget(folder)
        row.addStretch(1)
        lay.addLayout(row)

        lay.addSpacing(12)
        lay.addWidget(label(_("History"), "section"))
        lay.addWidget(
            label(
                _(
                    "Every change to your notes is kept in the vault: every version for 30 days, "
                    "then the first of each day, and past a year the first of each week. Deleting "
                    "a note for good, from the trash, deletes its history too. Edit ▸ "
                    "Note History… "
                    "shows a note's versions."
                ),
                "caption",
                wrap=True,
            )
        )
        clear = QPushButton(_("Clear History…"))
        clear.setEnabled(self.window.vault is not None)
        clear.clicked.connect(self._clear_history)
        row = QHBoxLayout()
        row.addWidget(clear)
        row.addStretch(1)
        lay.addLayout(row)

    def _clear_history(self) -> None:
        vault = self.window.vault
        if vault is None:
            return
        answer = QMessageBox.question(
            self,
            _("Clear History…").rstrip("…"),
            _("Forget the history of every note in this vault? This can't be undone."),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        vault.clear_history()
        self.window.statusBar().showMessage(_("History cleared."), 5000)
