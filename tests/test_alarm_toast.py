"""Alarms on Windows: a toast whose click opens the note through its zettelapp:// link."""

import base64
import sys
from types import SimpleNamespace

import pytest

from zettelapp.platforms import Alarm, windows


def alarm(title="t", body="b", note_id="20260101000000", icon=None) -> Alarm:
    return Alarm(
        note_id=note_id,
        title=title,
        body=body,
        open="Open note",
        dismiss="Dismiss",
        caption="ZettelApp · Alarm",
        icon=icon,
    )


def test_the_toast_opens_the_note_link_and_escapes_text(tmp_path):
    icon = tmp_path / "icon-256.png"
    xml = windows.toast_xml(alarm('Tom & "Jerry" <1>', "a < b", "1", icon))
    assert 'activationType="protocol"' in xml and 'launch="zettelapp://note/1"' in xml
    assert 'scenario="reminder"' in xml  # stays on screen until clicked or dismissed
    assert 'Tom &amp; "Jerry" &lt;1&gt;' in xml and "a &lt; b" in xml
    assert 'content="Open note" activationType="protocol" arguments="zettelapp://note/1"' in xml
    assert 'content="Dismiss" activationType="system" arguments="dismiss"' in xml
    assert 'placement="attribution">ZettelApp · Alarm<' in xml
    assert f'placement="appLogoOverride" hint-crop="none" src="{icon.as_uri()}"' in xml
    assert "appLogoOverride" not in windows.toast_xml(alarm())


def test_no_toast_without_an_app_id_or_registered_links(monkeypatch):
    started = []
    monkeypatch.setattr(windows.subprocess, "Popen", lambda *a, **k: started.append(a))
    monkeypatch.setattr(windows, "_toast_app_id", lambda: None)
    monkeypatch.setattr(windows, "_links_open_the_app", lambda: True)
    assert not windows.show_toast(alarm())
    monkeypatch.setattr(windows, "_toast_app_id", lambda: "ZettelApp.Desktop")
    monkeypatch.setattr(windows, "_links_open_the_app", lambda: False)
    assert not windows.show_toast(alarm())
    assert started == []  # the caller shows the tray balloon instead


def test_the_toast_is_sent_by_windows_powershell(monkeypatch):
    monkeypatch.setattr(windows, "_toast_app_id", lambda: "ZettelApp.Desktop")
    monkeypatch.setattr(windows, "_links_open_the_app", lambda: True)
    monkeypatch.setenv("SystemRoot", r"C:\Windows")
    started = []
    monkeypatch.setattr(windows.subprocess, "Popen", lambda args, **k: started.append(args))
    assert windows.Windows().alarm_notifier(print).notify(alarm("It's time", "Body"), print)
    (args,) = started
    # Path joins with "/" off Windows (this test also runs on Linux): ignore the separator style
    assert (
        args[0]
        .lower()
        .replace("/", "\\")
        .endswith(r"system32\windowspowershell\v1.0\powershell.exe")
    )
    script = base64.b64decode(args[-1]).decode("utf-16-le")
    assert script == windows.toast_script(
        windows.toast_xml(alarm("It's time", "Body")), "ZettelApp.Desktop"
    )


# PowerShell ends a single-quoted string at any of these, not only the ASCII apostrophe
QUOTES = "'‘’‚‛"


def _decoded_strings(script: str) -> list[str]:
    import re

    return [
        base64.b64decode(data).decode("utf-8")
        for data in re.findall(r"FromBase64String\('([A-Za-z0-9+/=]*)'\)", script)
    ]


def test_note_text_never_reaches_the_toast_script_as_code():
    title = "Meeting’+(Start-Process notepad)+’ " + QUOTES
    xml = windows.toast_xml(alarm(title, "Don’t " + QUOTES, "1"))
    script = windows.toast_script(xml, "App‘Id")
    assert not any(q in script for q in QUOTES[1:])  # no typographic quote at all
    assert "Start-Process" not in script and "Meeting" not in script
    # the only single quotes are the script's own, around fixed words and base64 data
    assert _decoded_strings(script) == [xml, "App‘Id"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows PowerShell")
def test_powershell_reads_the_data_back_unchanged(tmp_path):
    import subprocess

    marker = tmp_path / "ran"
    value = f"x’+(New-Item '{marker}')+’ " + QUOTES + " Don’t"
    script = windows.toast_script(value, "id")
    # run only the decoding: print what LoadXml would have been given
    decode = script.split("$xml.LoadXml(", 1)[1].split(");$toast", 1)[0]
    out = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-EncodedCommand",
            base64.b64encode(
                f"[Console]::OutputEncoding = [Text.Encoding]::UTF8; {decode}".encode("utf-16-le")
            ).decode("ascii"),
        ],
        capture_output=True,
        timeout=60,
    )
    assert out.returncode == 0, out.stderr
    assert out.stdout.decode("utf-8").strip() == value
    assert not marker.exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows API")
def test_an_ordinary_process_has_no_package_family():
    assert windows._package_family_name() is None


def test_the_alarm_uses_the_toast_before_the_balloon(monkeypatch, tmp_path):
    monkeypatch.setenv("ZETTELAPP_SETTINGS_FILE", str(tmp_path / "settings.ini"))
    from PySide6.QtWidgets import QApplication

    from zettelapp import platforms
    from zettelapp.ui.main_window import MainWindow

    QApplication.instance() or QApplication(["test"])
    shown = []
    monkeypatch.setattr(windows, "show_toast", lambda a: shown.append(a) or True)
    # Windows answers how long a message stays; elsewhere there is no ctypes.windll to ask.
    monkeypatch.setattr(windows.Windows, "message_seconds", lambda self: 0.0)
    from zettelapp import i18n

    monkeypatch.setattr(i18n, "_language", "en")
    w = MainWindow()
    try:
        monkeypatch.setattr(platforms, "_current", windows.Windows())
        w._notify_alarm(SimpleNamespace(id="20260101000000", title="Title", body="**Body**"))
        (shown_alarm,) = shown
        assert shown_alarm == alarm("Title", "Body", "20260101000000", shown_alarm.icon)
        assert shown_alarm.icon is not None and shown_alarm.icon.name == "icon-256.png"
        assert w._tray is None  # no balloon
    finally:
        w.close()
        w.deleteLater()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows registry")
def test_registering_links_also_lets_the_portable_copy_show_toasts(monkeypatch):
    import winreg

    monkeypatch.setattr(windows, "PROTOCOL_KEY", r"Software\Classes\zettelapp-test-proto")
    monkeypatch.setattr(windows, "APP_ID_KEY", r"Software\Classes\AppUserModelId\ZA.Test")
    monkeypatch.setattr(windows, "is_packaged", lambda: False)
    monkeypatch.setenv("APPDATA", "C:\nowhere")  # no Start menu shortcut
    monkeypatch.setenv("PROGRAMDATA", "C:\nowhere")
    assert windows._toast_app_id() is None
    windows.Windows().register_links()
    try:
        assert windows._toast_app_id() == "ZettelApp.Desktop"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, windows.APP_ID_KEY) as key:
            assert winreg.QueryValueEx(key, "DisplayName")[0] == "ZettelApp"
            assert winreg.QueryValueEx(key, "IconUri")[0].endswith("icon-256.png")
    finally:
        windows.Windows().unregister_links()
    assert windows._toast_app_id() is None
