"""Tools ▸ Options ▸ Link suggestions."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QMessageBox,
    QSlider,
    QSpinBox,
    QVBoxLayout,
)

from zettelapp import settings
from zettelapp.core.suggest import FEATURES
from zettelapp.i18n import _, n_
from zettelapp.ui.widgets import label, link_button


class SuggestionsPage:
    """The Link suggestions page of OptionsDialog."""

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
                    "Dismissed suggestions will be suggested again and stop counting as "
                    "negative examples. Continue?"
                ),
            )
            == QMessageBox.StandardButton.Yes
        ):
            self.window.vault.reset_feedback()
