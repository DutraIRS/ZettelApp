"""Tools ▸ Options ▸ AI assistant."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from zettelapp import settings
from zettelapp.core import apikeys, secrets
from zettelapp.core.llm import EFFORTS, PROVIDERS, LLMSettings, list_models, test_connection
from zettelapp.i18n import N_, _, n_
from zettelapp.ui import icons
from zettelapp.ui.widgets import label, link_button
from zettelapp.ui.workers import run_task

# The answer effort Claude may take (core.llm.EFFORTS), as the Options page names it.
EFFORT_LABELS = {
    "low": N_("Low"),
    "medium": N_("Medium"),
    "high": N_("High"),
    "xhigh": N_("Extra high"),
    "max": N_("Max"),
}


def _memory_only_keys() -> str:
    """Where keys would be saved, when Linux has no Secret Service to keep them."""
    return _("No system keyring was found, so keys are kept only until ZettelApp closes.")


class AiPage:
    """The AI assistant page of OptionsDialog."""

    def _ai(self, lay: QVBoxLayout) -> None:
        lay.addWidget(
            label(
                _(
                    "Connect an AI provider to ask questions about your notes (Ask "
                    "page). Keys are stored "
                    "in the system keyring, never in plain files. You can save several "
                    "keys per provider and pick the one to use. Only your question and "
                    "the "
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
                "The selected key is the one used for questions. Keys are kept in the "
                "system keyring."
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
