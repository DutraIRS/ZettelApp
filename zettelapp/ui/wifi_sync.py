"""Sync over Wi-Fi in the app: the controller that announces the vault, answers
paired devices and rounds with them; and the dialog to turn it on and pair.

The controller owns the sync server and the announcer while a vault is open.
A round exchanges log entries with every paired device in reach in a worker
thread, then merges on the GUI thread through the synced folder's own merge —
the same pattern as the folder dialog. Rounds happen when the vault opens,
shortly after an edit (debounced), and from *Sync now* — with every paired
device in reach, or with one chosen in the list (at its last address if it
was not discovered).

Two computers that keep different vaults sync only once one joins the other's
(core.sync_join): the one that typed the code is asked to.
"""

from __future__ import annotations

import sqlite3
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from zettelapp import settings
from zettelapp.core.pairing import PairingCode
from zettelapp.core.sync import _device_id, sync_folder
from zettelapp.core.sync_join import folder_vaults, join_vault, own_notes
from zettelapp.core.vault.base import VaultError
from zettelapp.core.wifi_sync import (
    PSK_AVAILABLE,
    Announcer,
    PairResult,
    SyncServer,
    WifiSyncError,
    asks_to_join,
    device_name,
    forget_peer,
    local_address,
    pair_with,
    paired_peers,
    remember_peer,
    round_with,
)
from zettelapp.i18n import _, n_
from zettelapp.paths import backups_dir
from zettelapp.ui.widgets import label
from zettelapp.ui.workers import run_task


def _exchange_all(targets: dict, peers: dict, folder, vault_id: str, device: str) -> list[dict]:
    """One exchange with each target, in a worker thread (which never touches the
    vault's database: the caller reads *folder* and *vault_id*). A device that cannot
    be reached is skipped; the round fails only when none could."""
    results, errors = [], []
    for peer, (address, port) in targets.items():
        try:
            found = round_with(
                address,
                port,
                folder,
                vault_id,
                device,
                peer,
                peers[peer].key,
                name=device_name(),
            )
        except WifiSyncError as error:
            errors.append(error)
            continue
        results.append({**found, "device": peer, "address": address, "port": port})
    if errors and not results:
        raise errors[0]
    return results


# --- the controller -----------------------------------------------------------------


