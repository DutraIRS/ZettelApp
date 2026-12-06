"""Capture the real app, offscreen, as the shots of the presentation video.

Run with the app's environment:  python videos/capture.py

It drives ZettelApp on the demo vault (tools/demo_vault.py) the way a person would (a new
note typed letter by letter, a suggested link accepted, the 3D graph turning...) and saves
every frame at twice the window's size, with the rectangle of each widget the video
points at. Settings and data go to a temporary folder: your own are untouched.

Output: videos/build/shots/<shot>/NNNN.png and <shot>/shot.json
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
# "en" (the original) or a translation (see storyboard.py); Spanish shots and the vault
# content below come from that variable.
LOCALE = os.environ.get("ZETTELAPP_VIDEO_LOCALE", "en")
OUT = HERE / "build" / "shots" if LOCALE == "en" else HERE / "build" / "shots" / LOCALE
TMP = Path(tempfile.mkdtemp(prefix="zettelapp-video-"))
WIDTH, HEIGHT, DPR = 1440, 900, 2

# A screen big enough for the window and its popups (in device pixels: Qt's scale factor
# halves it to 1920 x 1200), drawn at twice the pixel density.
(TMP / "screen.json").write_text(
    json.dumps(
        {
            "screens": [
                {
                    "name": "video",
                    "x": 0,
                    "y": 0,
                    "width": 1920 * DPR,
                    "height": 1200 * DPR,
                    "logicalDpi": 96,
                    "logicalBaseDpi": 96,
                }
            ]
        }
    ),
    encoding="utf-8",
)
# Qt splits the platform string at colons, so the path must not have a drive letter:
# give it relative to the working folder (and work from the temporary one if need be).
try:
    _screen = os.path.relpath(TMP / "screen.json")
except ValueError:  # another drive
    os.chdir(TMP)
    _screen = "screen.json"
os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={Path(_screen).as_posix()}"
os.environ["QT_SCALE_FACTOR"] = str(DPR)
if sys.platform == "win32":
    os.environ.setdefault(
        "QT_QPA_FONTDIR", str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts")
    )
os.environ["ZETTELAPP_SETTINGS_FILE"] = str(TMP / "settings.ini")
os.environ["LOCALAPPDATA"] = str(TMP / "local")
os.environ["XDG_DATA_HOME"] = str(TMP / "local")
os.environ["XDG_CACHE_HOME"] = str(TMP / "cache")

from PySide6.QtCore import (  # noqa: E402
    QEventLoop,
    QLocale,
    QPoint,
    QRect,
    QRectF,
    Qt,
    QThreadPool,
    QTimer,
)
from PySide6.QtGui import QColor, QImage, QPainter  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractButton,
    QApplication,
    QLabel,
    QToolTip,
    QWidget,
)

from tools.demo_vault import build_demo  # noqa: E402
from tools.screenshots import use_default_accent  # noqa: E402
from zettelapp import i18n, settings  # noqa: E402
from zettelapp.core.storage import Vault  # noqa: E402
from zettelapp.ui import theme  # noqa: E402

if LOCALE != "en":
    sys.path.insert(0, str(HERE))
    if LOCALE == "es":
        from demo_vault_es import build_demo_es as build_demo  # noqa: E402
    elif LOCALE == "pt":
        from demo_vault_pt import build_demo_pt as build_demo  # noqa: E402
    elif LOCALE == "fr":
        from demo_vault_fr import build_demo_fr as build_demo  # noqa: E402

# What gets typed on screen, and which demo notes the shots open, per locale.
CONTENT = {
    "en": {
        "new_title": "The testing effect",
        "new_body": (
            "Testing yourself beats **rereading**. Every time you *recall* an idea, "
            "the memory gets stronger."
        ),
        "new_link": "\n\nsupports:: [[Act",
        "completion": "Active recall",
        "question": "How do spacing and retrieval work together?",
        "spaced": "Spaced repetition",
        "recall": "Active recall",
        "illusion": "Illusion of competence",
        "forgetting": "Forgetting curve",
        "answer": (
            "Spacing and retrieval reinforce each other. **Spaced repetition** schedules "
            "reviews just before "
            "forgetting [[{spaced}]], and each review is an act of **active recall** "
            "[[{recall}]], which strengthens memory more than rereading "
            "[[{illusion}]]. The forgetting curve flattens after each successful "
            "retrieval [[{forgetting}]]."
        ),
    },
    "es": {
        "new_title": "El efecto del autoexamen",
        "new_body": (
            "Examinarte supera la **relectura**. Cada vez que *recuerdas* una idea, "
            "la memoria se fortalece."
        ),
        "new_link": "\n\nsupports:: [[Rec",
        "completion": "Recuerdo activo",
        "question": "¿Cómo funcionan juntos el espaciado y la recuperación?",
        "spaced": "Repetición espaciada",
        "recall": "Recuerdo activo",
        "illusion": "Ilusión de competencia",
        "forgetting": "Curva del olvido",
        "answer": (
            "El espaciado y la recuperación se refuerzan mutuamente. La **repetición "
            "espaciada** programa los "
            "repasos justo antes del olvido [[{spaced}]], y cada repaso es un acto de "
            "**recuerdo activo** "
            "[[{recall}]], que fortalece la memoria más que la relectura "
            "[[{illusion}]]. La curva del olvido se aplana tras cada recuperación "
            "lograda [[{forgetting}]]."
        ),
    },
    "pt": {
        "new_title": "O efeito do autoexame",
        "new_body": (
            "Se testar supera a **releitura**. Cada vez que você *recorda* uma ideia na "
            "prática de recuperação, a memória fica mais forte."
        ),
        "new_link": "\n\nsupports:: [[Recu",
        "completion": "Recuperação ativa",
        "question": "Como o espaçamento e a recuperação funcionam juntos?",
        "spaced": "Repetição espaçada",
        "recall": "Recuperação ativa",
        "illusion": "Ilusão de competência",
        "forgetting": "Curva do esquecimento",
        "answer": (
            "O espaçamento e a recuperação se reforçam mutuamente. A **repetição "
            "espaçada** agenda as revisões "
            "pouco antes do esquecimento [[{spaced}]], e cada revisão é um ato de "
            "**recuperação ativa** "
            "[[{recall}]], que fortalece a memória mais do que a releitura "
            "[[{illusion}]]. A curva do esquecimento se achata após cada recuperação "
            "bem-sucedida [[{forgetting}]]."
        ),
    },
    "fr": {
        "new_title": "L'effet de l'auto-test",
        "new_body": (
            "Se tester surmonte la **relecture**. Chaque fois que vous *rappelez* une idée "
            "en pratique de rappel, la mémoire se renforce."
        ),
        "new_link": "\n\nsupports:: [[Rap",
        "completion": "Rappel actif",
        "question": "Comment fonctionnent ensemble l'espacement et le rappel ?",
        "spaced": "Répétition espacée",
        "recall": "Rappel actif",
        "illusion": "Illusion de compétence",
        "forgetting": "Courbe de l'oubli",
        "answer": (
            "L'espacement et le rappel se renforcent mutuellement. La **répétition "
            "espacée** planifie les "
            "révisions juste avant l'oubli [[{spaced}]], et chaque révision est un acte "
            "de **rappel actif** "
            "[[{recall}]], qui renforce la mémoire plus que la relecture "
            "[[{illusion}]]. La courbe de l'oubli s'aplatit après chaque rappel "
            "réussi [[{forgetting}]]."
        ),
    },
}
TEXT = CONTENT[LOCALE]


def settle(app: QApplication, ms: int = 300, window=None) -> None:
    for _ in range(3):
        QThreadPool.globalInstance().waitForDone(20000)
        if window is not None:
            window.suggestions.pool.waitForDone(20000)
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()
        app.processEvents()


def pump(app: QApplication, ms: int = 30) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()
    app.processEvents()


def find(root: QWidget, cls, text: str):
    for w in root.findChildren(cls):
        if w.isVisible() and w.text().replace("&", "") == text:
            return w
    return None


def ancestor(w: QWidget | None, class_name: str):
    while w is not None and type(w).__name__ != class_name:
        w = w.parentWidget()
    return w


class Recorder:
    """Saves frames of the window (and its popups and tooltips) with widget rectangles."""

    def __init__(self, app: QApplication):
        self.app = app
        self.window = None
        self.name = ""
        self.frames: list[dict] = []
        self.marks: dict[str, int] = {}

    def begin(self, name: str, window) -> None:
        self.window, self.name, self.frames, self.marks = window, name, [], {}
        folder = OUT / name
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True)

    def rect(self, target) -> list[int] | None:
        """[x, y, w, h] in the window's logical pixels, of a widget, a list of widgets
        (their union) or a QRect already in window coordinates."""
        if target is None:
            return None
        if isinstance(target, QRect):
            return [target.x(), target.y(), target.width(), target.height()]
        widgets = target if isinstance(target, (list, tuple)) else [target]
        union = QRect()
        origin = self.window.mapToGlobal(QPoint(0, 0))
        for w in widgets:
            if w is None or not w.isVisible() or w.width() <= 0:
                continue
            top_left = (
                w.mapToGlobal(QPoint(0, 0)) - origin
                if w.isWindow()
                else w.mapTo(self.window, QPoint(0, 0))
            )
            union = union.united(QRect(top_left, w.size()))
        if union.isNull():
            return None
        return [union.x(), union.y(), union.width(), union.height()]

    def snapshot(self) -> QImage:
        img = self.window.grab().toImage()
        painter = QPainter(img)
        origin = self.window.mapToGlobal(QPoint(0, 0))
        tops = [
            w
            for w in QApplication.topLevelWidgets()
            if w is not self.window
            and w.isVisible()
            and w.windowType() in (Qt.WindowType.Dialog, Qt.WindowType.Popup, Qt.WindowType.ToolTip)
        ]
        # Dialogs first (popups open from them), each with the shadow and edge a desktop
        # would give it: offscreen windows have no frame.
        tops.sort(key=lambda w: w.windowType() != Qt.WindowType.Dialog)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for w in tops:
            at = w.mapToGlobal(QPoint(0, 0)) - origin
            if w.windowType() == Qt.WindowType.Dialog:
                painter.setPen(Qt.PenStyle.NoPen)
                for spread in range(14, 0, -2):
                    painter.setBrush(QColor(0, 0, 0, 7))
                    painter.drawRoundedRect(
                        QRectF(
                            at.x() - spread,
                            at.y() - spread + 6,
                            w.width() + 2 * spread,
                            w.height() + 2 * spread,
                        ),
                        8 + spread,
                        8 + spread,
                    )
            painter.drawPixmap(at, w.grab())
            if w.windowType() == Qt.WindowType.Dialog:
                painter.setPen(QColor(0, 0, 0, 60))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(QRectF(at.x() - 0.5, at.y() - 0.5, w.width() + 1, w.height() + 1))
        painter.end()
        return img

    def frame(self, mark: str | None = None) -> None:
        self.app.processEvents()
        index = len(self.frames)
        name = f"{index:04d}.png"
        self.snapshot().save(str(OUT / self.name / name), "PNG", 70)
        rects = {}
        for key, getter in targets(self.window).items():
            try:
                r = self.rect(getter())
            except (AttributeError, IndexError, RuntimeError):
                r = None
            if r is not None:
                rects[key] = r
        self.frames.append({"file": name, "rects": rects})
        if mark:
            self.marks[mark] = index

    def end(self) -> None:
        meta = {
            "size": [WIDTH, HEIGHT],
            "dpr": DPR,
            "frames": self.frames,
            "marks": self.marks,
        }
        (OUT / self.name / "shot.json").write_text(json.dumps(meta), encoding="utf-8")
        print(f"  {self.name}: {len(self.frames)} frames, marks {sorted(self.marks)}")


def targets(window) -> dict:
    """The widgets the video can point at, looked up afresh on every frame."""
    ed, side, graph, review, ask = (
        window.editor,
        window.side,
        window.graph,
        window.review,
        window.ask,
    )
    nav = window.nav.buttons

    def suggestion_rows():
        rows = []
        for i in range(side.suggestions.count()):
            w = side.suggestions.itemAt(i).widget()
            if w is not None and w.isVisible():
                rows.append(w)
        return rows

    def row_part(i, cls, text=None):
        rows = suggestion_rows()
        if len(rows) <= i:
            return None
        for w in rows[i].findChildren(cls):
            if text is None or w.text() == text:
                return w
        return None

    def tab_rect(tabs, index):
        bar = tabs.tabBar()
        r = bar.tabRect(index)
        return QRect(bar.mapTo(window, r.topLeft()), r.size())

    def caret_line():
        """The line being typed, across the text panel."""
        view = ed.body.viewport()
        r = ed.body.cursorRect()
        top = view.mapTo(window, QPoint(0, r.y()))
        return QRect(top.x(), top.y() - 2, view.width(), r.height() + 4)

    def popups():
        return [
            w
            for w in QApplication.topLevelWidgets()
            if w.isVisible() and w.windowType() == Qt.WindowType.Popup
        ]

    def tooltips():
        return [
            w
            for w in QApplication.topLevelWidgets()
            if w.isVisible() and w.windowType() == Qt.WindowType.ToolTip
        ]

    return {
        "nav_notes": lambda: nav[0],
        "nav_graph": lambda: nav[1],
        "nav_insights": lambda: nav[2],
        "nav_review": lambda: nav[3],
        "nav_ask": lambda: nav[4],
        "list": lambda: window.list,
        "new_button": lambda: window.list.new_button,
        "editor": lambda: ed,
        "title": lambda: ed.title,
        "body": lambda: ed.body,
        "caret_line": lambda: caret_line() if ed.body.isVisible() else None,
        "preview": lambda: ed.preview,
        "side": lambda: side,
        "suggestions": lambda: [find(side, QLabel, i18n._("Suggested links")), *suggestion_rows()],
        "sugg_title0": lambda: row_part(0, QLabel),
        "sugg_link0": lambda: row_part(0, QAbstractButton, i18n._("Link")),
        "links": lambda: [
            find(side, QLabel, i18n._("Links")),
            side.outgoing,
            find(side, QLabel, i18n._("Backlinks")),
            side.incoming,
        ],
        "popup": lambda: popups(),
        "tooltip": lambda: tooltips(),
        "mindmap_tab": lambda: tab_rect(ed.tabs, 1),
        "mindmap": lambda: ed.mindmap,
        "canvas": lambda: graph.stack,
        "color_by": lambda: graph.color_by,
        "dim3d": lambda: graph.dim_group.button(1),
        "legend": lambda: graph.legend,
        "due": lambda: ancestor(review.due_count, "Card"),
        "start_review": lambda: find(review, QAbstractButton, i18n._("Start review")),
        "show_answer": lambda: review.show_button,
        "prompt": lambda: (
            QRect(review.prompt.mapTo(window, QPoint(0, 0)), review.prompt.size()).adjusted(
                0, 0, -review.prompt.width() // 2, 0
            )
            if review.prompt.isVisible()
            else None
        ),
        "grades": lambda: [b for b in review.grade_buttons if b.isVisible()],
        "anki": lambda: ancestor(review.deck, "Card"),
        "question": lambda: ask.question,
        "ask_button": lambda: ask.ask_button,
        "answer": lambda: ancestor(ask.answer, "Card") or ask.answer,
        "sources": lambda: ancestor(ask.sources_list, "Card") or ask.sources_list,
    }


def make_window(app, vault_dir: Path, mode: str):
    from zettelapp.ui.main_window import MainWindow

    settings.put(settings.THEME, mode)
    theme.apply_theme(app, mode)
    window = MainWindow()
    window.resize(WIDTH, HEIGHT)
    window.move(0, 0)
    window.show()
    window.open_vault(vault_dir)
    window.status_vault.setText(r"C:\Users\you\Documents\ZettelApp")  # never a real path
    return window


def type_title(app, rec: Recorder, widget, text: str, every: int = 2) -> None:
    for i, ch in enumerate(text, 1):
        QTest.keyClicks(widget, ch)
        if i % every == 0 or i == len(text):
            pump(app, 5)
            rec.frame()


def type_body(app, rec: Recorder, window, text: str, every: int = 3) -> None:
    ed = window.editor
    for i, ch in enumerate(text, 1):
        ed.body.insertPlainText(ch)
        if i % every == 0 or i == len(text):
            ed.preview_timer.stop()
            ed._refresh_preview()  # the preview as it stands after each keystroke
            pump(app, 5)
            rec.frame()


def main() -> None:
    use_default_accent()
    app = QApplication([sys.argv[0]])
    if LOCALE == "en":
        QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    else:
        # the app's own codes ("pt_BR"…) differ from the video's short ones
        i18n.install(app, {"pt": "pt_BR"}.get(LOCALE, LOCALE))  # as app.py does at startup
    vault_dir = TMP / "Demo vault"
    vault = Vault.open(vault_dir)
    ids = build_demo(vault)
    vault.close()
    rec = Recorder(app)
    OUT.mkdir(parents=True, exist_ok=True)
    print("Capturing to", OUT)

    window = make_window(app, vault_dir, "light")
    window.open_note(ids[TEXT["spaced"]])
    window.editor.set_view_mode(1)  # text and preview side by side
    settle(app, 900, window)

    # A new note, typed --------------------------------------------------------------
    rec.begin("write", window)
    rec.frame("list")
    window.new_note()
    new_id = window.current_note_id()
    settle(app, 400, window)
    rec.frame("new")
    type_title(app, rec, window.editor.title, TEXT["new_title"])
    QTest.keyClick(window.editor.title, Qt.Key.Key_Return)
    pump(app, 50)
    type_body(app, rec, window, TEXT["new_body"])
    settle(app, 500, window)
    rec.frame("body")
    type_body(app, rec, window, TEXT["new_link"], every=2)
    pump(app, 100)
    rec.frame("popup")
    window.editor.body.completer.popup().hide()
    window.editor.body._insert_completion(TEXT["completion"])
    window.editor.flush()
    window.editor._refresh_preview()
    settle(app, 900, window)
    rec.frame("linked")
    rec.end()

    # A suggested link, explained and accepted ----------------------------------------
    rec.begin("suggest", window)
    window.request_suggestions()
    settle(app, 900, window)
    rec.frame("before")
    row = window.side.suggestions.itemAt(0).widget()
    if row is not None:
        QToolTip.showText(row.mapToGlobal(QPoint(40, row.height() - 4)), row.toolTip(), row)
        pump(app, 200)
        # Keep the tooltip inside the window, below the row and flush with its right edge.
        for tip in QApplication.topLevelWidgets():
            if tip.isVisible() and tip.windowType() == Qt.WindowType.ToolTip:
                right = window.mapToGlobal(QPoint(window.width() - 14, 0)).x()
                below = row.mapToGlobal(QPoint(0, row.height() + 6)).y()
                tip.move(right - tip.width(), below)
        pump(app, 50)
    rec.frame("why")
    QToolTip.hideText()
    pump(app, 100)
    if row is not None:
        window.accept_suggestion(row.s.note_id, "related")
    settle(app, 900, window)
    rec.frame("after")
    rec.end()

    # The graph: by tag, by meaning, then in 3D ---------------------------------------
    rec.begin("graph", window)
    window.show_page(1)
    settle(app, 700)
    rec.frame("tags")
    window.graph.color_by.setCurrentIndex(1)  # k-means clusters
    cluster_prefix = i18n._("Cluster {n}: {keywords}").split("{")[0].strip()
    for _ in range(20):  # clustering runs in the background: wait for its legend
        settle(app, 400)
        first = window.graph.legend.item(0)
        if first is not None and first.text().startswith(cluster_prefix):
            break
    settle(app, 400)
    rec.frame("clusters")
    window.graph.dim_group.button(1).click()
    settle(app, 700)
    view = window.graph.view3d
    start_yaw = view.yaw
    steps = 90
    for i in range(steps):
        view.yaw = start_yaw + 1.6 * i / (steps - 1)
        view.pitch = -0.35 + 0.12 * (i / (steps - 1))
        view.update()
        pump(app, 1)
        rec.frame("spin0" if i == 0 else "spin1" if i == steps - 1 else None)
    rec.end()
    window.graph.dim_group.button(0).click()
    window.graph.color_by.setCurrentIndex(0)

    # A mind map inside a note -------------------------------------------------------
    rec.begin("mindmap", window)
    window.show_page(0)
    window.open_note(ids[TEXT["spaced"]])
    settle(app, 500, window)
    rec.frame("note")
    window.editor.tabs.setCurrentIndex(1)
    window.editor.mindmap.fit()
    settle(app, 400)
    rec.frame("map")
    window.editor.tabs.setCurrentIndex(0)
    rec.end()

    # Flashcards ----------------------------------------------------------------------
    rec.begin("review", window)
    window.show_page(3)
    settle(app, 500)
    rec.frame("home")
    window.review.start_due()
    settle(app, 400)
    rec.frame("question")
    window.review._reveal()
    settle(app, 400)
    rec.frame("answer")
    window.review.finish()
    settle(app, 200)
    rec.end()

    # Ask your notes ------------------------------------------------------------------
    rec.begin("ask", window)
    window.show_page(4)
    ask = window.ask
    ask.provider_label.setText("Anthropic Claude · claude-opus-5-5")
    settle(app, 300)
    rec.frame("empty")
    ask.question.setFocus()
    QUESTION = TEXT["question"]
    for i in range(1, len(QUESTION) + 1, 2):
        ask.question.setPlainText(QUESTION[:i])
        pump(app, 3)
        rec.frame()
    ask.question.setPlainText(QUESTION)
    pump(app, 10)
    rec.frame("typed")
    sources = (TEXT["spaced"], TEXT["recall"], TEXT["illusion"], TEXT["forgetting"])
    ask.show_sources([window.vault.get_note(ids[t]) for t in sources])
    ask.answer.set_renderer(ask._renderer())
    pump(app, 10)
    rec.frame("sent")
    answer = TEXT["answer"].format(
        spaced=ids[TEXT["spaced"]],
        recall=ids[TEXT["recall"]],
        illusion=ids[TEXT["illusion"]],
        forgetting=ids[TEXT["forgetting"]],
    )
    words = answer.split(" ")
    for n in range(2, len(words) + 1, 2):
        ask.answer.show_markdown(" ".join(words[:n]))
        pump(app, 3)
        rec.frame()
    ask.answer.show_markdown(answer)
    ask.copy_button.setEnabled(True)
    ask.save_button.setEnabled(True)
    pump(app, 20)
    rec.frame("answered")
    rec.end()

    window.close()
    settle(app, 200)

    # The same note in light and in dark ----------------------------------------------
    rec.begin("theme", None)
    for mode in ("light", "dark"):
        w = make_window(app, vault_dir, mode)
        rec.window = w
        w.open_note(new_id)
        w.editor.set_view_mode(1)
        settle(app, 900, w)
        rec.frame(mode)
        w.close()
        settle(app, 200)
    rec.end()
    print("Done.")


if __name__ == "__main__":
    main()
