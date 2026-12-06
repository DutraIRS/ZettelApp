"""Sync over Wi-Fi in the app: the controller that announces the vault, answers
paired devices and rounds with them; and the dialog to turn it on and pair.

The controller owns the sync server and the announcer while a vault is open.
A round exchanges log entries with every paired device in reach in a worker
thread, then merges on the GUI thread through the synced folder's own merge —
the same pattern as the folder dialog. Rounds happen when the vault opens,
shortly after an edit (debounced), and from *Sync now*.
"""

from __future__ import annotations

import json

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from zettelapp import settings
from zettelapp.core.sync import _device_id, sync_folder
from zettelapp.core.wifi_sync import (
    PAIRING_IDENTITY,
    PSK_AVAILABLE,
    Announcer,
    SyncServer,
    new_pairing_code,
    pair_with,
    pairing_key,
    peer_key,
    round_with,
)
from zettelapp.i18n import _, n_
from zettelapp.ui.workers import run_task

# --- the paired devices, in this machine's settings ---------------------------------


def paired_peers() -> dict[str, bytes]:
    """The devices this machine has paired with, by device id, with their keys."""
    raw = settings.get(settings.WIFI_PEERS, "")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    peers = {}
    for device, key in data.items():
        try:
            peers[str(device)] = bytes.fromhex(str(key))
        except ValueError:
            continue
    return peers


def remember_peer(device: str, key: bytes) -> None:
    peers = paired_peers()
    peers[device] = key
    settings.put(settings.WIFI_PEERS, json.dumps({k: v.hex() for k, v in peers.items()}))


def forget_peer(device: str) -> None:
    peers = paired_peers()
    peers.pop(device, None)
    settings.put(settings.WIFI_PEERS, json.dumps({k: v.hex() for k, v in peers.items()}))


# --- the controller -----------------------------------------------------------------