class WifiSync(QObject):
    """Announces the open vault, answers paired devices, and rounds with them."""

    reachChanged = Signal(dict)
    roundDone = Signal(list)
    roundFailed = Signal(str)
    pairedWith = Signal(str)
    codeChanged = Signal()  # from the server's thread: too many wrong tries, there is a new one
    notice = Signal(str)  # something for the panel to say: how joining a vault went
    peerRound = Signal(object)  # from the server's thread: an Event to set once merged

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.vault = None
        self.server: SyncServer | None = None
        self.announcer: Announcer | None = None
        self.device = ""
        self.code = PairingCode(on_change=self.codeChanged.emit)
        self._busy = False
        self.reach: dict = {}  # device id -> Reach
        # A round when the vault opens, and one shortly after each edit.
        self.open_timer = QTimer(self, singleShot=True, interval=20_000, timeout=self.round)
        self.edit_timer = QTimer(self, singleShot=True, interval=15_000, timeout=self.round)
        self.roundDone.connect(lambda _results: self.window.vault_changed_elsewhere())
        self.peerRound.connect(self._merge_logs)
        self.reachChanged.connect(self._reach_changed)  # from the announcer's thread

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

        def key_for(identity: str) -> bytes | None:
            # Read at each connection: devices are paired and forgotten while this runs.
            peer = paired_peers().get(identity)
            return peer.key if peer else None

        self.server = SyncServer(
            vault.folder,
            vault.vault_id,
            self.device,
            key_for,
            on_pair=self._paired_from_server,
            name=device_name(),
            on_round=self._round_from_server,
            kind="computer",
            code=self.code,
        )
        port = self.server.start()
        self.announcer = Announcer(
            vault.vault_id, self.device, self.reachChanged.emit, name=device_name()
        )
        self.announcer.register(port)
        self.announcer.set_pairing(bool(self.code.value))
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

    def _reach_changed(self, reach: dict) -> None:
        """What discovery lists now. A stopped announcer's late word counts for nothing."""
        self.reach = reach if self.announcer is not None else {}
        self._update_status()

    # --- pairing --------------------------------------------------------

    def arm_pairing(self) -> str:
        """Show a code: the other device types it, and both keep the same key.
        The code stays valid while the dialog is open."""
        if self.announcer is not None:
            self.announcer.set_pairing(True)  # devices of other vaults may now see this one
        return self.code.show()

    def current_code(self) -> str:
        """The code on screen right now, arming it if the dialog just opened."""
        return self.code.value or self.arm_pairing()

    def disarm_pairing(self) -> None:
        self.code.hide()
        if self.announcer is not None:
            self.announcer.set_pairing(False)

    def address(self) -> str:
        """Where a device that cannot discover this one reaches it: address:port."""
        if self.server is None:
            return ""
        host = local_address()
        return f"{host}:{self.server.port}" if host else ""

    def pair_with_reachable(self, peer: str, code: str) -> None:
        """Pair with a device in reach through the code typed here."""
        if self.announcer is None or peer not in self.reach:
            self.roundFailed.emit(_("That device is no longer in reach."))
            return
        reach = self.reach[peer]
        device, vault_id = self.device, self.vault.vault_id
        serves_on = self.server.port if self.server is not None else 0

        def work():
            told = {"name": device_name(), "vault_id": vault_id, "serves_on": serves_on}
            return pair_with(reach.address, reach.port, code, device, **told, kind="computer")

        run_task(
            work,
            on_done=lambda done: self._paired(reach, done),
            on_error=self.roundFailed.emit,
        )

    def _paired_from_server(self, done: PairResult, host: str, port: int) -> None:
        """The server thread: a device paired with the code shown here; keep the key, and where
        it serves. A device that keeps another vault is asked on its side, not here."""
        remember_peer(done.peer, done.key, name=done.name, address=host, port=port)
        self.pairedWith.emit(done.peer)

    def _paired(self, reach, done) -> None:
        """We typed the peer's code and the handshake succeeded."""
        remember_peer(
            done.peer,
            done.key,
            name=done.name,
            address=reach.address,
            port=reach.port,
        )
        self.pairedWith.emit(done.peer)
        if self.vault is None or not done.vault_id or done.vault_id == self.vault.vault_id:
            return
        if asks_to_join("computer", done.kind, typed=True):  # two computers
            self._offer_join(reach, done)
            return
        self.roundFailed.emit(
            _(
                "Paired with {name}, which keeps another vault. To sync, join this "
                "computer's vault on it."
            ).format(name=done.name or done.peer[:8])
        )

    # --- joining another computer's vault --------------------------------

    def _offer_join(self, reach, done) -> None:
        """Bring the other computer's notes here as logs, then ask whether to join it."""
        vault, folder, device = self.vault, self.vault.folder, self.device
        peer, theirs, key = done.peer, done.vault_id, done.key

        def work():
            address, port, name = reach.address, reach.port, device_name()
            round_with(address, port, folder, theirs, device, peer, key, name=name)
            return folder_vaults(folder).get(theirs, {}).get("notes", 0)

        def ask(notes: int) -> None:
            if self.vault is vault and self.server is not None:  # still the one that paired
                self._ask_join(done, notes)

        run_task(work, on_done=ask, on_error=self.roundFailed.emit)

    def _ask_join(self, done, notes: int) -> None:
        name = done.name or done.peer[:8]
        self.window.editor.flush()
        elsewhere = set(paired_peers()) - {done.peer}
        others = bool(elsewhere or settings.get(settings.SYNC_FOLDER, ""))
        over = QApplication.activeModalWidget() or self.window  # Options may be open
        choice = ask_join(over, name, notes, own_notes(self.vault), others)
        if choice:
            self._join(done, replace=choice == "replace")
        else:
            self.roundFailed.emit(
                _(
                    "Paired with {name}, which keeps another vault. To join it later, pair "
                    "with it again."
                ).format(name=name)
            )

    def _join(self, done, replace: bool) -> None:
        """Become a device of the other computer's vault, merging this computer's notes into
        it or replacing them after a backup, and sync with it."""
        vault, folder = self.vault, self.vault.folder
        try:
            vault.end_editing_session()
            if replace:
                vault.backup(backups_dir() / "before-joining", keep=5)
            self.window.editor.load(None)  # its note may be removed or get another id
            join_vault(vault, done.vault_id, folder, replace)
        except (OSError, sqlite3.Error, VaultError) as error:
            self.roundFailed.emit(str(error))
            return
        # Opened afresh: every page forgets the old notes, and Wi-Fi sync serves the new id.
        if self.window.open_vault(folder):
            self._busy = False
            self.round(only=done.peer, joined=done.name or done.peer[:8])

    # --- rounds ---------------------------------------------------------

    def _round_from_server(self, arrived: bool) -> None:
        """The server thread: a paired device syncs with this computer (see SyncServer)."""
        merged = threading.Event()
        self.peerRound.emit(merged)  # to the GUI thread, which owns the vault
        if not arrived:
            merged.wait(5)  # it is about to read this computer's log

    def _merge_logs(self, merged: threading.Event) -> None:
        """This computer's edits into its log, and what devices left here into the vault."""
        try:
            if self.vault is None or self.server is None:
                return
            self.window.editor.flush(title_done=False)
            found = sync_folder(
                self.vault, self.vault.folder, device=self.device, state="sync-wifi"
            )
            if found["imported"]:
                self.window.vault_changed_elsewhere()
        finally:
            merged.set()

    def note_saved(self) -> None:
        if self.server is not None:
            self.edit_timer.start()

    def _targets(self, peers: dict, only: str | None) -> dict[str, tuple[str, int]]:
        """Where to reach each paired device of this round: where it announces this
        vault, or — when the user chose it — the address it was last reached at."""
        targets = {}
        for device, peer in peers.items():
            if only and device != only:
                continue
            reach = self.reach.get(device)
            if reach is not None and reach.joined:
                targets[device] = (reach.address, reach.port)
            elif only and peer.address and peer.port:
                targets[device] = (peer.address, peer.port)
        return targets

    def round(self, only: str | None = None, joined: str = "") -> None:
        """Exchange and merge once with every paired device in reach, or with *only*; *joined*
        names the device whose vault was just joined."""
        if self.vault is None or self._busy or self.server is None:
            return
        peers = paired_peers()
        targets = self._targets(peers, only)
        if not targets:
            if only or self.reach:
                self.roundFailed.emit(
                    _("That device is not in reach.")
                    if only
                    else _("The devices in reach are not paired yet.")
                )
            return
        vault, device = self.vault, self.device
        folder, vault_id = vault.folder, vault.vault_id  # read here: the worker has no database
        # This machine's edits into its log first, so they travel in this very round.
        self.window.editor.flush(title_done=False)
        before = sync_folder(vault, folder, device=device, state="sync-wifi")
        self._busy = True

        def work():
            return _exchange_all(targets, peers, folder, vault_id, device)

        def done(results):
            self._busy = False
            for found in results:
                remember_peer(
                    found["device"],
                    name=found["name"],
                    address=found["address"],
                    port=found["port"],
                )
            if self.window.vault is vault:  # typed meanwhile: save it before theirs is weighed
                self.window.editor.flush(title_done=False)
            after = sync_folder(vault, folder, device=device, state="sync-wifi")
            result = {key: before[key] + after[key] for key in ("exported", "imported")}
            self.roundDone.emit(results)
            self._say_synced(result, len(targets), joined)

        def failed(message: str):
            self._busy = False
            self.roundFailed.emit(message)

        run_task(work, on_done=done, on_error=failed)

    def _say_synced(self, result: dict, peers: int, joined: str) -> None:
        if joined:
            text = _("Joined the vault of {name}: {imported} notes brought in.")
            text = text.format(name=joined, imported=result["imported"])
            self.notice.emit(text)
        else:
            text = _(
                "Synced over Wi-Fi: {exported} notes exported, {imported} notes brought in "
                "({peers} devices in reach)."
            ).format(**result, peers=peers)
        self.window.statusBar().showMessage(text, 10000)

    # --- status ---------------------------------------------------------

    def _update_status(self, *_args) -> None:
        label = getattr(self.window, "status_wifi", None)
        if label is None:
            return
        count = sum(1 for reach in self.reach.values() if reach.joined)
        if self.enabled() and self.vault is not None and count:
            label.setText(
                n_(
                    "1 device in reach over Wi-Fi", "{count} devices in reach over Wi-Fi", count
                ).format(count=count)
            )
            label.show()
        else:
            label.hide()


