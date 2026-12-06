"""Tools ▸ Options ▸ MCP server."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QVBoxLayout,
)

from zettelapp import platforms, settings
from zettelapp.i18n import _
from zettelapp.ui.widgets import label, link_button


def _merge_mcp_entry(config: dict, entry: dict) -> dict:
    """Return a copy with the ZettelApp server after validating the nested shape."""
    servers = config.get("mcpServers", {})
    if not isinstance(servers, dict):
        raise ValueError(_("The existing 'mcpServers' configuration is not a JSON object."))
    merged = dict(config)
    merged["mcpServers"] = {**servers, "zettelapp": entry}
    return merged


def mcp_command(vault: Path | None, allow_writes: bool) -> tuple[str, list[str], dict]:
    """Command, arguments and environment for launching the MCP server."""
    args = ["--vault", str(vault)] if vault else []
    if allow_writes:
        args.append("--allow-writes")
    if (alias := platforms.current().mcp_alias()) is not None:  # Microsoft Store build
        return str(alias), args, {}
    # Flatpak and Snap: the client runs on the host, where the sandbox's Python and paths
    # don't exist. Start the server through the sandbox instead; it then shares the app's
    # runtime folder, so it sees the app's MCP switch.
    if flatpak_id := os.environ.get("FLATPAK_ID"):
        return "flatpak", ["run", "--command=zettelapp-mcp", flatpak_id, *args], {}
    if os.environ.get("SNAP") and (
        snap := os.environ.get("SNAP_INSTANCE_NAME") or os.environ.get("SNAP_NAME")
    ):
        return "snap", ["run", f"{snap}.zettelapp-mcp", *args], {}
    if getattr(sys, "frozen", False):
        app = Path(sys.executable)  # the server sits beside it, named alike (.exe on Windows)
        return str(app.with_name("zettelapp-mcp" + app.suffix)), args, {}
    root = str(Path(__file__).resolve().parents[3])  # zettelapp/ui/options/mcp.py
    return sys.executable, ["-m", "zettelapp.mcp_main", *args], {"PYTHONPATH": root}


def claude_desktop_config_path() -> Path:
    return platforms.current().app_settings_root() / "Claude" / "claude_desktop_config.json"


class McpPage:
    """The MCP server page of OptionsDialog."""

    def _mcp(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "ZettelApp includes a Model Context Protocol (MCP) server, so "
                    "assistants such as "
                    "Claude Desktop or Claude Code can search and read your vault. It "
                    "works only while "
                    "ZettelApp is open and the MCP switch in the status bar is on. The "
                    "switch is off "
                    "whenever ZettelApp starts, and the server stops as soon as you "
                    "switch it off or "
                    "close ZettelApp. Turn the switch on before you start your MCP "
                    "client, or reconnect "
                    "ZettelApp in the client afterwards. The server talks over standard "
                    "input/output "
                    "(no network port) and is read-only unless you allow changes below."
                ),
                "caption",
                wrap=True,
            )
        )
        self.mcp_writes = QCheckBox(_("Allow MCP clients to create notes and links"))
        self.mcp_writes.setChecked(settings.get(settings.MCP_ALLOW_WRITES))
        self.mcp_writes.toggled.connect(self._update_mcp_snippets)
        lay.addWidget(self.mcp_writes)
        self.mcp_review = QCheckBox(_("Hold their changes for my approval (Activity ▸ To approve)"))
        self.mcp_review.setChecked(settings.get(settings.MCP_REVIEW_WRITES))
        self.mcp_review.setEnabled(self.mcp_writes.isChecked())
        self.mcp_writes.toggled.connect(self.mcp_review.setEnabled)
        review_row = QHBoxLayout()
        review_row.addSpacing(24)  # it belongs to the option above
        review_row.addWidget(self.mcp_review)
        review_row.addStretch(1)
        lay.addLayout(review_row)
        lay.addWidget(label("Claude Desktop (claude_desktop_config.json)", "section"))
        self.mcp_json = QPlainTextEdit()
        self.mcp_json.setReadOnly(True)
        self.mcp_json.setAccessibleName("Claude Desktop (claude_desktop_config.json)")
        self.mcp_json.setFixedHeight(150)
        lay.addWidget(self.mcp_json)
        row = QHBoxLayout()
        row.addWidget(
            link_button(
                _("Copy"), lambda: QGuiApplication.clipboard().setText(self.mcp_json.toPlainText())
            )
        )
        row.addWidget(link_button(_("Add to Claude Desktop…"), self._install_claude_desktop))
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(label("Claude Code", "section"))
        self.mcp_cli = QLineEdit()
        self.mcp_cli.setReadOnly(True)
        self.mcp_cli.setAccessibleName("Claude Code")
        lay.addWidget(self.mcp_cli)
        lay.addWidget(
            link_button(
                _("Copy"), lambda: QGuiApplication.clipboard().setText(self.mcp_cli.text())
            ),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        self._update_mcp_snippets()

    def _mcp_entry(self) -> dict:
        command, args, env = mcp_command(
            self.window.vault.folder if self.window.vault else None, self.mcp_writes.isChecked()
        )
        entry = {"command": command, "args": args}
        if env:
            entry["env"] = env
        return entry

    def _update_mcp_snippets(self) -> None:
        entry = self._mcp_entry()
        self.mcp_json.setPlainText(json.dumps({"mcpServers": {"zettelapp": entry}}, indent=2))
        quoted = " ".join(f'"{a}"' if " " in a else a for a in [entry["command"], *entry["args"]])
        env = "".join(f" -e {k}={v}" for k, v in entry.get("env", {}).items())
        self.mcp_cli.setText(f"claude mcp add zettelapp{env} -- {quoted}")

    def _install_claude_desktop(self) -> None:
        path = claude_desktop_config_path()
        if (
            QMessageBox.question(
                self,
                _("Add to Claude Desktop"),
                _(
                    "Add the ZettelApp MCP server to\n{path}?\n\nA backup of the current "
                    "file is saved next to it. Restart Claude Desktop afterwards."
                ).format(path=path),
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        try:
            config = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if not isinstance(config, dict):
                raise ValueError(_("The existing configuration is not a JSON object."))
            config = _merge_mcp_entry(config, self._mcp_entry())
            if path.exists():
                shutil.copy2(path, path.with_suffix(".json.bak"))
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(config, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self,
                _("Add to Claude Desktop"),
                _("Could not update the configuration: {error}").format(error=exc),
            )
            return
        QMessageBox.information(
            self, _("Add to Claude Desktop"), _("Done. Restart Claude Desktop to load ZettelApp.")
        )
