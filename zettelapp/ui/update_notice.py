"""The update notice: a small card in the lower-right corner of the main window.

It never takes focus or blocks anything, appears at most once per new version, and can
be closed or silenced for good ("Don't check for updates").
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
)

from zettelapp import platforms, settings
from zettelapp.core.updates import Release
from zettelapp.i18n import _
from zettelapp.ui import icons, theme
from zettelapp.ui.widgets import (
    accent_button,
    announce,
    decorative,
    label,
    link_button,
    tool_button,
)

MARGIN = 16


def download_url(version: str | None = None) -> str:
    """Where to get *version* (the latest when None) for this copy: a store, a package or the
    website, as the platform knows (Platform.download_url)."""
    return platforms.current().download_url(version)


class UpdateNotice(QFrame):
    def __init__(self, window: QMainWindow, release: Release):
        super().__init__(window)
        self.window = window
        self.version = version = release.version
        self.setObjectName("Toast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName(_("ZettelApp {version} is available").format(version=version))
        self.setAccessibleDescription(release.summary)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 70))
        self.setGraphicsEffect(shadow)

        row = QHBoxLayout(self)
        row.setContentsMargins(14, 12, 6, 12)
        row.setSpacing(12)
        glyph = decorative(QLabel())
        glyph.setPixmap(icons.icon("sync", theme.current().accent, 20).pixmap(20, 20))
        row.addWidget(glyph, 0, Qt.AlignmentFlag.AlignTop)
        text = QVBoxLayout()
        text.setSpacing(4)
        text.addWidget(label(_("Update available"), "section"))
        text.addWidget(
            label(
                _("ZettelApp {version} is ready to download.").format(version=version), "secondary"
            )
        )
        if release.summary:
            changes = label(release.summary, "caption", wrap=True)
            changes.setTextFormat(Qt.TextFormat.PlainText)  # it comes from the website
            text.addWidget(changes)
        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        buttons.addWidget(accent_button(_("Download"), self._download))
        buttons.addWidget(link_button(_("Don't check for updates"), self._silence))
        buttons.addStretch(1)
        text.addSpacing(4)
        text.addLayout(buttons)
        row.addLayout(text, 1)
        close = tool_button("cancel", _("Close"), self.close)
        row.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        for button in self.findChildren(QAbstractButton):
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # clicking never steals focus
        self.ensurePolished()  # the style's fonts, before anything is measured
        margins = row.contentsMargins()
        around = margins.left() + margins.right() + 2 * row.spacing() + 2 * self.frameWidth()
        around += glyph.sizeHint().width() + close.sizeHint().width()
        width = max(360, buttons.sizeHint().width() + around)  # some languages' are longer
        self.setFixedWidth(width)
        self.setFixedHeight(self.layout().totalHeightForWidth(width))
        announce(self, ". ".join(filter(None, (self.accessibleName(), release.summary))))
        window.installEventFilter(self)
        self.reposition()

    def reposition(self) -> None:
        bar = self.window.statusBar()
        bottom = self.window.height() - (bar.height() if bar.isVisible() else 0)
        self.move(self.window.width() - self.width() - MARGIN, bottom - self.height() - MARGIN)
        self.raise_()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.window and event.type() == QEvent.Type.Resize:
            self.reposition()
        return False

    def _download(self) -> None:
        QDesktopServices.openUrl(QUrl(download_url(self.version)))
        self.close()

    def _silence(self) -> None:
        settings.put(settings.UPDATE_CHECK, False)
        self.window.statusBar().showMessage(
            _("ZettelApp won't check for updates. Turn it back on in Tools ▸ Options ▸ General."),
            8000,
        )
        self.close()

    def closeEvent(self, event) -> None:  # noqa: N802
        self.window.removeEventFilter(self)
        super().closeEvent(event)
        self.deleteLater()
