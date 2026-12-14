"""Tools ▸ Options."""

from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from zettelapp import settings
from zettelapp.core import apikeys
from zettelapp.core.llm import LLMError
from zettelapp.i18n import _
from zettelapp.ui import icons
from zettelapp.ui.options import PAGE_ICONS, PAGES
from zettelapp.ui.options.accessibility import AccessibilityPage
from zettelapp.ui.options.ai import AiPage
from zettelapp.ui.options.anki import AnkiPage
from zettelapp.ui.options.backups import BackupsPage
from zettelapp.ui.options.general import GeneralPage
from zettelapp.ui.options.integration import IntegrationPage
from zettelapp.ui.options.link_types import LinkTypesPage
from zettelapp.ui.options.mcp import (  # noqa: F401  (tests and callers use them here)
    McpPage,
    _merge_mcp_entry,
    claude_desktop_config_path,
    mcp_command,
)
from zettelapp.ui.options.ontology import OntologyPage
from zettelapp.ui.options.search import SearchPage
from zettelapp.ui.options.suggestions import SuggestionsPage
from zettelapp.ui.options.sync import SyncPage
from zettelapp.ui.options.zotero import ZoteroPage
from zettelapp.ui.widgets import label, place_dialog, save_dialog_place

NAV_ROW_HEIGHT = 34


