"""Tools ▸ Options ▸ Tag ontology."""

from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout

from zettelapp.i18n import _
from zettelapp.ui.dialogs import TagOntologyPanel
from zettelapp.ui.widgets import label


class OntologyPage:
    """The Tag ontology page of OptionsDialog."""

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
