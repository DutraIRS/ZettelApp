"""Tools ▸ Options."""

from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from zettelapp import i18n, platforms, settings
from zettelapp.core import apikeys, secrets
from zettelapp.core.embeddings import (
    MODEL_BYTES,
    model_installed,
    storage_bytes,
)
from zettelapp.core.llm import (
    EFFORTS,
    PROVIDERS,
    LLMError,
    LLMSettings,
    list_models,
    test_connection,
)
from zettelapp.core.models import (
    LinkType,
    default_reverse_name,
    least_used_line_style,
    reverse_token,
    reverse_unnamed,
)
from zettelapp.core.suggest import FEATURES
from zettelapp.core.textutil import slugify_type
from zettelapp.i18n import N_, _, n_
from zettelapp.paths import backups_dir
from zettelapp.ui import icons, theme
from zettelapp.ui.dialogs import TagOntologyPanel
from zettelapp.ui.graph_common import draw_edge_label
from zettelapp.ui.link_style import (
    ARROW_TIP_NAMES,
    LINE_STYLE_NAMES,
    LIST_ICON,
    draw_sample,
    sample_icon,
    type_color,
    type_icon,
)
from zettelapp.ui.widgets import label, link_button, place_dialog, save_dialog_place
from zettelapp.ui.workers import run_task


def _merge_mcp_entry(config: dict, entry: dict) -> dict:
    """Return a copy with the ZettelApp server after validating the nested shape."""
    servers = config.get("mcpServers", {})
    if not isinstance(servers, dict):
        raise ValueError(_("The existing 'mcpServers' configuration is not a JSON object."))
    merged = dict(config)
    merged["mcpServers"] = {**servers, "zettelapp": entry}
    return merged


# Page names are also their keys (open_options("AI assistant")); they are translated where shown.
# The answer effort Claude may take (core.llm.EFFORTS), as the Options page names it.
EFFORT_LABELS = {
    "low": N_("Low"),
    "medium": N_("Medium"),
    "high": N_("High"),
    "xhigh": N_("Extra high"),
    "max": N_("Max"),
}
PAGES = [
    N_("General"),
    N_("Search"),
    N_("Link suggestions"),
    N_("Link types"),
    N_("Tag ontology"),
    N_("AI assistant"),
    N_("MCP server"),
    N_("Anki"),
    N_("Zotero"),
    N_("Desktop integration"),
    N_("Backups"),
]
PAGE_ICONS = {
    "General": "settings",
    "Search": "search",
    "Link suggestions": "lightbulb",
    "Link types": "relationship",
    "Tag ontology": "tag",
    "AI assistant": "chat",
    "MCP server": "server",
    "Anki": "cards",
    "Zotero": "library",
    "Desktop integration": "link",
    "Backups": "history",
}
NAV_ROW_HEIGHT = 34


def _memory_only_keys() -> str:
    """Where keys would be saved, when Linux has no Secret Service to keep them."""
    return _("No system keyring was found, so keys are kept only until ZettelApp closes.")


def mcp_command(vault: Path | None, allow_writes: bool) -> tuple[str, list[str], dict]:
    """Command, arguments and environment for launching the MCP server."""
    args = ["--vault", str(vault)] if vault else []
    if allow_writes:
        args.append("--allow-writes")
    if (alias := platforms.current().mcp_alias()) is not None:  # Microsoft Store build
        return str(alias), args, {}
    # Flatpak and Snap: the client runs on the host, where the sandbox's Python and paths
    # don't exist. Start the server through the sandbox instead; it then shares the app's
    # runtime folder, so it sees the app's MCP switch.
    if flatpak_id := os.environ.get("FLATPAK_ID"):
        return "flatpak", ["run", "--command=zettelapp-mcp", flatpak_id, *args], {}
    if os.environ.get("SNAP") and (
        snap := os.environ.get("SNAP_INSTANCE_NAME") or os.environ.get("SNAP_NAME")
    ):
        return "snap", ["run", f"{snap}.zettelapp-mcp", *args], {}
    if getattr(sys, "frozen", False):
        app = Path(sys.executable)  # the server sits beside it, named alike (.exe on Windows)
        return str(app.with_name("zettelapp-mcp" + app.suffix)), args, {}
    root = str(Path(__file__).resolve().parents[2])
    return sys.executable, ["-m", "zettelapp.mcp_main", *args], {"PYTHONPATH": root}


def claude_desktop_config_path() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif os.environ.get("FLATPAK_ID"):  # XDG_CONFIG_HOME points inside ~/.var/app here
        base = Path(os.environ.get("HOST_XDG_CONFIG_HOME") or (Path.home() / ".config"))
    elif os.environ.get("SNAP"):  # HOME is the snap's own folder here
        home = os.environ.get("SNAP_REAL_HOME") or str(Path.home())
        base = Path(home) / ".config"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "Claude" / "claude_desktop_config.json"


class _LinkSample(QWidget):
    """A live preview of a link type: two notes joined by a link in its style."""

    def __init__(self):
        super().__init__()
        self.lt: LinkType | None = None
        self.setMinimumHeight(64)
        self.setAccessibleName(_("Preview"))

    def set_type(self, lt: LinkType) -> None:
        self.lt = lt
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.lt is None:
            return
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        box = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(t.q("border"), 1))
        p.setBrush(t.q("surface_alt"))
        p.drawRoundedRect(box, 6, 6)
        radius, y = 8.0, box.top() + 32
        a = QPointF(box.left() + 40, y)
        b = QPointF(box.right() - 40, y)
        draw_sample(
            p,
            QPointF(a.x() + radius, y),
            QPointF(b.x() - radius - 3, y),
            type_color(self.lt),
            self.lt.line_style,
            self.lt.tip,
            width=2.2,
            start_arrow=self.lt.start_tip,
        )
        font = theme.ui_font(8.5)
        p.setFont(font)
        for centre, name in ((a, _("Note A")), (b, _("Note B"))):
            p.setPen(QPen(t.q("surface"), 2))
            p.setBrush(t.q("text_muted"))
            p.drawEllipse(centre, radius, radius)
            p.setPen(t.q("text_secondary"))
            p.drawText(
                QRectF(centre.x() - 60, y + radius + 3, 120, 18),
                Qt.AlignmentFlag.AlignHCenter,
                name,
            )
        name = self.lt.label.strip() or _("Untitled")
        draw_edge_label(p, QPointF(box.center().x(), y - 15), name, font)
        reverse = self.lt.inverse_label.strip()
        reading = (
            _("Seen from Note B: {reverse}").format(reverse=reverse)
            if self.lt.directed and reverse
            else _("Reads the same from both notes")
        )
        p.setPen(t.q("text_muted"))
        p.drawText(
            QRectF(a.x() + 60, y + 6, b.x() - a.x() - 120, 20),
            Qt.AlignmentFlag.AlignHCenter,
            p.fontMetrics().elidedText(
                reading, Qt.TextElideMode.ElideRight, int(b.x() - a.x() - 120)
            ),
        )
        p.end()


