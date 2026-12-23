"""The export scope, export and import."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from zettelapp import platforms, settings
from zettelapp.core.export import export as run_export
from zettelapp.core.graph import subgraph
from zettelapp.core.importer import import_path
from zettelapp.core.storage import Vault
from zettelapp.i18n import _, n_
from zettelapp.paths import documents_dir
from zettelapp.ui.dialogs import ExportDialog
from zettelapp.ui.widgets import plain, run_dialog
from zettelapp.ui.workers import run_task


def _preset_export_dialog(dialog: ExportDialog, fmt: str | None, fixed_notes: bool) -> None:
    """Pick *fmt* in the export dialog, and lock its scope when the notes are already chosen."""
    if fmt:
        for button in dialog.group.buttons():
            if button.property("fmt") == fmt:
                button.setChecked(True)
    if fixed_notes:
        dialog.scope.setEnabled(False)


def _export_summary(result) -> str:
    """The notice after an export: “Exported 3 notes, 2 links, 1 flashcard”."""
    items = [
        n_("{n} note", "{n} notes", result.notes).format(n=result.notes),
        n_("{n} link", "{n} links", result.links).format(n=result.links),
    ]
    if result.cards:
        items.append(n_("{n} flashcard", "{n} flashcards", result.cards).format(n=result.cards))
    return _("Exported {items}").format(items=", ".join(items))


class TransferMixin:
    """The export scope, export and import. A part of MainWindow."""

    def resolve_scope(self, mode: str, depth: int, tag: str | None) -> set[str]:
        if self.vault is None:
            return set()
        if mode == "subgraph" and self.current_note_id():
            return subgraph([self.current_note_id()], self.vault.all_links(), depth)
        if mode == "tag" and tag:
            return self.vault.notes_with_tags([tag])
        return {n.id for n in self.vault.all_notes()}

    def export_dialog(
        self, scope: str = "all", fmt: str | None = None, preset: set[str] | None = None
    ) -> None:
        if self.vault is None:
            return
        self.editor.flush()
        resolve = (lambda *_unused: set(preset)) if preset else self.resolve_scope
        dialog = ExportDialog(
            self.vault,
            self.current_note_id(),
            resolve,
            self,
            initial_scope=scope if self.current_note_id() or scope != "subgraph" else "all",
        )
        _preset_export_dialog(dialog, fmt, bool(preset))
        if not run_dialog(dialog):
            return
        dest = dialog.destination()
        if dest is None:
            return
        ids, kind, folder = dialog.note_ids(), dialog.fmt(), self.vault.folder
        deck = settings.get(settings.ANKI_DECK)
        self.statusBar().showMessage(_("Exporting…"))

        def work():
            reader = Vault.open(folder, readonly=True)  # own connection for this thread
            try:
                return run_export(reader, kind, ids, dest, deck_name=deck)
            finally:
                reader.close()

        def done(result) -> None:
            self.notify_file(result.path, _export_summary(result))

        run_task(
            work,
            on_done=done,
            on_error=lambda msg: QMessageBox.warning(self, _("Export failed"), plain(msg)),
        )

    def import_dialog(self) -> None:
        path, _unused = QFileDialog.getOpenFileName(
            self,
            _("Import"),
            str(documents_dir()),
            _(
                "Supported files (*.zip *.json *.md *.enex *.apkg *.colpkg);;ZettelApp archive "
                "or Markdown (*.zip);;"
                "JSON (*.json);;Markdown (*.md);;Evernote export (*.enex);;"
                "Anki deck or collection (*.apkg *.colpkg)"
            ),
        )
        if path and Path(path).suffix.lower() in (".apkg", ".colpkg"):
            self._import_anki(path)
        elif path:
            self._import(path)

    def _import_anki(self, path: str) -> None:
        """Ask what the Anki package's notes and cards become, then import it."""
        from zettelapp.core.anki_import import summarize
        from zettelapp.core.anki_package import open_package
        from zettelapp.ui.anki_dialog import AnkiImportDialog

        if self.vault is None:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            package = open_package(path)
        except (ValueError, OSError) as exc:  # or UnsafeInputError
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, _("Import failed"), plain(str(exc)))
            return
        with package:
            summary = summarize(package)
            QApplication.restoreOverrideCursor()
            if not summary["notes"]:
                QMessageBox.information(
                    self, _("Import from Anki"), _("This Anki package holds no notes.")
                )
                return
            dialog = AnkiImportDialog(self, package, summary)
            if run_dialog(dialog) != AnkiImportDialog.DialogCode.Accepted:
                return
            options = dialog.options
        self._import(path, options)

    def import_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, _("Import a folder of Markdown files"), str(documents_dir())
        )
        if folder:
            self._import(folder)

    def _import(self, path: str, anki=None) -> None:
        """Import a file or folder; *anki*, what an Anki package becomes (AnkiOptions)."""
        if self.vault is None:
            return
        self.editor.flush()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        failure = ""
        try:
            result = import_path(self.vault, path, anki)
        except (ValueError, OSError) as exc:  # or UnsafeInputError
            failure = str(exc)
        finally:
            QApplication.restoreOverrideCursor()  # whatever happened
        if failure:
            QMessageBox.warning(self, _("Import failed"), plain(failure))
            return
        self.list.refresh()
        self.list.refresh_tags()
        self._update_counts()
        self.suggestions.invalidate()
        self.graph.invalidate()
        items = [
            n_("{n} note", "{n} notes", result.notes).format(n=result.notes),
            n_("{n} link", "{n} links", result.links).format(n=result.links),
            n_("{n} flashcard", "{n} flashcards", result.cards).format(n=result.cards),
            n_("{n} image", "{n} images", result.images).format(n=result.images),
        ]
        text = _("Imported {items}.").format(items=", ".join(items))
        if result.skipped:
            text += " " + n_(
                "{n} unchanged note was skipped.",
                "{n} unchanged notes were skipped.",
                result.skipped,
            ).format(n=result.skipped)
        if result.warnings:
            skipped = "\n• ".join(result.warnings[:15])
            QMessageBox.information(
                self,
                _("Import finished"),
                f"{text}\n\n" + _("Some items were skipped:") + f"\n• {skipped}",
            )
        else:
            self.info.show_message(text, "success")

    def notify_file(self, path, text: str) -> None:
        self.statusBar().clearMessage()
        self.info.show_message(
            f"{text}: {Path(path).name}",
            "success",
            _("Show in folder"),
            lambda: platforms.current().reveal(path),
        )