class WifiSync(QObject):
    """Announces the open vault, answers paired devices, and rounds with them."""

    reachChanged = Signal(dict)
    roundDone = Signal(list)
    roundFailed = Signal(str)
    pairedWith = Signal(str)

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.vault = None
        self.server: SyncServer | None = None
        self.announcer: Announcer | None = None
        self.device = ""
        self._pairing_code: str | None = None
        self._busy = False
        self.reach: dict[str, tuple[str, int]] = {}
        # A round when the vault opens, and one shortly after each edit.
        self.open_timer = QTimer(self, singleShot=True, interval=20_000, timeout=self.round)
        self.edit_timer = QTimer(self, singleShot=True, interval=15_000, timeout=self.round)
        self.roundDone.connect(lambda _results: self.window.vault_changed_elsewhere())
        self.reachChanged.connect(self._update_status)

    # --- lifecycle ------------------------------------------------------

    def enabled(self) -> bool:
        return bool(settings.get(settings.WIFI_SYNC_ENABLED, False))

    def set_enabled(self, on: bool) -> None:
        settings.put(settings.WIFI_SYNC_ENABLED, bool(on))
        if self.vault is not None:
            self.start() if on else self.stop()
        self._update_status()

    def attach(self, vault) -> None:
        """The vault opened: announce it and round shortly."""
        self.stop()
        self.vault = vault
        self.device = _device_id(vault)
        if self.enabled():
            self.start()

    def detach(self) -> None:
        self.stop()
        self.vault = None
        self._update_status()

    def start(self) -> None:
        if self.vault is None:
            return
        if not PSK_AVAILABLE:
            self.roundFailed.emit(_("Wi-Fi sync needs Python 3.13 or newer on this machine."))
            return
        vault = self.vault
        peers = paired_peers()

        def key_for(identity: str) -> bytes | None:
            if identity == PAIRING_IDENTITY:
                return pairing_key(self._pairing_code) if self._pairing_code else None
            return peers.get(identity)

        self.server = SyncServer(
            vault.folder,
            vault.vault_id,
            self.device,
            key_for,
            on_pair=self._paired_from_server,
        )
        port = self.server.start()
        self.announcer = Announcer(vault.vault_id, self.device, self.reachChanged.emit)
        self.announcer.register(port)
        self.announcer.browse()
        self.open_timer.start()
        self.reachChanged.emit({})

    def stop(self) -> None:
        self.open_timer.stop()
        self.edit_timer.stop()
        if self.announcer is not None:
            self.announcer.close()
            self.announcer = None
        if self.server is not None:
            self.server.stop()
            self.server = None
        self.reach = {}

    def shutdown(self) -> None:
        """The app is closing."""
        self.stop()

    # --- pairing --------------------------------------------------------

    def arm_pairing(self) -> str:
        """Show a code: the other device types it, and both keep the same key.
        The code stays valid while the dialog is open."""
        self._pairing_code = new_pairing_code()
        return self._pairing_code

    def current_code(self) -> str:
        """The code on screen right now, arming it if the dialog just opened."""
        if self._pairing_code is None:
            return self.arm_pairing()
        return self._pairing_code

    def disarm_pairing(self) -> None:
        self._pairing_code = None

    def pair_with_reachable(self, peer: str, code: str) -> None:
        """Pair with a device in reach through the code typed here."""
        if self.announcer is None or peer not in self.reach:
            self.roundFailed.emit(_("That device is no longer in reach."))
            return
        address, port = self.reach[peer]
        device = self.device

        def work():
            return pair_with(address, port, code, device)

        run_task(work, on_done=lambda done: self._paired(peer, done))

    def _paired_from_server(self, peer: str) -> None:
        """The server thread: the peer typed our code. Compute and keep the key."""
        code = self._pairing_code
        if code is None:
            return
        remember_peer(peer, peer_key(code, self.device, peer))
        self.pairedWith.emit(peer)

    def _paired(self, _peer: str, done) -> None:
        """We typed the peer's code and the handshake succeeded."""
        peer_device, key_hex = done
        remember_peer(peer_device, bytes.fromhex(key_hex))
        self.pairedWith.emit(peer_device)

    # --- rounds ---------------------------------------------------------

    def note_saved(self) -> None:
        if self.server is not None:
            self.edit_timer.start()

    def round(self) -> None:
        """Exchange and merge once with every paired device in reach."""
        if self.vault is None or self._busy or self.server is None:
            return
        devices = dict(self.reach)
        peers = paired_peers()
        targets = {d: devices[d] for d in devices if d in peers}
        if not targets:
            if devices:
                self.roundFailed.emit(_("The devices in reach are not paired yet."))
            return
        vault = self.vault
        self._busy = True

        def work():
            results = []
            for peer, (address, port) in targets.items():
                key = peers[peer]
                results.append(
                    round_with(address, port, vault.folder, vault.vault_id, self.device, peer, key)
                )
            return results

        def done(results):
            self._busy = False
            result = sync_folder(vault, vault.folder, device=self.device, state="sync-wifi")
            self.roundDone.emit(results)
            self.window.statusBar().showMessage(
                _(
                    "Synced over Wi-Fi: {exported} notes exported, {imported} notes brought in "
                    "({peers} devices in reach)."
                ).format(**result, peers=len(targets)),
                10000,
            )

        def failed(error):
            self._busy = False
            message = error.args[0] if error.args else str(error)
            self.roundFailed.emit(message)

        run_task(work, on_done=done, on_error=failed)

    # --- status ---------------------------------------------------------

    def _update_status(self, *_args) -> None:
        label = getattr(self.window, "status_wifi", None)
        if label is None:
            return
        count = len(self.reach)
        if self.enabled() and self.vault is not None and count:
            label.setText(
                n_(
                    "1 device in reach over Wi-Fi", "{count} devices in reach over Wi-Fi", count
                ).format(count=count)
            )
            label.show()
        else:
            label.hide()


# --- the dialog ---------------------------------------------------------------------