# --- the question ------------------------------------------------------------------


def ask_join(parent: QWidget, name: str, theirs: int, own: int, others: bool) -> str:
    """Whether to join the vault of the computer *name*, which holds *theirs* notes while this
    one holds *own*: "merge", "replace" or "" (not now). *others*: devices or a folder
    already sync with this computer's vault."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setTextFormat(Qt.TextFormat.PlainText)  # the name is the other computer's to choose
    box.setWindowTitle(_("Join the vault of {name}?").format(name=name))
    box.setText(
        n_(
            "{name} keeps a vault with {n} note. To sync with it, this computer becomes one of "
            "its devices.",
            "{name} keeps a vault with {n} notes. To sync with it, this computer becomes one of "
            "its devices.",
            theirs,
        ).format(name=name, n=theirs)
    )
    lines = [
        n_(
            "This computer has {n} note of its own.",
            "This computer has {n} notes of its own.",
            own,
        ).format(n=own),
        _("Merge: every device gets this computer's notes, and this computer gets theirs."),
        _("Replace: this computer's notes go; a backup copy of them stays on this computer."),
    ]
    if others:
        lines.append(_("Devices that sync with this computer today would have to join it too."))
    box.setInformativeText("\n\n".join(lines))
    roles = QMessageBox.ButtonRole
    merge = box.addButton(_("Merge my notes into it"), roles.AcceptRole)
    replace = box.addButton(_("Replace my notes with its notes"), roles.DestructiveRole)
    later = box.addButton(_("Not now"), roles.RejectRole)
    box.setDefaultButton(later)
    box.setEscapeButton(later)
    box.exec()
    clicked = box.clickedButton()
    return "merge" if clicked is merge else "replace" if clicked is replace else ""


# --- the panel and its dialog -------------------------------------------------------


class WifiSyncPanel(QWidget):
    """Turn Wi-Fi sync on, pair with a device, sync with and forget the paired ones: in
    Tools ▸ Sync over Wi-Fi and in Options ▸ Sync. The pairing code is on screen, and
    answered, only while the panel shows."""

    def __init__(self, wifi: WifiSync, parent: QWidget | None = None):
        super().__init__(parent)
        self.wifi = wifi
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)

        self.switch = QCheckBox(_("Sync with paired devices over the local network"))
        self.switch.setChecked(wifi.enabled())
        self.switch.toggled.connect(self._toggled)
        outer.addWidget(self.switch)

        pairing = QGroupBox(_("Pair with a device"))
        pair_layout = QVBoxLayout(pairing)
        intro = QLabel(
            _(
                "Open this dialog on both devices, on the same network. Show the code on "
                "one, type it on the other, and the two devices pair once."
            )
        )
        intro.setWordWrap(True)
        pair_layout.addWidget(intro)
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
        self.address_label = QLabel("")
        self.address_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.address_label.setWordWrap(True)
        pair_layout.addWidget(self.address_label)

        reach_row = QHBoxLayout()
        reach_row.addWidget(QLabel(_("Devices in reach")))
        self.reach_combo = QComboBox()
        self.reach_combo.setMinimumWidth(180)
        self.reach_combo.setAccessibleName(_("Devices in reach"))
        reach_row.addWidget(self.reach_combo, 1)
        pair_layout.addLayout(reach_row)

        type_row = QHBoxLayout()
        type_row.addWidget(QLabel(_("The other device's code")))
        self.code_edit = QLineEdit()
        self.code_edit.setAccessibleName(_("The other device's code"))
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
        self.paired_list.setAccessibleName(_("Paired devices"))
        self.paired_list.setMaximumHeight(68)  # a few devices; the buttons stay in view
        box_layout = QVBoxLayout(self.paired_box)
        box_layout.addWidget(
            label(
                _("Paired devices sync by themselves when in reach; choose one to sync now."),
                wrap=True,
            )
        )
        box_layout.addWidget(self.paired_list)
        self.guessable_label = label(
            _(
                "Pair again with the devices marked so: an older version paired them with a key "
                "that someone on the network could have worked out."
            ),
            "secondary",
            wrap=True,
        )
        box_layout.addWidget(self.guessable_label)
        self.paired_list.itemDoubleClicked.connect(lambda _item: self._sync_chosen())
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.sync_button = QPushButton(_("Sync now"))
        self.sync_button.clicked.connect(self._sync_chosen)
        buttons.addWidget(self.sync_button)
        forget = QPushButton(_("Forget"))
        forget.clicked.connect(self._forget)
        buttons.addWidget(forget)
        box_layout.addLayout(buttons)
        outer.addWidget(self.paired_box)

        self.message = label("", "secondary", wrap=True)  # why a round failed, how joining went
        self.message.hide()
        outer.addWidget(self.message)
        outer.addStretch(1)  # spare height stays below, not inside the boxes

        # Bound methods, not lambdas: Qt drops them with the panel.
        wifi.reachChanged.connect(self._changed)
        wifi.pairedWith.connect(self._paired)
        wifi.codeChanged.connect(self._changed)
        wifi.roundFailed.connect(self._say)
        wifi.notice.connect(self._say)
        wifi.roundDone.connect(self._synced)

    # --- behaviour ------------------------------------------------------

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self.switch.setChecked(self.wifi.enabled())
        self.refresh()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt API
        if not event.spontaneous():  # minimising keeps the code: it may be being typed
            self.wifi.disarm_pairing()
        super().hideEvent(event)

    def refresh(self) -> None:
        self.code_label.setText(self._format_code(self.wifi.current_code()))
        address = self.wifi.address()
        self.address_label.setText(
            _("A device that does not list this computer can type its address: {address}").format(
                address=address
            )
            if address
            else ""
        )
        self.address_label.setVisible(bool(address))
        peers = paired_peers()
        chosen = self.reach_combo.currentData()
        self.reach_combo.clear()
        for device, reach in sorted(self.wifi.reach.items(), key=lambda item: item[1].name):
            self.reach_combo.addItem(reach.name or device[:8], device)
        self.reach_combo.setCurrentIndex(max(0, self.reach_combo.findData(chosen)))
        self.pair_button.setEnabled(bool(self.reach_combo.count()))
        self.paired_list.clear()
        for device, peer in sorted(peers.items(), key=lambda item: item[1].name.lower()):
            reach = self.wifi.reach.get(device)
            state = _("in reach") if reach is not None and reach.joined else _("not in reach")
            if peer.guessable:
                state += " · " + _("pair again")
            item = QListWidgetItem(f"{peer.name or device[:8]} · {state}")
            item.setData(Qt.ItemDataRole.UserRole, device)
            self.paired_list.addItem(item)
        self.guessable_label.setVisible(any(peer.guessable for peer in peers.values()))
        self.sync_button.setEnabled(bool(peers))

    def _new_code(self) -> None:
        self.code_label.setText(self._format_code(self.wifi.arm_pairing()))

    def _changed(self, *_args) -> None:
        if self.isVisible():  # refresh() shows the code, which must stay off while hidden
            self.refresh()

    def _paired(self, _peer: str) -> None:
        self.message.hide()
        self._changed()

    def _say(self, message: str) -> None:
        self.message.setText(message)
        self.message.show()

    def _synced(self, _results: list) -> None:
        self.message.hide()

    def _toggled(self, on: bool) -> None:
        self.wifi.set_enabled(on)

    def _pair(self) -> None:
        device = self.reach_combo.currentData()
        code = self.code_edit.text().strip()
        if device and len(code) == 9 and code.isdigit():
            self.wifi.pair_with_reachable(device, code)

    def _chosen(self) -> str | None:
        item = self.paired_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _sync_chosen(self) -> None:
        device = self._chosen()
        if device:
            self.wifi.round(only=device)

    def _forget(self) -> None:
        device = self._chosen()
        if device:
            forget_peer(device)
        self.refresh()

    @staticmethod
    def _format_code(code: str) -> str:
        return " ".join(code[i : i + 3] for i in (0, 3, 6))


class WifiSyncDialog(QDialog):
    """Tools ▸ Sync over Wi-Fi: the panel in a window of its own."""

    def __init__(self, window, wifi: WifiSync):
        super().__init__(window)
        self.setWindowTitle(_("Sync over Wi-Fi"))
        self.setMinimumWidth(520)
        outer = QVBoxLayout(self)
        if not PSK_AVAILABLE:
            outer.addWidget(QLabel(_("Wi-Fi sync needs Python 3.13 or newer on this machine.")))
            close = QPushButton(_("Close"))
            close.clicked.connect(self.reject)
            outer.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
            return
        self.panel = WifiSyncPanel(wifi)
        outer.addWidget(self.panel)
