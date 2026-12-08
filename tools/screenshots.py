"""Render screenshots of the real app (offscreen) for the website and docs.

Run with:  python tools/screenshots.py [output-folder] [--icon-theme NAME]
Settings and local data (backups, caches) go to a temporary folder, so your own
preferences and data are untouched. On Linux, --icon-theme picks the icon theme whose
symbolic icons replace the bundled Fluent ones (e.g. Adwaita); QT_SCALE_FACTOR renders
at another scaling.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TMP = Path(tempfile.mkdtemp(prefix="zettelapp-shots-"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if sys.platform == "win32":  # the offscreen platform finds no system fonts by itself there
    os.environ.setdefault(
        "QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")
    )
os.environ["ZETTELAPP_SETTINGS_FILE"] = str(TMP / "settings.ini")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
os.environ["XDG_DATA_HOME"] = str(TMP / "local")  # Linux: backups and indexes,
os.environ["XDG_CACHE_HOME"] = str(TMP / "cache")  # generated images

from PySide6.QtCore import QEventLoop, QLocale, QThreadPool, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from tools.demo_vault import build_demo  # noqa: E402
from zettelapp import settings  # noqa: E402
from zettelapp.core.storage import Vault  # noqa: E402
from zettelapp.ui import theme  # noqa: E402


def settle(app: QApplication, ms: int = 400, window=None) -> None:
    for _ in range(3):
        QThreadPool.globalInstance().waitForDone(20000)
        if window is not None:
            window.suggestions.pool.waitForDone(20000)
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        app.processEvents()


DEFAULT_ACCENT = {"light": "#005fb8", "dark": "#60cdff"}  # Windows' default blue


def use_default_accent() -> None:
    """Screenshots show the default Windows blue, whatever this desktop's accent colour: every
    accent reader in theme (Windows registry, GNOME, KDE, the XDG portal...) answers "none"."""
    for name in dir(theme):
        # Readers of the desktop's colour only: _with_accent builds a theme from a colour.
        if name.endswith("_accent") and name != "_with_accent" and callable(getattr(theme, name)):
            setattr(theme, name, lambda *args, **kwargs: None)


def main() -> None:
    use_default_accent()
    args = sys.argv[1:]
    icon_theme = None
    if "--icon-theme" in args:
        at = args.index("--icon-theme")
        icon_theme = args[at + 1]
        del args[at : at + 2]
    out = Path(args[0]) if args else ROOT / "website" / "assets" / "screenshots"
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication([sys.argv[0], *args])
    if icon_theme is not None:
        from PySide6.QtGui import QIcon

        QIcon.setThemeName(icon_theme)
    # Dates as an English reader sees them, whatever this computer's own language.
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    vault_dir = TMP / "Demo vault"
    vault = Vault.open(vault_dir)
    ids = build_demo(vault)
    vault.close()

    from zettelapp.ui.main_window import MainWindow

    for mode in ("light", "dark"):
        settings.put(settings.THEME, mode)
        theme.apply_theme(app, mode)
        if theme.current().accent != DEFAULT_ACCENT[mode]:
            raise SystemExit(f"The desktop's accent colour reached the {mode} screenshots.")
        window = MainWindow()
        window.resize(1440, 900)
        window.show()
        window.open_vault(vault_dir)
        window.status_vault.setText(  # never publish a real local path
            r"C:\Users\you\Documents\ZettelApp"
            if sys.platform == "win32"
            else "/home/you/Documents/ZettelApp"
        )
        window.open_note(ids["Spaced repetition"])
        window.editor.set_view_mode(1)
        settle(app, 900, window)
        window.grab().save(str(out / f"notes-{mode}.png"))

        window.editor.tabs.setCurrentIndex(1)
        window.editor.mindmap.fit()
        settle(app)
        window.grab().save(str(out / f"mindmap-{mode}.png"))
        window.editor.tabs.setCurrentIndex(0)

        window.show_page(1)
        settle(app, 600)
        window.graph.view2d.select(ids["Spaced repetition"])  # shows its typed links, labelled
        settle(app, 300)
        window.grab().save(str(out / f"graph-{mode}.png"))
        window.graph.view2d.select(None)
        window.graph.color_by.setCurrentIndex(1)  # k-means clusters
        settle(app, 600)
        window.grab().save(str(out / f"graph-clusters-{mode}.png"))
        window.graph.dim_group.button(1).click()  # 3D
        settle(app, 600)
        window.grab().save(str(out / f"graph-3d-{mode}.png"))
        window.graph.dim_group.button(0).click()
        window.graph.color_by.setCurrentIndex(0)

        window.show_page(2)
        settle(app, 800)
        window.grab().save(str(out / f"insights-{mode}.png"))
        window.show_page(3)
        settle(app)
        window.grab().save(str(out / f"review-{mode}.png"))
        window.review.mode_combo.setCurrentIndex(1)
        window.review.start_quiz()
        settle(app)
        window.grab().save(str(out / f"quiz-{mode}.png"))
        window.review.finish()
        window.show_page(4)
        window.ask.question.setPlainText("How do spacing and retrieval work together?")
        window.ask.answer.set_renderer(window.ask._renderer())
        sources = (
            "Spaced repetition",
            "Active recall",
            "Illusion of competence",
            "Forgetting curve",
        )
        window.ask.show_sources([window.vault.get_note(ids[title]) for title in sources])
        window.ask.answer.show_markdown(
            "Spacing and retrieval reinforce each other. **Spaced repetition** schedules "
            "reviews just before "
            f"forgetting [[{ids['Spaced repetition']}]], and each review is an act of "
            f"**active recall** "
            f"[[{ids['Active recall']}]], which strengthens memory more than rereading "
            f"[[{ids['Illusion of competence']}]]. The forgetting curve flattens after "
            f"each successful "
            f"retrieval [[{ids['Forgetting curve']}]]."
        )
        window.ask.copy_button.setEnabled(True)  # as after a real answer
        window.ask.save_button.setEnabled(True)
        settle(app)
        window.grab().save(str(out / f"ask-{mode}.png"))
        window.close()
        settle(app, 200)
    print("Screenshots written to", out)


if __name__ == "__main__":
    main()