class WifiSyncDialog(QDialog):
    """Turn Wi-Fi sync on, pair with a device, forget the paired ones."""

    def __init__(self, window, wifi: WifiSync):
        super().__init__(window)
        self.wifi = wifi
        self.setWindowTitle(_("Sync over Wi-Fi"))
        outer = QVBoxLayout(self)
        outer.setSpacing(12)

        if not PSK_AVAILABLE:
            outer.addWidget(QLabel(_("Wi-Fi sync needs Python 3.13 or newer on this machine.")))
            close = QPushButton(_("Close"))
            close.clicked.connect(self.reject)
            outer.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
            return

        self.switch = QCheckBox(_("Sync with paired devices over the local network"))
        self.switch.setChecked(wifi.enabled())
        self.switch.toggled.connect(self._toggled)
        outer.addWidget(self.switch)

        pairing = QGroupBox(_("Pair with a device"))
        pair_layout = QVBoxLayout(pairing)
        pair_layout.addWidget(
            QLabel(
                _(
                    "Open this dialog on both devices, on the same network. Show the code on "
                    "one, type it on the other, and the two devices pair once."
                )
            )
        )
        code_row = QHBoxLayout()
        code_row.addWidget(QLabel(_("This device's code")))
        self.code_label = QLabel("")
        self.code_label.setObjectName("Toast")
        f = self.code_label.font()
        f.setPointSize(14)
        self.code_label.setFont(f)
        self.code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        code_row.addWidget(self.code_label)
        code_row.addStretch(1)
        self.new_code_button = QPushButton(_("New code"))
        self.new_code_button.clicked.connect(self._new_code)
        code_row.addWidget(self.new_code_button)
        pair_layout.addLayout(code_row)

        reach_row = QHBoxLayout()
        reach_row.addWidget(QLabel(_("Devices in reach")))
        self.reach_combo = QComboBox()
        self.reach_combo.setMinimumWidth(180)
        reach_row.addWidget(self.reach_combo, 1)
        pair_layout.addLayout(reach_row)

        type_row = QHBoxLayout()
        type_row.addWidget(QLabel(_("The other device's code")))
        self.code_edit = QLineEdit()
        self.code_edit.setPlaceholderText(_("123456789"))
        self.code_edit.setMaxLength(9)
        type_row.addWidget(self.code_edit, 1)
        self.pair_button = QPushButton(_("Pair"))
        self.pair_button.setEnabled(False)
        self.pair_button.clicked.connect(self._pair)
        type_row.addWidget(self.pair_button)
        pair_layout.addLayout(type_row)
        outer.addWidget(pairing)

        self.paired_box = QGroupBox(_("Paired devices"))
        self.paired_list = QListWidget(self.paired_box)
        box_layout = QVBoxLayout(self.paired_box)
        box_layout.addWidget(self.paired_list)
        forget = QPushButton(_("Forget"))
        forget.clicked.connect(self._forget)
        box_layout.addWidget(forget, 0, Qt.AlignmentFlag.AlignRight)
        outer.addWidget(self.paired_box)

        self.rearm_button = None
        self.refresh()
        wifi.reachChanged.connect(self._reach_changed)
        wifi.pairedWith.connect(self._paired)
        wifi.roundFailed.connect(lambda m: self.window.statusBar().showMessage(m, 8000))

    # --- behaviour ------------------------------------------------------

    def refresh(self) -> None:
        self.code_label.setText(self._format_code(self.wifi.current_code()))
        self.reach_combo.clear()
        for device in sorted(self.wifi.reach):
            self.reach_combo.addItem(device[:8], device)
        self.pair_button.setEnabled(bool(self.reach_combo.count()))
        self.paired_list.clear()
        for device in sorted(paired_peers()):
            self.paired_list.addItem(device[:8])

    def _new_code(self) -> None:
        self.code_label.setText(self._format_code(self.wifi.arm_pairing()))

    def _reach_changed(self, _reach: dict) -> None:
        self.refresh()

    def _paired(self, _peer: str) -> None:
        self.refresh()

    def _toggled(self, on: bool) -> None:
        self.wifi.set_enabled(on)

    def _pair(self) -> None:
        device = self.reach_combo.currentData()
        code = self.code_edit.text().strip()
        if device and len(code) == 9 and code.isdigit():
            self.wifi.pair_with_reachable(device, code)

    def _forget(self) -> None:
        item = self.paired_list.currentItem()
        if item is not None:
            for device in sorted(paired_peers()):
                if device[:8] == item.text():
                    forget_peer(device)
                    break
        self.refresh()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.wifi.disarm_pairing()
        super().closeEvent(event)

    @staticmethod
    def _format_code(code: str) -> str:
        return " ".join(code[i : i + 3] for i in (0, 3, 6))
