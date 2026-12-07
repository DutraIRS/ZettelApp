"""Alarms: a note can remind the user of it at a chosen time."""

from __future__ import annotations

from datetime import UTC, datetime

from zettelapp.core.models import Note, utc_now
from zettelapp.core.vault.base import VaultBase


def _clean_alarm(value: str | None) -> str:
    """An alarm as a timezone-aware UTC ISO string, or "" when it isn't a valid time."""
    if not value:
        return ""
    try:
        when = datetime.fromisoformat(str(value))
    except ValueError:
        return ""
    if when.tzinfo is None:
        when = when.astimezone()  # naive times are the machine's local time
    return when.astimezone(UTC).isoformat(timespec="seconds")


class AlarmsMixin(VaultBase):
    """The notes whose alarm is due, and marking an alarm as announced."""

    def due_alarms(self, now: str | None = None) -> list[Note]:
        """Live notes whose alarm time has come and that haven't been announced yet."""
        rows = self.conn.execute(
            "SELECT id, alarm FROM notes WHERE deleted = 0 AND alarm != '' AND alarm_fired = 0 "
            "ORDER BY alarm"
        ).fetchall()
        limit = _clean_alarm(now) or utc_now()
        # Stored alarms are all UTC in one ISO format (see _clean_alarm), so they compare as
        # text; one edited by hand into another format is cleaned (or skipped), never a crash.
        due = [r["id"] for r in rows if "" < _clean_alarm(r["alarm"]) <= limit]
        return [n for note_id in due if (n := self.get_note(note_id))]

    def pending_alarms(self) -> list[Note]:
        """Live notes with an alarm not announced yet, soonest first (past ones too)."""
        rows = self.conn.execute(
            "SELECT id, alarm FROM notes WHERE deleted = 0 AND alarm != '' AND alarm_fired = 0"
        ).fetchall()
        timed = sorted((_clean_alarm(r["alarm"]), r["id"]) for r in rows)
        return [n for when, note_id in timed if when and (n := self.get_note(note_id))]

    def mark_alarm_fired(self, note_id: str) -> None:
        with self.transaction():
            self.conn.execute("UPDATE notes SET alarm_fired = 1 WHERE id = ?", (note_id,))

    def pending_alarm_count(self) -> int:
        row = self.conn.execute(
            "SELECT COUNT(*) AS n FROM notes WHERE deleted = 0 AND alarm != '' AND alarm_fired = 0"
        ).fetchone()
        return int(row["n"])
