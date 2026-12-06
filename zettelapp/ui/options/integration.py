"""Tools ▸ Options ▸ Desktop integration."""

from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QPushButton, QVBoxLayout

from zettelapp import platforms
from zettelapp.i18n import _
from zettelapp.ui.widgets import label


class IntegrationPage:
    """The Desktop integration page of OptionsDialog."""

    def _integration(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "Register zettelapp:// links so that links on Anki cards (and "
                    "elsewhere) open the "
                    "matching note. Your installer or package does this for you; use this for the "
                    "portable version or when running from source. Only “open note” "
                    "links are accepted."
                ),
                "caption",
                wrap=True,
            )
        )
        self.protocol_status = label("", "secondary")
        lay.addWidget(self.protocol_status)
        row = QHBoxLayout()
        register = QPushButton(_("Register links"))
        register.clicked.connect(
            lambda: (platforms.current().register_links(), self._update_protocol())
        )
        unregister = QPushButton(_("Remove registration"))
        unregister.clicked.connect(
            lambda: (platforms.current().unregister_links(), self._update_protocol())
        )
        row.addWidget(register)
        row.addWidget(unregister)
        row.addStretch(1)
        lay.addLayout(row)
        if platforms.current().packaged():  # the package's manifest registers them
            register.setEnabled(False)
            unregister.setEnabled(False)
        self._update_protocol()

    def _update_protocol(self) -> None:
        if platforms.current().packaged():
            self.protocol_status.setText(_("Registered by the ZettelApp package."))
            return
        command = platforms.current().links_command()
        self.protocol_status.setText(
            _("Registered: {command}").format(command=command) if command else _("Not registered.")
        )
