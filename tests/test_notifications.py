"""Alarm notifications through the desktop's notification service (Linux)."""

# ruff: noqa: F811  (the `window` fixture is imported, then used as a test argument)

import json
import os
from pathlib import Path

import pytest

from zettelapp import platforms
from zettelapp.platforms.linux import Linux

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

pytest.importorskip("PySide6.QtWidgets")

from tests.test_ui_smoke import window  # noqa: E402, F401


def _alarm(title="t", body="b", note_id="k", icon=None) -> platforms.Alarm:
    return platforms.Alarm(
        note_id=note_id,
        title=title,
        body=body,
        open="Open note",
        dismiss="Dismiss",
        caption="ZettelApp · Alarm",
        icon=icon,
    )


def test_notifier_sends_a_typed_gdbus_call(monkeypatch):
    from zettelapp.ui.notifications import DesktopNotifier

    started = []
    monkeypatch.setattr(
        "zettelapp.ui.notifications.QProcess.start", lambda self: started.append(self.arguments())
    )
    monkeypatch.setattr(DesktopNotifier, "_listen", lambda self: None)
    notifier = DesktopNotifier(lambda key: None)
    notifier.gdbus = "/usr/bin/gdbus"
    notifier._server = "Xfce Notify Daemon"  # draws "default" as the Open note button
    body = 'line\nbreak <a href="https://x">&</a>'
    icon = Path("/usr/share/icons/zettelapp.png")
    assert notifier.notify(_alarm('Say "hi"', body, "20260101120000", icon), lambda: None)
    args = started[0]
    assert args[args.index("--method") + 1] == "org.freedesktop.Notifications.Notify"
    # GVariant text: strings quoted and escaped, the id a plain 0 typed by gdbus as uint32.
    assert args[-8:] == [
        '"ZettelApp"',
        "0",
        json.dumps(str(icon)),
        '"Say \\"hi\\""',
        '"line\\nbreak &lt;a href=\\"https://x\\"&gt;&amp;&lt;/a&gt;"',  # markup escaped
        '["default", "Open note"]',
        '{"desktop-entry": <"io.github.dutrairs.zettelapp">}',
        "15000",
    ]


def test_plasma_and_gnome_get_an_open_note_button(monkeypatch):
    """Plasma and GNOME Shell make the "default" action the click on the notification and draw
    no button for it: Open note is also sent under its own key, which they show as a button,
    and either one opens the note."""
    from zettelapp.ui.notifications import DesktopNotifier

    started = []
    monkeypatch.setattr(
        "zettelapp.ui.notifications.QProcess.start", lambda self: started.append(self.arguments())
    )
    monkeypatch.setattr(DesktopNotifier, "_listen", lambda self: None)
    clicked = []
    notifier = DesktopNotifier(clicked.append)
    notifier.gdbus = "/usr/bin/gdbus"
    for server in ("Plasma", "gnome-shell", ""):
        notifier._server = server
        assert notifier.actions("Open note") == ["default", "Open note", "open", "Open note"]
    assert notifier.notify(_alarm(), lambda: None)
    assert '["default", "Open note", "open", "Open note"]' in started[0]
    notifier._keys[7] = "20260101120000"
    notifier._invoked(7, "open")  # the button
    notifier._keys[8] = "20260101120001"
    notifier._invoked(8, "other")  # an action that isn't ours
    assert clicked == ["20260101120000"]


def test_notifier_without_gdbus_declines():
    from zettelapp.ui.notifications import DesktopNotifier

    notifier = DesktopNotifier(lambda key: None)
    notifier.gdbus = None
    assert not notifier.notify(_alarm(), lambda: None)


def test_clicking_a_notification_calls_back_once():
    from zettelapp.ui.notifications import DesktopNotifier

    clicked = []
    notifier = DesktopNotifier(clicked.append)
    notifier._keys[5] = "20260101120000"
    notifier._invoked(9, "default")  # another app's notification
    notifier._invoked(5, "default")
    notifier._invoked(5, "default")
    assert clicked == ["20260101120000"]
    notifier._keys[6] = "x"
    notifier._closed(6, 1)
    notifier._invoked(6, "default")
    assert clicked == ["20260101120000"]


def test_the_click_passes_its_activation_token_on(monkeypatch):
    """GNOME and KWin bring a window forward only with the click's activation token, which
    the desktop sends just before ActionInvoked."""
    from zettelapp.ui import notifications
    from zettelapp.ui.notifications import DesktopNotifier

    monkeypatch.setattr(notifications.sys, "platform", "linux")
    monkeypatch.delenv("XDG_ACTIVATION_TOKEN", raising=False)
    seen = []
    notifier = DesktopNotifier(lambda key: seen.append(os.environ.get("XDG_ACTIVATION_TOKEN")))
    notifier._keys[5] = "20260101120000"
    notifier._token(9, "not-ours")  # another app's notification
    notifier._token(5, "kwin-token-1")
    notifier._invoked(5, "default")
    assert seen == ["kwin-token-1"]
    assert notifier._tokens == {}
    notifier._keys[6] = "x"
    notifier._token(6, "bad\ntoken")  # not printable: not handed to Qt
    monkeypatch.delenv("XDG_ACTIVATION_TOKEN")
    notifier._invoked(6, "default")
    assert seen == ["kwin-token-1", None]


def test_alarm_uses_the_notification_service_on_linux(window, monkeypatch):
    monkeypatch.setattr(platforms, "_current", Linux())
    note = window.vault.create_note("Call Ana", "about the **project**")
    other = window.vault.create_note("Other")
    notifier = window._alarm_notifier()
    sent = []

    def notify(alarm, on_error):
        sent.append((alarm.title, alarm.body, alarm.note_id))
        return True

    monkeypatch.setattr(notifier, "notify", notify)
    window._notify_alarm(note)
    assert sent == [("Call Ana", "about the project", note.id)]
    window.open_note(other.id)
    notifier._keys[7] = note.id
    notifier._invoked(7, "default")
    assert window.current_note_id() == note.id


def test_alarm_falls_back_to_the_tray_without_gdbus(window, monkeypatch):
    monkeypatch.setattr(platforms, "_current", Linux())
    note = window.vault.create_note("Tray", "")
    window._alarm_notifier().gdbus = None
    shown = []
    monkeypatch.setattr(window, "_tray_message", lambda *args: shown.append(args))
    window._notify_alarm(note)
    assert shown and shown[0][0].note_id == note.id


def test_ask_page_says_when_keys_are_memory_only(window, monkeypatch):
    from zettelapp.core import apikeys, secrets

    monkeypatch.setattr(apikeys, "has_key", lambda _provider: False)  # no keyring lookups
    monkeypatch.setattr(secrets, "secrets_available", lambda: False)
    window.ask.refresh()
    assert "No system keyring" in window.ask.privacy.text()
    assert "kept in the system keyring" not in window.ask.privacy.text()
    monkeypatch.setattr(secrets, "secrets_available", lambda: True)
    window.ask.refresh()
    assert "kept in the system keyring" in window.ask.privacy.text()


def test_ask_page_survives_a_failing_keyring(window, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from zettelapp.core import apikeys

    def fail(*_args):
        raise OSError("Could not read from the system keyring. (Timeout was reached)")

    monkeypatch.setattr(apikeys, "has_key", fail)
    monkeypatch.setattr(apikeys, "active_secret", fail)
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: shown.append(args[2]))
    window.ask.refresh()
    assert "no API key" in window.ask.provider_label.text()
    window.ask.question.setPlainText("Why?")
    window.ask.ask()
    assert shown and "Timeout" in shown[0]
