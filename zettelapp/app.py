"""Application entry point."""

from __future__ import annotations

import getpass
import hashlib
import importlib
import json
import logging
import os
import pkgutil
import shutil
import sys
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

from zettelapp import APP_NAME, DESKTOP_ID, ORG_NAME, __version__, i18n, settings, winintegration
from zettelapp.core.security import parse_app_url
from zettelapp.i18n import _
from zettelapp.paths import ensure_dir, logs_dir, make_private_dirs, resource_path, runtime_dir
from zettelapp.ui import theme

log = logging.getLogger("zettelapp")
MAX_MESSAGE = 4096
UPDATE_CHECK_DELAY_MS = 4000


def configure_logging() -> None:
    make_private_dirs()
    try:
        log_file = ensure_dir(logs_dir()) / "zettelapp.log"
        if os.name == "posix":  # created for this user only, rotated copies included
            log_file.touch(mode=0o600, exist_ok=True)
            for old in (log_file, *log_file.parent.glob("zettelapp.log.*")):
                old.chmod(0o600)
        handler = RotatingFileHandler(log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    except OSError:
        handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)


def _server_name() -> str:
    """Per-user pipe name, so two Windows accounts never talk to each other. On Linux the
    socket goes in the user's private runtime folder rather than the shared /tmp, where another
    account could take the name first."""
    name = f"{APP_NAME}-{hashlib.sha256(getpass.getuser().encode('utf-8')).hexdigest()[:16]}"
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if sys.platform.startswith("linux") and runtime and os.path.isdir(runtime):
        folder = runtime_dir()
        try:
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            return str(folder / name)
        except OSError:
            pass
    return name


def _message_from_args(args: list[str]) -> dict:
    message: dict = {"activate": True}
    for arg in args[1:]:
        note_id = parse_app_url(arg)
        if note_id:
            message = {"open": note_id}
            break
    # Wayland: only the launcher's token lets the running window come to the front (GNOME
    # otherwise leaves it behind), so it travels with the message.
    token = os.environ.get("XDG_ACTIVATION_TOKEN", "")
    if token and len(token) <= 512 and token.isprintable():
        message["activation_token"] = token
    return message


def _send_to_running_instance(message: dict) -> bool:
    socket = QLocalSocket()
    socket.connectToServer(_server_name())
    if not socket.waitForConnected(400):
        return False
    winintegration.allow_foreground_switch()
    socket.write(QByteArray(json.dumps(message).encode("utf-8")))
    socket.flush()
    socket.waitForBytesWritten(1000)
    socket.disconnectFromServer()
    return True


