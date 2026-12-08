"""Semantic search: the model, the index and its progress."""

from __future__ import annotations

from zettelapp import settings
from zettelapp.core.embeddings import model_installed
from zettelapp.i18n import _


class SemanticMixin:
    """Semantic search: the model, the index and its progress. A part of MainWindow."""

    def _semantic_active(self) -> bool:
        return settings.get(settings.SEARCH_SEMANTIC_ENABLED) and model_installed(
            self.semantic.root
        )

    def _semantic_search(self, words: str) -> None:
        if self.vault is not None and self._semantic_active():
            self.semantic.search(self.vault.vault_id, words)

    def _vault_changed(self, kind: str) -> None:
        if kind == "notes":
            self.semantic_timer.start()
        if kind in ("notes", "links"):
            self.counts_timer.start()

    def _sync_semantic_index(self) -> None:
        if (
            self.vault is not None
            and self._semantic_active()
            and settings.get(settings.SEARCH_SEMANTIC_INDEXING)
        ):
            self.semantic.sync(self.vault.folder)

    def _configure_semantic(self) -> None:
        threads = settings.get(settings.SEARCH_SEMANTIC_THREADS)
        if not self._semantic_active() or threads != self.semantic.threads:
            self.semantic.cancel_sync()
            self.semantic.release()
        self.semantic.threads = threads
        self.list.forget_semantic_scores()
        self.semantic_timer.start()

    def _semantic_indexing(self, done: int, total: int) -> None:
        if total >= 10:  # a single edited note is no news
            self.statusBar().showMessage(
                _("Indexing notes for semantic search: {done} of {total}").format(
                    done=done, total=total
                ),
                3000,
            )

    def set_up_semantic_search(self) -> None:
        """Finish what the installer's "Set up semantic search" option asked for."""
        if not settings.get(settings.SEARCH_SEMANTIC_SET_UP):
            return
        if model_installed(self.semantic.root):
            settings.put(settings.SEARCH_SEMANTIC_SET_UP, False)
            settings.put(settings.SEARCH_SEMANTIC_ENABLED, True)
            self._configure_semantic()
        elif not self.semantic.is_downloading:
            self.semantic.download()

    def _semantic_downloaded(self, error: str) -> None:
        if not error and settings.get(settings.SEARCH_SEMANTIC_SET_UP):
            self.set_up_semantic_search()  # a failed download is tried again at the next start
        self.statusBar().showMessage(error or _("The language model is ready."), 6000)
        self.semantic_timer.start()

    def _semantic_failed(self, error: str) -> None:
        self.statusBar().showMessage(_("Semantic search failed: {error}").format(error=error), 8000)