COLOUR_CHOICES = (
    ("primary", N_("Primary colour"), N_("Buttons, check boxes, tabs and the other accents")),
    ("secondary", N_("Secondary colour"), N_("Links, in notes and in the program")),
    ("highlight", N_("Highlight colour"), N_("Selected text and find matches")),
    ("text", N_("Text colour"), N_("The text of the whole program")),
)
"""The colours a user may choose over the theme: setting name, label, what it colours."""


class ColourChoice(QWidget):
    """A colour swatch that opens a colour picker, and a link back to the theme's own colour."""

    def __init__(self, name: str, title: str, value: str):
        super().__init__()
        self.name, self.title, self.value = name, title, value
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        self.swatch = QPushButton()
        self.swatch.setAccessibleName(title)
        self.swatch.clicked.connect(self._pick)
        self.reset = link_button(_("Use the theme's colour"), lambda: self._set(""))
        row.addWidget(self.swatch)
        row.addWidget(self.reset)
        row.addStretch(1)
        self._set(value)

    def _shown(self) -> str:
        theme_colour = {"primary": "accent", "secondary": "link"}.get(self.name, self.name)
        return self.value or getattr(theme.current(), theme_colour)

    def _set(self, value: str) -> None:
        self.value = value
        swatch = QPixmap(28, 16)
        swatch.fill(QColor(self._shown()))
        self.swatch.setIcon(QIcon(swatch))
        self.swatch.setIconSize(QSize(28, 16))
        self.swatch.setText(value.upper() if value else _("Theme"))
        self.reset.setVisible(bool(value))

    def _pick(self) -> None:
        colour = QColorDialog.getColor(QColor(self._shown()), self, self.title)
        if colour.isValid():
            self._set(colour.name())


