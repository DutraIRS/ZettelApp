"""Alarms: the system's notifications or the tray icon's."""

from __future__ import annotations

from PySide6.QtWidgets import QSystemTrayIcon

from zettelapp import APP_NAME, platforms
from zettelapp.core.textutil import strip_markdown
from zettelapp.i18n import _
from zettelapp.paths import resource_path


class AlarmsMixin:
    """Alarms: the system's notifications or the tray icon's. A part of MainWindow."""

    def alarms_changed(self) -> None:
        self.list.refresh()
        self.check_alarms()

    def check_alarms(self) -> None:
        """Pop up a notification for every alarm note whose time has come."""
        if self.vault is None:
            return
        due = self.vault.due_alarms()
        for note in due:
            self.vault.mark_alarm_fired(note.id)
            self._notify_alarm(note)
        if due:
            self.list.refresh()

    def _notify_alarm(self, note) -> None:
        title = note.title or _("Untitled")
        self.info.show_message(_("Alarm: {title}").format(title=title))
        icon = resource_path("icon-256.png")
        alarm = platforms.Alarm(
            note_id=note.id,
            title=title,
            body=strip_markdown(note.body)[:140] or _("Time for this note."),
            open=_("Open note"),
            dismiss=_("Dismiss"),
            caption=f"{APP_NAME} · {_('Alarm')}",
            icon=icon if icon.exists() else None,
        )
        notifier = self._alarm_notifier()
        if notifier is None or not notifier.notify(alarm, lambda: self._tray_message(alarm)):
            self._tray_message(alarm)

    def _tray_message(self, alarm: platforms.Alarm) -> None:
        """The tray icon's balloon, where the system's own notifications can't be shown."""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        if self._tray is None:
            self._tray = QSystemTrayIcon(self.windowIcon(), self)
            self._tray.messageClicked.connect(self._open_alarm_note)
            self._tray.show()
        self._tray_note = alarm.note_id
        self._tray.showMessage(
            alarm.title, alarm.body, QSystemTrayIcon.MessageIcon.Information, 15000
        )

    def _alarm_notifier(self) -> platforms.AlarmNotifier | None:
        if self._notifier is None:
            self._notifier = platforms.current().alarm_notifier(self._open_alarm_note, self)
        return self._notifier

    def _open_alarm_note(self, note_id: str | None = None) -> None:
        note_id = note_id or self._tray_note
        if note_id and self.vault is not None:
            self.bring_forward()
            self.open_note(note_id)