def _listen(window) -> QLocalServer:
    server = QLocalServer(window)
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)  # current user only
    if not server.listen(_server_name()):
        QLocalServer.removeServer(_server_name())  # stale pipe from a crashed instance
        server.listen(_server_name())

    def on_connection() -> None:
        socket = server.nextPendingConnection()
        if socket is None:
            return

        def read() -> None:
            data = bytes(socket.readAll())[:MAX_MESSAGE]
            try:
                message = json.loads(data.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return
            if isinstance(message, dict):
                window.handle_message(message)

        socket.readyRead.connect(read)
        socket.disconnected.connect(socket.deleteLater)

    server.newConnection.connect(on_connection)
    return server


def _install_excepthook() -> None:
    def hook(exc_type, exc, tb) -> None:
        log.error("Unhandled error", exc_info=(exc_type, exc, tb))
        if QApplication.instance() is None:
            return
        box = QMessageBox(
            QMessageBox.Icon.Critical,
            APP_NAME,
            _(
                "Something went wrong. Your notes are saved automatically, so nothing should be lost."
            )
            + f"\n\n{exc_type.__name__}: {exc}",
        )
        box.setDetailedText("".join(traceback.format_exception(exc_type, exc, tb)))
        box.setInformativeText(
            _("Details were written to the log in {folder}.").format(folder=logs_dir())
        )
        box.exec()

    sys.excepthook = hook


def _self_test(argv: list[str]) -> int:
    """Check that a packaged build is complete: import every module and build the window offscreen."""
    import zettelapp

    for module in pkgutil.walk_packages(zettelapp.__path__, "zettelapp."):
        importlib.import_module(module.name)
    for module in ("onnxruntime", "tokenizers"):  # imported only when semantic search runs
        importlib.import_module(module)
    app = QApplication([argv[0], "-platform", "offscreen"])
    theme.apply_theme(app, "light")
    from zettelapp.ui.main_window import MainWindow

    window = MainWindow()
    window.close()
    print(f"{APP_NAME} {__version__} self-test OK")
    return 0


def _vault_folders() -> list[Path]:
    """Every vault the app knows about: the last opened, the recent ones, and the default."""
    from zettelapp.core.storage import Vault
    from zettelapp.paths import default_vault_dir

    candidates = [settings.get(settings.LAST_VAULT), *settings.get_list(settings.RECENT_VAULTS)]
    candidates.append(str(default_vault_dir()))
    folders: list[Path] = []
    for raw in candidates:
        if not raw:
            continue
        folder = Path(raw)
        if folder not in folders and Vault.is_vault(folder):
            folders.append(folder)
    return folders


def _delete_vault(folder: Path) -> None:
    """Delete only what ZettelApp created in a vault folder: its database and the images it
    stored (recognised by their content-hash names), then the folders if they are empty."""
    from zettelapp.core.security import is_valid_asset_name
    from zettelapp.core.storage import Vault

    assets = folder / Vault.ASSETS_DIR
    doomed = [folder / f"{Vault.DB_NAME}{suffix}" for suffix in ("", "-journal", "-wal", "-shm")]
    try:
        doomed += [
            p
            for p in assets.iterdir()
            if p.is_file() and is_valid_asset_name(p.name.removesuffix(".tmp"))
        ]
    except OSError:
        pass  # no assets folder
    for path in doomed:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            log.warning("Could not delete %s", path)
    for empty in (assets, folder):  # kept when the user has other files in them
        try:
            empty.rmdir()
        except OSError:
            pass


def remove_user_data() -> int:
    """Run by the uninstaller when the user ticks "Also delete my ZettelApp settings and data":
    removes settings, saved API keys, logs, cache, automatic backups, the semantic search
    model and index, and the notes of every vault the app has used (its database and images; other files in those folders are kept)."""
    from zettelapp.core import secrets
    from zettelapp.paths import local_data_dir

    vaults = _vault_folders()
    store = settings.store()
    store.clear()
    store.sync()
    secrets.delete_all()
    shutil.rmtree(local_data_dir(), ignore_errors=True)
    for folder in vaults:
        _delete_vault(folder)
    return 0


def _option(argv: list[str], name: str) -> str | None:
    if name in argv:
        index = argv.index(name)
        if index + 1 < len(argv):
            return argv[index + 1]
    return None


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    if "--self-test" in argv:
        return _self_test(argv)
    if "--remove-user-data" in argv:  # no window, no log file: the uninstaller is waiting
        return remove_user_data()
    vault_arg = _option(argv, "--vault")
    winintegration.set_app_user_model_id()
    configure_logging()
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    with theme.kde_file_dialogs():
        app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(ORG_NAME)
    app.setApplicationVersion(__version__)
    if sys.platform.startswith("linux"):
        # The Wayland app id and X11's _GTK_APPLICATION_ID: desktops find the window's desktop
        # entry (name, icon, taskbar grouping) by it. WM_CLASS stays "ZettelApp".
        app.setDesktopFileName(DESKTOP_ID)
    icon_file = resource_path("icon-256.png")
    if not icon_file.exists():  # the Windows build keeps the multi-resolution .ico
        icon_file = resource_path("icon.ico")
    if icon_file.exists():
        app.setWindowIcon(QIcon(str(icon_file)))

    message = _message_from_args(argv)
    if _send_to_running_instance(message):
        return 0

    _install_excepthook()
    i18n.install(app, settings.get(settings.UI_LANGUAGE))
    theme.apply_theme(app, settings.get(settings.THEME), colours=settings.theme_colours())

    from zettelapp.ui import focus_ring
    from zettelapp.ui.main_window import MainWindow

    focus_ring.install(app)
    window = MainWindow()
    server = _listen(window)
    window.show()
    if vault_arg and os.path.isdir(vault_arg):
        window.open_vault(vault_arg)
    else:
        window.open_default_vault()
    if "open" in message:
        window.handle_message(message)
    # Look for a newer version once start-up has settled; it never interrupts anything.
    QTimer.singleShot(UPDATE_CHECK_DELAY_MS, window.check_for_updates)
    QTimer.singleShot(UPDATE_CHECK_DELAY_MS, window.set_up_semantic_search)

    def follow_system_theme() -> None:
        if settings.get(settings.THEME) == "system":
            window.settings_changed()

    # Qt and (on GNOME) the settings portal both announce a switch, the portal twice: one
    # re-theme for them all.
    theme_switch = QTimer(window, singleShot=True, interval=150, timeout=follow_system_theme)
    try:
        app.styleHints().colorSchemeChanged.connect(lambda *_args: theme_switch.start())
    except AttributeError:  # pragma: no cover - Qt < 6.5
        pass
    theme.watch_gnome_dark_style(theme_switch.start, window)

    def follow_desktop_accent() -> None:
        if theme.desktop_accent_changed():  # never for the app's own re-theme
            window.settings_changed()

    accent_switch = QTimer(window, singleShot=True, interval=150, timeout=follow_desktop_accent)
    theme.watch_desktop_accent(accent_switch.start, window)
    window.desktopThemeChanged.connect(accent_switch.start)
    log.info("%s %s started", APP_NAME, __version__)
    code = app.exec()
    server.close()
    return code