class OptionsDialog(
    GeneralPage,
    AccessibilityPage,
    SearchPage,
    SuggestionsPage,
    LinkTypesPage,
    OntologyPage,
    AiPage,
    McpPage,
    AnkiPage,
    ZoteroPage,
    IntegrationPage,
    SyncPage,
    BackupsPage,
    QDialog,
):
    def __init__(self, window, page: str = "General"):
        super().__init__(window)
        self.window = window
        self.setWindowTitle(_("Options"))
        outer = QVBoxLayout(self)
        body = QHBoxLayout()
        self.nav = QListWidget()
        self.nav.setFixedWidth(200)
        self.nav.setAccessibleName(_("Option pages"))
        self.nav.setIconSize(QSize(16, 16))
        self.nav.setSpacing(1)
        self.pages = QStackedWidget()
        builders = [
            self._general,
            self._accessibility,
            self._search,
            self._suggestions,
            self._link_types,
            self._ontology,
            self._ai,
            self._mcp,
            self._anki,
            self._zotero,
            self._integration,
            self._sync,
            self._backups,
        ]
        for name, build in zip(PAGES, builders, strict=True):
            item = QListWidgetItem(icons.icon(PAGE_ICONS[name]), _(name))
            # A fixed row height: setCurrentRow() below lays the list out before the
            # stylesheet's item padding applies, which made rows overlap on hover.
            item.setSizeHint(QSize(0, NAV_ROW_HEIGHT))
            self.nav.addItem(item)
            holder = QWidget()
            lay = QVBoxLayout(holder)
            lay.setContentsMargins(18, 4, 8, 4)
            lay.addWidget(label(_(name), "heading"))
            build(lay)
            lay.addStretch(1)
            scroll = QScrollArea()  # the longest pages grow past the dialog's height
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.Shape.NoFrame)
            scroll.setWidget(holder)
            self.pages.addWidget(scroll)
        self.nav.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.nav.setCurrentRow(PAGES.index(page) if page in PAGES else 0)
        body.addWidget(self.nav)
        body.addWidget(self.pages, 1)
        outer.addLayout(body, 1)
        box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
            | QDialogButtonBox.StandardButton.Apply
        )
        box.button(QDialogButtonBox.StandardButton.Ok).setProperty("accent", True)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        box.button(QDialogButtonBox.StandardButton.Apply).clicked.connect(self.apply)
        outer.addWidget(box)
        place_dialog(self, settings.OPTIONS_GEOMETRY, QSize(880, 640))

    def done(self, result: int) -> None:
        save_dialog_place(self, settings.OPTIONS_GEOMETRY)  # opens there next time
        super().done(result)

    # --- apply --------------------------------------------------------------

    def apply(self) -> bool:
        base_url = self.base_url.text().strip()
        if base_url and not self._endpoint_accepted(base_url):
            return False  # before anything is saved
        settings.put(settings.THEME, self.theme.currentData())
        for choice in self.colours:
            settings.put(settings.THEME_COLOUR + choice.name, choice.value)
        settings.put(settings.SEARCH_FUZZY_WEIGHT, self.w_fuzzy.value())
        settings.put(settings.SEARCH_LEXICAL_WEIGHT, self.w_lexical.value())
        settings.put(settings.SEARCH_SEMANTIC_WEIGHT, self.w_semantic.value())
        settings.put(settings.SEARCH_ONTOLOGY_WEIGHT, self.w_ontology.value())
        settings.put(settings.SEARCH_SEMANTIC_ENABLED, self.semantic_on.isChecked())
        settings.put(settings.SEARCH_SEMANTIC_THREADS, self.semantic_threads.value())
        settings.put(settings.SEARCH_SEMANTIC_INDEXING, self.semantic_indexing.isChecked())
        settings.put(settings.SEARCH_ADAPTIVE_ENABLED, self.adaptive_on.isChecked())
        restart = []
        if self.language.currentData() != self._language_before:
            settings.put(settings.UI_LANGUAGE, self.language.currentData())
            self._language_before = self.language.currentData()
            restart.append(_("Restart ZettelApp to apply the new language."))
        if self._apply_accessibility():
            restart.append(_("Restart ZettelApp to apply the new interface size."))
        if restart:
            QMessageBox.information(self, _("Options"), "\n\n".join(restart))
        settings.put(settings.EDITOR_FONT_SIZE, self.font_size.value())
        settings.put(settings.EDITOR_FONT_FAMILY, self.font_family.currentData())
        settings.put(settings.PREVIEW_LINE_BREAKS, self.line_breaks.currentData())
        settings.put(settings.PREVIEW_ALIGN, self.text_align.currentData())
        settings.put(settings.PREVIEW_LINE_SPACING, self.line_spacing.value())
        settings.put(settings.PREVIEW_PARAGRAPH_SPACING, self.paragraph_spacing.value())
        settings.put(settings.AUTOSAVE_MS, self.autosave.value())
        settings.put(settings.UPDATE_CHECK, self.update_check.isChecked())
        settings.put(settings.LINK_MIRROR, self.link_mirror.currentData())
        settings.put(settings.LINKS_ALLOW_DUPLICATE, self.allow_duplicate.isChecked())
        settings.put(settings.SUGGEST_ENABLED, self.suggest_on.isChecked())
        settings.put(
            settings.SUGGEST_FEATURES, [k for k, b in self.feature_boxes.items() if b.isChecked()]
        )
        settings.put(settings.SUGGEST_LIMIT, self.suggest_limit.value())
        settings.put(settings.SUGGEST_MIN_PROB, self.min_prob.value() / 100)
        settings.put(settings.SUGGEST_PRIOR, self.prior.value())
        settings.put(settings.ANKI_PORT, self.anki_port.value())
        settings.put(settings.ANKI_DECK, self.anki_deck.text().strip() or "ZettelApp")
        settings.put(settings.ZOTERO_PORT, self.zotero_port.value())
        settings.put(settings.BACKUP_ENABLED, self.backup_on.isChecked())
        settings.put(settings.BACKUP_KEEP, self.backup_keep.value())
        settings.put(settings.MCP_ALLOW_WRITES, self.mcp_writes.isChecked())
        settings.put(settings.MCP_REVIEW_WRITES, self.mcp_review.isChecked())
        settings.put(settings.LLM_PROVIDER, self.provider.currentData())
        settings.put(settings.LLM_MODEL, self.model.currentText().strip())
        settings.put(settings.LLM_EFFORT, self.effort.currentData())
        settings.put(settings.LLM_BASE_URL, base_url)
        key_id = self.key_choice.currentData()
        if key_id:
            apikeys.set_active(self.provider.currentData(), key_id)
        vault = self.window.vault
        if vault is not None and not self._save_link_types(vault):
            return False
        self.window.settings_changed()
        return True

    def _endpoint_accepted(self, base_url: str) -> bool:
        from zettelapp.core.llm import validate_base_url

        try:
            validate_base_url(base_url)
        except LLMError as exc:
            QMessageBox.warning(self, _("Endpoint"), str(exc))
            return False
        return True

    def accept(self) -> None:
        if self.apply():
            super().accept()
