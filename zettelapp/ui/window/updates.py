"""The update check and its notice."""

from __future__ import annotations

from zettelapp import platforms, settings
from zettelapp.core.updates import Release, available_update
from zettelapp.ui.update_notice import UpdateNotice
from zettelapp.ui.workers import run_task


class UpdatesMixin:
    """The update check and its notice. A part of MainWindow."""

    def check_for_updates(self) -> None:
        """Quietly ask the website for the latest version this copy can get (on Windows, the
        Microsoft Store's); failures never show anything. The Microsoft Store build doesn't
        ask: the Store updates it."""
        platform = platforms.current()
        if settings.get(settings.UPDATE_CHECK) and not platform.packaged():
            run_task(
                available_update,
                platform.release_key(),
                on_done=self._show_update_notice,
                on_error=lambda *_unused: None,
            )

    def _show_update_notice(self, release: Release | None) -> None:
        if (
            not release
            or release.version == settings.get(settings.UPDATE_NOTIFIED)
            or not settings.get(settings.UPDATE_CHECK)
        ):
            return
        settings.put(settings.UPDATE_NOTIFIED, release.version)  # each version is announced once
        self.update_notice = UpdateNotice(self, release)
        self.update_notice.show()
