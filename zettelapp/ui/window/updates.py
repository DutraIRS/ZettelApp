"""The update check and its notice."""

from __future__ import annotations

from zettelapp import platforms, settings
from zettelapp.core.updates import available_update
from zettelapp.ui.update_notice import UpdateNotice
from zettelapp.ui.workers import run_task


class UpdatesMixin:
    """The update check and its notice. A part of MainWindow."""

    def check_for_updates(self) -> None:
        """Quietly ask the website for the latest version; failures never show anything.
        The Microsoft Store build doesn't ask: the Store updates it."""
        if settings.get(settings.UPDATE_CHECK) and not platforms.current().packaged():
            run_task(
                available_update, on_done=self._show_update_notice, on_error=lambda *_unused: None
            )

    def _show_update_notice(self, version: str | None) -> None:
        if (
            not version
            or version == settings.get(settings.UPDATE_NOTIFIED)
            or not settings.get(settings.UPDATE_CHECK)
        ):
            return
        settings.put(settings.UPDATE_NOTIFIED, version)  # each version is announced once
        self.update_notice = UpdateNotice(self, version)
        self.update_notice.show()