class OptionsDialog(QDialog):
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
            self._search,
            self._suggestions,
            self._link_types,
            self._ontology,
            self._ai,
            self._mcp,
            self._anki,
            self._zotero,
            self._integration,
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
            self.pages.addWidget(holder)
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

    # --- pages ------------------------------------------------------------

    def _general(self, lay: QVBoxLayout) -> None:
        form = QFormLayout()
        self.theme = QComboBox()
        for text, key in (
            (_("Use system setting"), "system"),
            (_("Light"), "light"),
            (_("Dark"), "dark"),
            (_("Black (OLED)"), "black"),
            (_("High contrast"), "contrast"),
        ):
            self.theme.addItem(text, key)
        self.theme.setCurrentIndex(max(0, self.theme.findData(settings.get(settings.THEME))))
        form.addRow(_("App theme"), self.theme)
        chosen = settings.theme_colours()
        self.colours = []
        for name, title, tip in COLOUR_CHOICES:
            choice = ColourChoice(name, _(title), chosen.get(name, ""))
            choice.setToolTip(_(tip))
            self.colours.append(choice)
            form.addRow(_(title), choice)
        self.language = QComboBox()
        self.language.addItem(_("Use system setting"), "system")
        for code, name in i18n.LANGUAGES.items():
            self.language.addItem(name, code)
        stored = i18n.setting_code(settings.get(settings.UI_LANGUAGE))
        self.language.setCurrentIndex(max(0, self.language.findData(stored)))
        self._language_before = self.language.currentData()
        form.addRow(_("Language"), self.language)
        self.font_size = QSpinBox()
        self.font_size.setRange(9, 20)
        self.font_size.setValue(settings.get(settings.EDITOR_FONT_SIZE))
        self.font_size.setSuffix(" pt")
        form.addRow(_("Editor text size"), self.font_size)
        self.autosave = QSpinBox()
        self.autosave.setRange(300, 10000)
        self.autosave.setSingleStep(100)
        self.autosave.setSuffix(" ms")
        self.autosave.setValue(settings.get(settings.AUTOSAVE_MS))
        form.addRow(_("Save after typing stops for"), self.autosave)
        form.addRow(label(_("Preview and Reading view"), "section"))
        self.line_breaks = QComboBox()
        self.line_breaks.addItem(_("A single line break starts a new line"), True)
        self.line_breaks.addItem(_("Lines join into one paragraph (standard Markdown)"), False)
        self.line_breaks.setCurrentIndex(0 if settings.get(settings.PREVIEW_LINE_BREAKS) else 1)
        form.addRow(_("Line breaks"), self.line_breaks)
        self.text_align = QComboBox()
        self.text_align.addItem(_("Start"), "start")
        self.text_align.addItem(_("Justified"), "justify")
        self.text_align.setCurrentIndex(
            max(0, self.text_align.findData(settings.get(settings.PREVIEW_ALIGN)))
        )
        form.addRow(_("Alignment"), self.text_align)
        self.line_spacing = QSpinBox()
        self.line_spacing.setRange(100, 250)
        self.line_spacing.setSingleStep(5)
        self.line_spacing.setSuffix(" %")
        self.line_spacing.setValue(settings.get(settings.PREVIEW_LINE_SPACING))
        form.addRow(_("Line spacing"), self.line_spacing)
        self.paragraph_spacing = QSpinBox()
        self.paragraph_spacing.setRange(0, 250)
        self.paragraph_spacing.setSingleStep(5)
        self.paragraph_spacing.setSuffix(" %")
        self.paragraph_spacing.setToolTip(
            _("The space under each paragraph, as a share of the text size")
        )
        self.paragraph_spacing.setValue(settings.get(settings.PREVIEW_PARAGRAPH_SPACING))
        form.addRow(_("Space between paragraphs"), self.paragraph_spacing)
        lay.addLayout(form)
        self.update_check = QCheckBox(_("Check for updates when ZettelApp starts"))
        self.update_check.setToolTip(
            _(
                "Downloads a small version file from the ZettelApp website. Nothing about you "
                "or your notes is sent, and a new version is announced only once."
            )
        )
        self.update_check.setChecked(settings.get(settings.UPDATE_CHECK))
        lay.addWidget(self.update_check)
        lay.addWidget(
            label(
                _(
                    "Notes are saved automatically. Your vault is a folder with a SQLite database "
                    "and an assets folder; open another one from File ▸ Open Vault."
                ),
                "caption",
                wrap=True,
            )
        )

    def _search(self, lay: QVBoxLayout) -> None:
        lay.addWidget(label(_("Ranking"), "section"))
        form = QFormLayout()
        self.w_fuzzy = QDoubleSpinBox()
        self.w_lexical = QDoubleSpinBox()
        self.w_semantic = QDoubleSpinBox()
        self.w_ontology = QDoubleSpinBox()
        for box, key in (
            (self.w_fuzzy, settings.SEARCH_FUZZY_WEIGHT),
            (self.w_lexical, settings.SEARCH_LEXICAL_WEIGHT),
            (self.w_semantic, settings.SEARCH_SEMANTIC_WEIGHT),
            (self.w_ontology, settings.SEARCH_ONTOLOGY_WEIGHT),
        ):
            box.setRange(0.0, 1.0)
            box.setSingleStep(0.05)
            box.setDecimals(2)
            box.setValue(settings.get(key))
        form.addRow(_("Fuzzy match weight"), self.w_fuzzy)
        form.addRow(_("Full-text weight"), self.w_lexical)
        form.addRow(_("Semantic weight"), self.w_semantic)
        form.addRow(_("Tag and ontology weight"), self.w_ontology)
        lay.addLayout(form)
        lay.addWidget(
            label(
                _(
                    "Only the proportions between the weights matter. A weight of 0 turns that "
                    "kind of match off."
                ),
                "caption",
                wrap=True,
            )
        )
        self.rebuild_fts = QPushButton(_("Rebuild full-text index"))
        self.rebuild_fts.clicked.connect(self._rebuild_fts)
        self.rebuild_fts.setEnabled(self.window.vault is not None and self.window.vault.has_fts)
        lay.addWidget(self.rebuild_fts, 0, Qt.AlignmentFlag.AlignLeft)

        lay.addWidget(label(_("Semantic search"), "section"))
        lay.addWidget(
            label(
                _(
                    "Lets the search box (Ctrl+F) also find notes by what they mean, even when "
                    "they share no words with your search. A language model does this on your "
                    "computer and your notes never leave it. The model is a one-time download "
                    "from Hugging Face."
                ),
                "caption",
                wrap=True,
            )
        )
        self.semantic_status = label("", "secondary", wrap=True)
        lay.addWidget(self.semantic_status)
        self.semantic_progress = QProgressBar()
        self.semantic_progress.setVisible(False)
        lay.addWidget(self.semantic_progress)
        sem_buttons = QHBoxLayout()
        self.semantic_download = QPushButton()
        self.semantic_download.clicked.connect(self._download_model)
        self.semantic_rebuild = QPushButton(_("Rebuild semantic index"))
        self.semantic_rebuild.clicked.connect(self._rebuild_semantic)
        self.semantic_remove = QPushButton(_("Remove model and index"))
        self.semantic_remove.clicked.connect(self._remove_semantic)
        sem_buttons.addWidget(self.semantic_download)
        sem_buttons.addWidget(self.semantic_rebuild)
        sem_buttons.addWidget(self.semantic_remove)
        sem_buttons.addStretch(1)
        lay.addLayout(sem_buttons)
        self.semantic_on = QCheckBox(_("Use semantic search"))
        self.semantic_on.setChecked(settings.get(settings.SEARCH_SEMANTIC_ENABLED))
        lay.addWidget(self.semantic_on)
        self.semantic_indexing = QCheckBox(_("Index notes for semantic search in the background"))
        self.semantic_indexing.setChecked(settings.get(settings.SEARCH_SEMANTIC_INDEXING))
        lay.addWidget(self.semantic_indexing)
        self.semantic_form = QFormLayout()
        self.semantic_threads = QSpinBox()
        self.semantic_threads.setRange(1, 8)
        self.semantic_threads.setValue(settings.get(settings.SEARCH_SEMANTIC_THREADS))
        self.semantic_form.addRow(_("CPU threads for indexing"), self.semantic_threads)
        lay.addLayout(self.semantic_form)
        service = self.window.semantic
        service.downloading.connect(self._download_progress)
        service.downloaded.connect(self._download_ended)
        self._update_semantic()

        lay.addWidget(label(_("Adaptive ranking"), "section"))
        self.adaptive_on = QCheckBox(_("Improve ranking from my explicit feedback"))
        self.adaptive_on.setChecked(settings.get(settings.SEARCH_ADAPTIVE_ENABLED))
        lay.addWidget(self.adaptive_on)
        lay.addWidget(
            label(
                _(
                    "When this is on, right-click a search result to mark it as relevant or not, "
                    "and the kinds of match you prefer count for more. Only those clicks are "
                    "used and they stay on this computer: no searches are logged and browsing is "
                    "never tracked."
                ),
                "caption",
                wrap=True,
            )
        )
        self.adaptive_reset = QPushButton(_("Reset learned preferences"))
        self.adaptive_reset.clicked.connect(self._reset_adaptive)
        lay.addWidget(self.adaptive_reset, 0, Qt.AlignmentFlag.AlignLeft)

    def _rebuild_fts(self) -> None:
        vault = self.window.vault
        if vault is None:
            return
        vault.rebuild_search_index()
        QMessageBox.information(self, _("Search"), _("Full-text index rebuilt."))

    def _update_semantic(self) -> None:
        service = self.window.semantic
        installed = model_installed(service.root)
        downloading = service.is_downloading
        self.semantic_status.setText(
            _("The language model is installed. With the index it takes {size} MB.").format(
                size=round(storage_bytes(service.root) / 1e6)
            )
            if installed
            else _("The language model is not installed.")
        )
        self.semantic_progress.setVisible(downloading)
        self.semantic_download.setVisible(downloading or not installed)
        self.semantic_download.setText(
            _("Cancel download")
            if downloading
            else _("Download model ({size} MB)").format(size=round(MODEL_BYTES / 1e6))
        )
        self.semantic_rebuild.setVisible(installed)
        self.semantic_remove.setVisible(installed)
        self.semantic_on.setVisible(installed)
        self.semantic_indexing.setVisible(installed)
        self.semantic_form.setRowVisible(0, installed)

    def _download_model(self) -> None:
        service = self.window.semantic
        if service.is_downloading:
            service.cancel_download()
        elif (
            QMessageBox.question(
                self,
                _("Semantic search"),
                _(
                    "Download the language model ({size} MB) from huggingface.co? Only the "
                    "request for the model is sent, nothing about your notes."
                ).format(size=round(MODEL_BYTES / 1e6)),
            )
            == QMessageBox.StandardButton.Yes
        ):
            service.download()
            self._update_semantic()

    def _download_progress(self, done: int, total: int) -> None:
        self.semantic_progress.setRange(0, 100)
        self.semantic_progress.setValue(done * 100 // total)

    def _download_ended(self, error: str) -> None:
        self._update_semantic()
        if error:
            self.semantic_status.setText(error)

    def _rebuild_semantic(self) -> None:
        vault = self.window.vault
        if vault is not None:
            self.window.semantic.rebuild(vault.folder, vault.vault_id)
            self._update_semantic()

    def _remove_semantic(self) -> None:
        if (
            QMessageBox.question(
                self,
                _("Semantic search"),
                _("Delete the language model and the semantic index of every vault?"),
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.window.semantic.remove_data()
            settings.put(settings.SEARCH_SEMANTIC_ENABLED, False)
            self.semantic_on.setChecked(False)
            self._update_semantic()

    def _reset_adaptive(self) -> None:
        settings.put(settings.SEARCH_ADAPTIVE_STATE, "")
        self.window.list.refresh()
        QMessageBox.information(self, _("Adaptive ranking"), _("Learned preferences reset."))

    def _suggestions(self, lay: QVBoxLayout) -> None:
        self.suggest_on = QCheckBox(_("Suggest links while I write"))
        self.suggest_on.setChecked(settings.get(settings.SUGGEST_ENABLED))
        lay.addWidget(self.suggest_on)
        lay.addWidget(label(_("Features used by the Naive Bayes classifier"), "section"))
        enabled = settings.get_list(settings.SUGGEST_FEATURES) or [f.key for f in FEATURES]
        self.feature_boxes = {}
        for f in FEATURES:
            box = QCheckBox(_(f.label))
            box.setChecked(f.key in enabled)
            self.feature_boxes[f.key] = box
            lay.addWidget(box)
        form = QFormLayout()
        self.suggest_limit = QSpinBox()
        self.suggest_limit.setRange(1, 25)
        self.suggest_limit.setValue(settings.get(settings.SUGGEST_LIMIT))
        form.addRow(_("Show at most"), self.suggest_limit)
        self.min_prob = QSlider(Qt.Orientation.Horizontal)
        self.min_prob.setAccessibleName(_("Minimum match"))
        self.min_prob.setRange(5, 95)
        self.min_prob.setValue(round(settings.get(settings.SUGGEST_MIN_PROB) * 100))
        self.min_prob_label = label("", "secondary")
        self.min_prob.valueChanged.connect(lambda v: self.min_prob_label.setText(f"{v}%"))
        self.min_prob_label.setText(f"{self.min_prob.value()}%")
        row = QHBoxLayout()
        row.addWidget(self.min_prob, 1)
        row.addWidget(self.min_prob_label)
        form.addRow(_("Minimum match"), row)
        self.prior = QDoubleSpinBox()
        self.prior.setRange(0.5, 100)
        self.prior.setValue(settings.get(settings.SUGGEST_PRIOR))
        self.prior.setToolTip(
            _("Pseudo-observations behind the prior belief. Higher = trust the prior longer.")
        )
        form.addRow(_("Prior strength"), self.prior)
        lay.addLayout(form)
        buttons = QHBoxLayout()
        buttons.addWidget(link_button(_("Model details…"), self._model_details))
        buttons.addWidget(link_button(_("Forget dismissed suggestions"), self._reset_feedback))
        buttons.addStretch(1)
        lay.addLayout(buttons)

    def _model_details(self) -> None:
        report = self.window.suggestions.report()
        importance = report["importance"]
        top = max(importance.values()) or 1
        lines = [
            n_(
                "Trained on {linked} linked and {unlinked} unlinked note pairs from {n} note.",
                "Trained on {linked} linked and {unlinked} unlinked note pairs from {n} notes.",
                report["notes"],
            ).format(
                linked=f"{report['positives']:.0f}",
                unlinked=f"{report['negatives']:.0f}",
                n=report["notes"],
            ),
            "",
            _("How informative each feature is (symmetric KL divergence):"),
        ]
        for f in FEATURES:
            v = importance.get(f.key, 0.0)
            lines.append(
                f"{'█' * max(1, round(20 * v / top)) if v else '·':<21} {v:5.2f}  {_(f.label)}"
            )
        QMessageBox.information(self, _("Link suggestion model"), "\n".join(lines))

    def _reset_feedback(self) -> None:
        if (
            self.window.vault
            and QMessageBox.question(
                self,
                _("Forget dismissed suggestions"),
                _(
                    "Dismissed suggestions will be suggested again and stop counting as negative examples. Continue?"
                ),
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.window.vault.reset_feedback()

    def _link_types(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "Typed links say how notes relate. Directed types read differently from "
                    "each side (“Supports” / “Supported by”). Each type has its own colour and "
                    "line, so links stay easy to tell apart in the graph even without colour."
                ),
                "caption",
                wrap=True,
            )
        )
        body = QHBoxLayout()
        body.setSpacing(12)
        left = QVBoxLayout()
        self.types_list = QListWidget()
        self.types_list.setAccessibleName(_("Link types"))
        self.types_list.setIconSize(LIST_ICON)
        self.types_list.setFixedWidth(220)
        # Rows laid out before the stylesheet applies come out too short and overlap
        # until something lays them out again; polishing first gives them their padding.
        self.types_list.ensurePolished()
        self.types_list.currentRowChanged.connect(self._show_type)
        left.addWidget(self.types_list, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(link_button(_("Add link type"), self._add_type))
        self.remove_type_button = link_button(_("Remove"), self._remove_type)
        buttons.addWidget(self.remove_type_button)
        buttons.addStretch(1)
        left.addLayout(buttons)
        body.addLayout(left)

        editor = QWidget()
        editor.setObjectName("Card")
        editor_lay = QVBoxLayout(editor)
        editor_lay.setContentsMargins(16, 14, 16, 14)
        editor_lay.setSpacing(10)
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        self.type_name = QLineEdit()
        self.type_name.setMaxLength(60)
        self.type_name.textEdited.connect(self._type_edited)
        form.addRow(_("Name"), self.type_name)
        self.type_reverse = QLineEdit()
        self.type_reverse.setMaxLength(60)
        self.type_reverse.setToolTip(_("How the link reads from the note it points to"))
        self.type_reverse.textEdited.connect(self._type_edited)
        # Directed comes first: ticking it shows the reverse name below, which an undirected
        # type doesn't have (it reads the same from both notes).
        self.type_directed = QCheckBox(_("Directed: reads differently from each side"))
        self.type_directed.toggled.connect(self._type_edited)
        form.addRow("", self.type_directed)
        form.addRow(_("Reverse name"), self.type_reverse)
        self._type_form = form
        self.type_colour = QPushButton()
        self.type_colour.setAccessibleName(_("Colour"))
        self.type_colour.setToolTip(_("Choose a colour"))
        self.type_colour.setCursor(Qt.CursorShape.PointingHandCursor)
        self.type_colour.clicked.connect(self._pick_colour)
        colour_row = QHBoxLayout()
        colour_row.addWidget(self.type_colour)
        colour_row.addStretch(1)
        form.addRow(_("Colour"), colour_row)
        self.type_line = QComboBox()
        self.type_line.setAccessibleName(_("Line style"))
        self.type_line.setIconSize(LIST_ICON)
        for key, name in LINE_STYLE_NAMES.items():
            self.type_line.addItem(_(name), key)
        self.type_line.currentIndexChanged.connect(self._type_edited)
        form.addRow(_("Line"), self.type_line)
        self.type_arrow = QComboBox()
        self.type_arrow.setAccessibleName(_("Arrow tip"))
        self.type_arrow.setIconSize(LIST_ICON)
        self.type_arrow.addItem(_("No tip"), "none")
        for key, name in ARROW_TIP_NAMES.items():
            self.type_arrow.addItem(_(name), key)
        self.type_arrow.currentIndexChanged.connect(self._type_edited)
        form.addRow(_("Arrow tip"), self.type_arrow)
        self.type_start = QComboBox()
        self.type_start.setAccessibleName(_("Tip at the start"))
        self.type_start.setIconSize(LIST_ICON)
        self.type_start.addItem(_("No tip"), "none")
        for key, name in ARROW_TIP_NAMES.items():
            self.type_start.addItem(_(name), key)
        self.type_start.currentIndexChanged.connect(self._type_edited)
        form.addRow(_("Tip at the start"), self.type_start)
        editor_lay.addLayout(form)
        self.type_sample = _LinkSample()
        editor_lay.addWidget(self.type_sample)
        self.type_hint = label("", "caption", wrap=True)
        self.type_hint.setTextFormat(Qt.TextFormat.PlainText)
        editor_lay.addWidget(self.type_hint)
        editor_lay.addStretch(1)
        body.addWidget(editor, 1)
        lay.addLayout(body, 1)
        mirror_row = QHBoxLayout()
        self.link_mirror = QComboBox()
        self.link_mirror.setAccessibleName(_("Write links in both notes"))
        for text, value in (
            (_("Don't change the linked note"), ""),
            (_("Write it at the end of the linked note"), "bottom"),
            (_("Write it at the start of the linked note"), "top"),
        ):
            self.link_mirror.addItem(text, value)
        self.link_mirror.setCurrentIndex(
            max(0, self.link_mirror.findData(settings.get(settings.LINK_MIRROR)))
        )
        mirror_row.addWidget(label(_("When a note links another in its text:")))
        mirror_row.addWidget(self.link_mirror, 1)
        lay.addLayout(mirror_row)
        lay.addWidget(
            label(
                _(
                    "The linked note gets the same link seen from its side (discussed_by::[[A]] "
                    "for discusses::[[B]]), and loses it again when you delete the link."
                ),
                "caption",
                wrap=True,
            )
        )
        self.allow_duplicate = QCheckBox(_("Allow the same link more than once"))
        self.allow_duplicate.setToolTip(
            _(
                "Adding a link that is already there does nothing by default: same notes, "
                "same type, same direction. Tick this to let the repeated link be created."
            )
        )
        self.allow_duplicate.setChecked(bool(settings.get(settings.LINKS_ALLOW_DUPLICATE, False)))
        lay.addWidget(self.allow_duplicate)

        self._removed_types: list[str] = []
        self._types = [
            replace(lt) for lt in (self.window.vault.link_types() if self.window.vault else [])
        ]
        self._loading_type = False
        self._type_editor = editor
        editor.setEnabled(False)
        for lt in self._types:
            self.types_list.addItem(QListWidgetItem(type_icon(lt), lt.label))
        if self._types:
            self.types_list.setCurrentRow(0)

    def _current_type(self) -> LinkType | None:
        row = self.types_list.currentRow()
        return self._types[row] if 0 <= row < len(self._types) else None

    def _show_type(self, row: int) -> None:
        """Fill the editor with the link type in *row*."""
        lt = self._current_type()
        self._type_editor.setEnabled(lt is not None)
        if lt is None:
            self.remove_type_button.setEnabled(False)
            return
        self._loading_type = True
        self.type_name.setText(lt.label)
        self.type_reverse.setText(lt.inverse_label)
        self.type_directed.setChecked(lt.directed)
        self.type_line.setCurrentIndex(max(0, self.type_line.findData(lt.line_style)))
        self.type_arrow.setCurrentIndex(max(0, self.type_arrow.findData(lt.arrow)))
        self.type_start.setCurrentIndex(max(0, self.type_start.findData(lt.start_arrow)))
        self._loading_type = False
        self.remove_type_button.setEnabled(not lt.builtin)
        self.remove_type_button.setToolTip(
            _("Built-in link types can be renamed and restyled but not removed.")
            if lt.builtin
            else ""
        )
        self._refresh_type()

    def _type_edited(self, *_args) -> None:
        lt = self._current_type()
        if lt is None or self._loading_type:
            return
        # Until the reverse is named, it follows the name: "Nameon" reads "Reverse Nameon".
        follows = self.sender() is not self.type_reverse and reverse_unnamed(lt)
        lt.label = self.type_name.text()
        lt.inverse_label = self.type_reverse.text()
        lt.directed = self.type_directed.isChecked()
        if follows and lt.directed:
            lt.inverse_label = default_reverse_name(lt.label.strip())
            self.type_reverse.setText(lt.inverse_label)
        lt.line_style = self.type_line.currentData()
        lt.arrow = self.type_arrow.currentData()
        lt.start_arrow = self.type_start.currentData()
        self._refresh_type()

    def _refresh_type(self) -> None:
        """Redraw the previews of the type being edited."""
        lt = self._current_type()
        if lt is None:
            return
        color = type_color(lt)
        item = self.types_list.currentItem()
        item.setText(lt.label.strip() or _("Untitled"))
        item.setIcon(type_icon(lt))
        self._type_form.setRowVisible(self.type_reverse, lt.directed)
        self._type_form.setRowVisible(self.type_arrow, lt.directed)  # no arrow without a direction
        # an undirected type's tips look the same from both notes
        self._type_form.labelForField(self.type_start).setText(
            _("Tip at the start") if lt.directed else _("Tips at both ends")
        )
        swatch = QPixmap(32, 32)
        swatch.setDevicePixelRatio(2)
        swatch.fill(Qt.GlobalColor.transparent)
        p = QPainter(swatch)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(theme.current().q("border_strong"), 1))
        p.setBrush(color)
        p.drawRoundedRect(QRectF(1.5, 1.5, 13, 13), 3, 3)
        p.end()
        self.type_colour.setIcon(QIcon(swatch))
        self.type_colour.setText(lt.color.upper())
        for i in range(self.type_line.count()):
            self.type_line.setItemIcon(i, sample_icon(color, self.type_line.itemData(i), None))
        for i in range(self.type_arrow.count()):
            key = self.type_arrow.itemData(i)
            self.type_arrow.setItemIcon(
                i, sample_icon(color, "solid", None if key == "none" else key)
            )
        for i in range(self.type_start.count()):
            key = self.type_start.itemData(i)
            start = None if key == "none" else key
            end = lt.tip if lt.directed else start
            self.type_start.setItemIcon(i, sample_icon(color, "solid", end, start_arrow=start))
        self.type_sample.set_type(lt)
        type_id = lt.id or slugify_type(lt.label)
        reverse = None
        if type_id and lt.directed:
            named = replace(lt, id=type_id)  # a new type gets its id when saved
            reverse = reverse_token(named, [named if t is lt else t for t in self._types])
        if not type_id:
            hint = _("Give the link type a name.")
        elif reverse:
            hint = _("In a note, write {example}, or {reverse} for the other direction.").format(
                example=f"{type_id}::[[…]]", reverse=f"{reverse}::[[…]]"
            )
        else:
            hint = _("In a note, write {example}.").format(example=f"{type_id}::[[…]]")
        if lt.builtin:
            hint += " " + _("Built-in link types can be renamed and restyled but not removed.")
        self.type_hint.setText(hint)

    def _pick_colour(self) -> None:
        lt = self._current_type()
        if lt is None:
            return
        colour = QColorDialog.getColor(QColor(lt.color), self, _("Link colour"))
        if colour.isValid():
            lt.color = colour.name()
            self._refresh_type()

    def _add_type(self) -> None:
        used = [lt.color.lower() for lt in self._types]
        lt = LinkType(
            "",
            _("New link type"),
            default_reverse_name(_("New link type")),
            min(theme.CATEGORICAL_LIGHT, key=used.count),
            line_style=least_used_line_style(self._types),
        )
        self._types.append(lt)
        self.types_list.addItem(QListWidgetItem(type_icon(lt), lt.label))
        self.types_list.setCurrentRow(len(self._types) - 1)
        self.type_name.setFocus()
        self.type_name.selectAll()

    def _remove_type(self) -> None:
        lt = self._current_type()
        if lt is None or lt.builtin:
            return
        if lt.id:
            self._removed_types.append(lt.id)
        row = self.types_list.currentRow()
        del self._types[row]
        self.types_list.takeItem(row)
        self._show_type(self.types_list.currentRow())

    def _save_link_types(self, vault) -> bool:
        """Store the edited link types; False (after saying why) if one can't be saved."""
        taken: set[str] = set()
        for row, lt in enumerate(self._types):
            type_id = lt.id or slugify_type(lt.label)
            problem = None
            if not type_id:
                problem = _("Give the new link type a name.")
            elif type_id in taken:
                problem = _("There is already a link type “{name}”.").format(name=lt.label.strip())
            if problem:
                self.nav.setCurrentRow(PAGES.index("Link types"))
                self.types_list.setCurrentRow(row)
                QMessageBox.warning(self, _("Link types"), problem)
                return False
            taken.add(type_id)
        for type_id in self._removed_types:
            vault.delete_link_type(type_id)
        self._removed_types = []
        for lt in self._types:
            lt.id = vault.save_link_type(replace(lt)).id  # new types keep their id from now on
        self._refresh_type()
        return True

    def _ontology(self, lay: QVBoxLayout) -> None:
        if self.window.vault is None:
            lay.addWidget(
                label(_("Open a vault to manage its tag ontology."), "secondary", wrap=True)
            )
            return
        panel = TagOntologyPanel(self.window.vault, self)
        panel.changed.connect(self.window._refresh_after_save)
        panel.tagSelected.connect(self.window.show_tag)
        lay.addWidget(panel, 3)  # the panel outgrows the page's trailing stretch

    def _ai(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "Connect an AI provider to ask questions about your notes (Ask page). Keys are stored "
                    "in the system keyring, never in plain files. You can save several keys per provider and pick the one to use. Only your question and the "
                    "most relevant notes are sent."
                ),
                "caption",
                wrap=True,
            )
        )
        form = QFormLayout()
        self.provider = QComboBox()
        for pid, info in PROVIDERS.items():
            self.provider.addItem(info.label, pid)
        self.provider.setCurrentIndex(
            max(0, self.provider.findData(settings.get(settings.LLM_PROVIDER)))
        )
        form.addRow(_("Provider"), self.provider)
        self.key_choice = QComboBox()
        self.key_choice.setAccessibleName(_("API key"))
        self.key_choice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        key_row = QHBoxLayout()
        key_row.addWidget(self.key_choice, 1)
        key_row.addWidget(link_button(_("Add key…"), self._add_key))
        self.key_rename = link_button(_("Rename"), self._rename_key)
        key_row.addWidget(self.key_rename)
        self.key_remove = link_button(_("Delete"), self._remove_key)
        key_row.addWidget(self.key_remove)
        self.key_link = link_button(_("Get a key"), self._open_key_page)
        key_row.addWidget(self.key_link)
        form.addRow(_("API key"), key_row)
        self.key_hint = label("", "caption", wrap=True)
        form.addRow("", self.key_hint)
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.setAccessibleName(_("Model"))
        model_row = QHBoxLayout()
        model_row.addWidget(self.model, 1)
        model_row.addWidget(link_button(_("Refresh list"), self._refresh_models))
        form.addRow(_("Model"), model_row)
        self.base_url = QLineEdit(settings.get(settings.LLM_BASE_URL, "") or "")
        form.addRow(_("Endpoint (optional)"), self.base_url)
        self.effort = QComboBox()
        for e in EFFORTS:
            self.effort.addItem(_(EFFORT_LABELS.get(e, e)), e)
        self.effort.setCurrentIndex(max(0, self.effort.findData(settings.get(settings.LLM_EFFORT))))
        self.effort.setToolTip(
            _("Claude only: how much the model thinks before answering (higher costs more)")
        )
        form.addRow(_("Effort"), self.effort)
        lay.addLayout(form)
        test = QPushButton(_("Test connection"))
        test.setIcon(icons.icon("check"))
        test.clicked.connect(self._test)
        self.ai_status = label("", "secondary", wrap=True)
        row = QHBoxLayout()
        row.addWidget(test)
        row.addWidget(self.ai_status, 1)
        lay.addLayout(row)
        self.provider.currentIndexChanged.connect(self._provider_changed)
        self._provider_changed(initial=True)

    def _fill_keys(self, select: str | None = None) -> None:
        provider = self.provider.currentData()
        info = PROVIDERS[provider]
        keys = apikeys.list_keys(provider)
        select = select or apikeys.active_id(provider)
        self.key_choice.blockSignals(True)
        self.key_choice.clear()
        for k in keys:
            self.key_choice.addItem(k.label, k.id)
        if not keys:
            self.key_choice.addItem(
                _("No saved keys") if info.requires_key else _("Not required"), None
            )
        self.key_choice.setCurrentIndex(max(0, self.key_choice.findData(select)))
        self.key_choice.blockSignals(False)
        self.key_choice.setEnabled(bool(keys))
        self.key_rename.setEnabled(bool(keys))
        self.key_remove.setEnabled(bool(keys))
        if not secrets.secrets_available():  # Linux without a Secret Service
            hint = _memory_only_keys()
        elif len(keys) > 1:
            hint = _(
                "The selected key is the one used for questions. Keys are kept in the system keyring."
            )
        else:
            hint = ""
        self.key_hint.setText(hint)

    def _provider_changed(self, *_args, initial: bool = False) -> None:
        info = PROVIDERS[self.provider.currentData()]
        self._fill_keys()
        self.model.clear()
        self.model.addItems(list(info.suggested_models))
        saved = settings.get(settings.LLM_MODEL, "") if initial else ""
        self.model.setCurrentText(saved or info.default_model)
        self.base_url.setPlaceholderText(info.base_url or _("Default endpoint"))
        if not initial:
            self.base_url.clear()
        self.effort.setEnabled(info.kind == "anthropic")
        # A local server is checked right away: its model list is the installed models,
        # so the box fills from /v1/models; an unreachable daemon falls back to the
        # suggestions above and LSA keeps answering as always.
        if not info.requires_key:
            self.model.setEditable(True)
            self._liveness()

    def _liveness(self) -> None:
        cfg, key = self._llm_settings(), self._key_for_test()
        self.ai_status.setText(_("Looking for the local server…"))

        def done(models: list[str]) -> None:
            if not models:
                self.ai_status.setText(_("The local server answered but has no models installed."))
                return
            self.model.clear()
            self.model.addItems(models)
            self.model.setCurrentText(models[0])
            self.ai_status.setText(
                n_("{n} model installed.", "{n} models installed.", len(models)).format(
                    n=len(models)
                )
            )

        run_task(
            list_models,
            cfg,
            key,
            3.0,
            on_done=done,
            on_error=lambda _msg: self.ai_status.setText(
                _(
                    "The local server isn't reachable. Start it and press Refresh list; "
                    "until then pick a model by hand or type one."
                )
            ),
        )

    def _llm_settings(self) -> LLMSettings:
        return LLMSettings(
            provider=self.provider.currentData(),
            model=self.model.currentText().strip(),
            base_url=self.base_url.text().strip(),
            effort=self.effort.currentData(),
        )

    def _key_for_test(self) -> str | None:
        key_id = self.key_choice.currentData()
        return apikeys.get_key(self.provider.currentData(), key_id) if key_id else None

    def _open_key_page(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl(PROVIDERS[self.provider.currentData()].key_url))

    def _add_key(self) -> None:
        provider = self.provider.currentData()
        info = PROVIDERS[provider]
        count = len(apikeys.list_keys(provider)) + 1
        name, ok = QInputDialog.getText(
            self,
            _("Add key"),
            _("A name to recognise this key by:"),
            text=_("Key {number}").format(number=count),
        )
        if not ok:
            return
        value, ok = QInputDialog.getText(
            self,
            _("Add key"),
            _("Paste your {label} API key:").format(label=info.label),
            QLineEdit.EchoMode.Password,
        )
        if not ok or not value.strip():
            return
        try:
            profile = apikeys.add_key(provider, name, value)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, _("API key"), str(exc))
            return
        self._fill_keys(profile.id)
        self.ai_status.setText(
            _("Key “{name}” saved on this computer.").format(name=profile.label)
            if secrets.secrets_available()
            else _memory_only_keys()
        )

    def _rename_key(self) -> None:
        provider, key_id = self.provider.currentData(), self.key_choice.currentData()
        if not key_id:
            return
        name, ok = QInputDialog.getText(
            self, _("Rename key"), _("Name:"), text=self.key_choice.currentText()
        )
        if ok and name.strip():
            apikeys.rename_key(provider, key_id, name)
            self._fill_keys(key_id)

    def _remove_key(self) -> None:
        provider, key_id = self.provider.currentData(), self.key_choice.currentData()
        if not key_id:
            return
        name = self.key_choice.currentText()
        if (
            QMessageBox.question(
                self,
                _("Delete key"),
                _("Delete the key “{name}” from this computer?").format(name=name),
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        try:
            apikeys.delete_key(provider, key_id)
        except OSError as exc:
            QMessageBox.warning(self, _("API key"), str(exc))
            return
        self._fill_keys()
        self.ai_status.setText(_("Key “{name}” deleted from this computer.").format(name=name))

    def _test(self) -> None:
        cfg, key = self._llm_settings(), self._key_for_test()
        self.ai_status.setText(_("Testing…"))
        run_task(
            test_connection,
            cfg,
            key,
            on_done=self.ai_status.setText,
            on_error=lambda msg: self.ai_status.setText(_("Failed: {error}").format(error=msg)),
        )

    def _refresh_models(self) -> None:
        cfg, key = self._llm_settings(), self._key_for_test()
        current = self.model.currentText()

        def done(models: list[str]) -> None:
            self.model.clear()
            self.model.addItems(models)
            self.model.setCurrentText(current)
            self.ai_status.setText(
                n_("{n} model available.", "{n} models available.", len(models)).format(
                    n=len(models)
                )
            )

        run_task(
            list_models,
            cfg,
            key,
            on_done=done,
            on_error=lambda msg: self.ai_status.setText(_("Failed: {error}").format(error=msg)),
        )

    def _mcp(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "ZettelApp includes a Model Context Protocol (MCP) server, so assistants such as "
                    "Claude Desktop or Claude Code can search and read your vault. It works only while "
                    "ZettelApp is open and the MCP switch in the status bar is on. The switch is off "
                    "whenever ZettelApp starts, and the server stops as soon as you switch it off or "
                    "close ZettelApp. Turn the switch on before you start your MCP client, or reconnect "
                    "ZettelApp in the client afterwards. The server talks over standard input/output "
                    "(no network port) and is read-only unless you allow changes below."
                ),
                "caption",
                wrap=True,
            )
        )
        self.mcp_writes = QCheckBox(_("Allow MCP clients to create notes and links"))
        self.mcp_writes.setChecked(settings.get(settings.MCP_ALLOW_WRITES))
        self.mcp_writes.toggled.connect(self._update_mcp_snippets)
        lay.addWidget(self.mcp_writes)
        self.mcp_review = QCheckBox(_("Hold their changes for my approval (Activity ▸ To approve)"))
        self.mcp_review.setChecked(settings.get(settings.MCP_REVIEW_WRITES))
        self.mcp_review.setEnabled(self.mcp_writes.isChecked())
        self.mcp_writes.toggled.connect(self.mcp_review.setEnabled)
        review_row = QHBoxLayout()
        review_row.addSpacing(24)  # it belongs to the option above
        review_row.addWidget(self.mcp_review)
        review_row.addStretch(1)
        lay.addLayout(review_row)
        lay.addWidget(label("Claude Desktop (claude_desktop_config.json)", "section"))
        self.mcp_json = QPlainTextEdit()
        self.mcp_json.setReadOnly(True)
        self.mcp_json.setAccessibleName("Claude Desktop (claude_desktop_config.json)")
        self.mcp_json.setFixedHeight(150)
        lay.addWidget(self.mcp_json)
        row = QHBoxLayout()
        row.addWidget(
            link_button(
                _("Copy"), lambda: QGuiApplication.clipboard().setText(self.mcp_json.toPlainText())
            )
        )
        row.addWidget(link_button(_("Add to Claude Desktop…"), self._install_claude_desktop))
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(label("Claude Code", "section"))
        self.mcp_cli = QLineEdit()
        self.mcp_cli.setReadOnly(True)
        self.mcp_cli.setAccessibleName("Claude Code")
        lay.addWidget(self.mcp_cli)
        lay.addWidget(
            link_button(
                _("Copy"), lambda: QGuiApplication.clipboard().setText(self.mcp_cli.text())
            ),
            0,
            Qt.AlignmentFlag.AlignLeft,
        )
        self._update_mcp_snippets()

    def _mcp_entry(self) -> dict:
        command, args, env = mcp_command(
            self.window.vault.folder if self.window.vault else None, self.mcp_writes.isChecked()
        )
        entry = {"command": command, "args": args}
        if env:
            entry["env"] = env
        return entry

    def _update_mcp_snippets(self) -> None:
        entry = self._mcp_entry()
        self.mcp_json.setPlainText(json.dumps({"mcpServers": {"zettelapp": entry}}, indent=2))
        quoted = " ".join(f'"{a}"' if " " in a else a for a in [entry["command"], *entry["args"]])
        env = "".join(f" -e {k}={v}" for k, v in entry.get("env", {}).items())
        self.mcp_cli.setText(f"claude mcp add zettelapp{env} -- {quoted}")

    def _install_claude_desktop(self) -> None:
        path = claude_desktop_config_path()
        if (
            QMessageBox.question(
                self,
                _("Add to Claude Desktop"),
                _(
                    "Add the ZettelApp MCP server to\n{path}?\n\nA backup of the current file is saved next to it. Restart Claude Desktop afterwards."
                ).format(path=path),
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        try:
            config = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            if not isinstance(config, dict):
                raise ValueError(_("The existing configuration is not a JSON object."))
            config = _merge_mcp_entry(config, self._mcp_entry())
            if path.exists():
                shutil.copy2(path, path.with_suffix(".json.bak"))
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(config, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self,
                _("Add to Claude Desktop"),
                _("Could not update the configuration: {error}").format(error=exc),
            )
            return
        QMessageBox.information(
            self, _("Add to Claude Desktop"), _("Done. Restart Claude Desktop to load ZettelApp.")
        )

    def _anki(self, lay: QVBoxLayout) -> None:
        form = QFormLayout()
        self.anki_port = QSpinBox()
        self.anki_port.setRange(1024, 65535)
        self.anki_port.setValue(settings.get(settings.ANKI_PORT))
        form.addRow(_("AnkiConnect port"), self.anki_port)
        self.anki_deck = QLineEdit(settings.get(settings.ANKI_DECK))
        form.addRow(_("Default deck"), self.anki_deck)
        lay.addLayout(form)
        lay.addWidget(
            label(
                _("ZettelApp only connects to AnkiConnect on this computer (127.0.0.1)."),
                "caption",
                wrap=True,
            )
        )

    def _zotero(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "Cite Zotero items in notes (Insert ▸ Zotero Reference) and create literature notes linked to them. "
                    "ZettelApp reads your library through Zotero's local API, which never leaves this computer and is "
                    "read-only. Turn it on in Zotero 7 or later: Settings ▸ Advanced ▸ “Allow other applications on this "
                    "computer to communicate with Zotero”. Clicking a zotero:// link opens the item or PDF in Zotero."
                ),
                "caption",
                wrap=True,
            )
        )
        form = QFormLayout()
        self.zotero_port = QSpinBox()
        self.zotero_port.setRange(1024, 65535)
        self.zotero_port.setValue(settings.get(settings.ZOTERO_PORT))
        form.addRow(_("Zotero port"), self.zotero_port)
        lay.addLayout(form)
        test = QPushButton(_("Test connection"))
        test.setIcon(icons.icon("check"))
        self.zotero_status = label("", "secondary", wrap=True)
        test.clicked.connect(self._test_zotero)
        row = QHBoxLayout()
        row.addWidget(test)
        row.addWidget(self.zotero_status, 1)
        lay.addLayout(row)

    def _test_zotero(self) -> None:
        from zettelapp.core.zotero import ZoteroClient

        self.zotero_status.setText(_("Testing…"))
        run_task(
            lambda: ZoteroClient(self.zotero_port.value()).search("", limit=1),
            on_done=lambda items: self.zotero_status.setText(_("Connected to Zotero.")),
            on_error=lambda msg: self.zotero_status.setText(msg),
        )

    def _integration(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "Register zettelapp:// links so that links on Anki cards (and elsewhere) open the "
                    "matching note. Your installer or package does this for you; use this for the "
                    "portable version or when running from source. Only “open note” links are accepted."
                ),
                "caption",
                wrap=True,
            )
        )
        self.protocol_status = label("", "secondary")
        lay.addWidget(self.protocol_status)
        row = QHBoxLayout()
        register = QPushButton(_("Register links"))
        register.clicked.connect(
            lambda: (platforms.current().register_links(), self._update_protocol())
        )
        unregister = QPushButton(_("Remove registration"))
        unregister.clicked.connect(
            lambda: (platforms.current().unregister_links(), self._update_protocol())
        )
        row.addWidget(register)
        row.addWidget(unregister)
        row.addStretch(1)
        lay.addLayout(row)
        if platforms.current().packaged():  # the package's manifest registers them
            register.setEnabled(False)
            unregister.setEnabled(False)
        self._update_protocol()

    def _update_protocol(self) -> None:
        if platforms.current().packaged():
            self.protocol_status.setText(_("Registered by the ZettelApp package."))
            return
        command = platforms.current().links_command()
        self.protocol_status.setText(
            _("Registered: {command}").format(command=command) if command else _("Not registered.")
        )

    def _backups(self, lay: QVBoxLayout) -> None:
        self.backup_on = QCheckBox(_("Back up the vault database once a day when it is opened"))
        self.backup_on.setChecked(settings.get(settings.BACKUP_ENABLED))
        lay.addWidget(self.backup_on)
        form = QFormLayout()
        self.backup_keep = QSpinBox()
        self.backup_keep.setRange(1, 100)
        self.backup_keep.setValue(settings.get(settings.BACKUP_KEEP))
        form.addRow(_("Keep the newest"), self.backup_keep)
        lay.addLayout(form)
        lay.addWidget(
            label(
                _(
                    "Backups are stored in {folder}. Images are content-addressed and are never deleted automatically."
                ).format(folder=backups_dir()),
                "caption",
                wrap=True,
            )
        )
        row = QHBoxLayout()
        now = QPushButton(_("Back up now"))
        now.clicked.connect(self.window.backup_now)
        folder = QPushButton(_("Open backups folder"))
        folder.clicked.connect(lambda: platforms.current().reveal(backups_dir()))
        row.addWidget(now)
        row.addWidget(folder)
        row.addStretch(1)
        lay.addLayout(row)

        lay.addSpacing(12)
        lay.addWidget(label(_("History"), "section"))
        lay.addWidget(
            label(
                _(
                    "Every change to your notes is kept in the vault: every version for 30 days, "
                    "then the first of each day, and past a year the first of each week. Deleting "
                    "a note for good, from the trash, deletes its history too. Edit ▸ Note History… "
                    "shows a note's versions."
                ),
                "caption",
                wrap=True,
            )
        )
        clear = QPushButton(_("Clear History…"))
        clear.setEnabled(self.window.vault is not None)
        clear.clicked.connect(self._clear_history)
        row = QHBoxLayout()
        row.addWidget(clear)
        row.addStretch(1)
        lay.addLayout(row)

    def _clear_history(self) -> None:
        vault = self.window.vault
        if vault is None:
            return
        answer = QMessageBox.question(
            self,
            _("Clear History…").rstrip("…"),
            _("Forget the history of every note in this vault? This can't be undone."),
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        vault.clear_history()
        self.window.statusBar().showMessage(_("History cleared."), 5000)

    # --- apply --------------------------------------------------------------

    def apply(self) -> bool:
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
        if self.language.currentData() != self._language_before:
            settings.put(settings.UI_LANGUAGE, self.language.currentData())
            self._language_before = self.language.currentData()
            QMessageBox.information(
                self,
                _("Language"),
                _("Restart ZettelApp to apply the new language."),
            )
        settings.put(settings.EDITOR_FONT_SIZE, self.font_size.value())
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
        base_url = self.base_url.text().strip()
        if base_url:
            from zettelapp.core.llm import validate_base_url

            try:
                validate_base_url(base_url)
            except LLMError as exc:
                QMessageBox.warning(self, _("Endpoint"), str(exc))
                return False
        settings.put(settings.LLM_BASE_URL, base_url)
        key_id = self.key_choice.currentData()
        if key_id:
            apikeys.set_active(self.provider.currentData(), key_id)
        vault = self.window.vault
        if vault is not None and not self._save_link_types(vault):
            return False
        self.window.settings_changed()
        return True

    def accept(self) -> None:
        if self.apply():
            super().accept()
