"""The status bar's MCP switch."""

from __future__ import annotations

import logging

from PySide6.QtWidgets import QHBoxLayout, QWidget

from zettelapp import settings
from zettelapp.i18n import _
from zettelapp.mcp_switch import McpSwitch
from zettelapp.ui.widgets import ToggleSwitch, label

log = logging.getLogger(__name__)


class McpSwitchMixin:
    """The status bar's MCP switch. A part of MainWindow."""

    def _build_mcp_switch(self) -> QWidget:
        """The status-bar switch that lets MCP clients (AI agents) reach the vault.

        Always off when ZettelApp starts; the state is never saved."""
        self.mcp_switch = McpSwitch()
        self.mcp_toggle = ToggleSwitch()
        self.mcp_toggle.setAccessibleName(_("Let AI agents use ZettelApp through MCP"))
        self.mcp_toggle.toggled.connect(self._set_mcp)
        self.mcp_label = label(_("MCP off"), "caption")
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 10, 0)
        row.setSpacing(4)
        row.addWidget(self.mcp_toggle)
        row.addWidget(self.mcp_label)
        box.setToolTip(
            _(
                "MCP lets AI agents such as Claude Desktop or Claude Code search and "
                "read your notes.\n"
                "It works only while ZettelApp is open and this switch is on. The switch is off\n"
                "whenever ZettelApp starts, and the agent's connection stops when you switch it\n"
                "off or close ZettelApp. Set it up in Tools ▸ Options ▸ MCP server."
            )
        )
        return box

    def _set_mcp(self, on: bool) -> None:
        try:
            if on:
                self.mcp_switch.on()
            else:
                self.mcp_switch.off()
        except OSError:
            log.exception("Could not switch MCP access")
            self.mcp_toggle.blockSignals(True)
            self.mcp_toggle.setChecked(self.mcp_switch.is_on)
            self.mcp_toggle.blockSignals(False)
            self.statusBar().showMessage(_("Could not switch MCP on."), 6000)
            return
        self.mcp_label.setText(_("MCP on") if on else _("MCP off"))
        if on:
            self.statusBar().showMessage(
                _(
                    "MCP is on: AI agents connected to ZettelApp can read and add to your notes "
                    "until you switch it off or close ZettelApp."
                )
                if settings.get(settings.MCP_ALLOW_WRITES)
                else _(
                    "MCP is on: AI agents connected to ZettelApp can read your notes until you "
                    "switch it off or close ZettelApp."
                ),
                8000,
            )
        else:
            self.statusBar().showMessage(
                _("MCP is off: AI agents can no longer reach your notes."), 5000
            )
