"""Capture the extra shots of the features review (features.py), offscreen.

Run with the app's environment, after capture.py (the review reuses its shots):

    python videos/capture_features.py

Like capture.py it drives the real app on the demo vault, in a temporary profile. The
demo vault gets a few extras first: a note full of formatting, a tag ontology, a custom
link type, an edit history, changes proposed by an AI assistant through MCP.

Dialogs are shown instead of run modally (and composited into the frames), menus pop up
instead of blocking, message boxes answer themselves. Nothing reaches the real desktop:
no notifications, no keyring, no network, no MCP switch, and no real path on screen.
The semantic search model is copied from your own profile when it is there (only the
model, none of your data); the semantic shot is skipped otherwise.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

REAL_LOCAL = os.environ.get("LOCALAPPDATA", "")  # before capture.py points it elsewhere

import capture as cap  # noqa: E402  (sets up the offscreen platform and the temporary profile)
from PySide6.QtCore import QLocale, QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QTextCursor  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QTextEdit,
    QWidget,
)

from tools.demo_vault import build_demo  # noqa: E402
from zettelapp import settings  # noqa: E402
from zettelapp.core.models import LinkType  # noqa: E402
from zettelapp.core.storage import Vault, link_key  # noqa: E402

settle, pump, Recorder = cap.settle, cap.pump, cap.Recorder

STUDY_PLAN = """## This week
- [x] Review the forgetting curve
- [ ] Write three flashcards
- [ ] Explain **interleaving** to a friend

Memory fades roughly as $R = e^{-t/S}$, and each review spaces the next one out:

$$I_{n} = I_{n-1} \\times EF$$

```python
def next_interval(days, ease=2.5):
    return round(days * ease)
```

#study"""

IMPORTED = {
    "Sleep and memory.md": "---\ntags: [memory, sleep]\n---\n# Sleep and memory\n\nSleep "
    "consolidates what "
    "was learned during the day. related:: [[Spaced repetition]]\n",
    "Chunking.md": "# Chunking\n\nGrouping items into meaningful chunks lets working memory "
    "hold more. "
    "#memory\n",
    "Cognitive load.md": "# Cognitive load\n\nWorking memory is small: good explanations keep "
    "the load low. "
    "See [[Chunking]]. #learning\n",
}

SEMANTIC_QUERIES = [  # no word in common with the notes: only meaning can find them
    "cómo recordar algo durante más tiempo",
    "como lembrar de algo por mais tempo",
    "comment se souvenir plus longtemps",
    "how do I stop forgetting what I study",
]

ZOTERO_ITEMS = [
    dict(
        key="MKSTK214",
        title="Make It Stick: The Science of Successful Learning",
        item_type="book",
        creators=["Brown, P. C.", "Roediger, H. L.", "McDaniel, M. A."],
        year="2014",
        publication="Belknap Press",
        abstract="Why rereading and cramming disappoint, and how retrieval practice, spacing and "
        "interleaving make learning last.",
        tags=["learning", "memory"],
    ),
    dict(
        key="SMRTNT17",
        title="How to Take Smart Notes",
        item_type="book",
        creators=["Ahrens, S."],
        year="2017",
        tags=["zettelkasten", "writing"],
    ),
    dict(
        key="PEAKEX16",
        title="Peak: Secrets from the New Science of Expertise",
        item_type="book",
        creators=["Ericsson, A.", "Pool, R."],
        year="2016",
        tags=["practice"],
    ),
]

EXTRA: dict = {}  # targets of the shot being captured: name -> getter


# Keeping it all offscreen ------------------------------------------------------------


def place(dialog: QWidget, window, dy: int = 0, size: tuple[int, int] | None = None) -> None:
    """Over the middle of the window, as a desktop would open it."""
    if size:
        dialog.resize(*size)
    else:
        dialog.adjustSize()
    x = max(10, (cap.WIDTH - dialog.width()) // 2)
    y = max(40, (cap.HEIGHT - dialog.height()) // 2 + dy)
    dialog.move(window.mapToGlobal(QPoint(x, y)))


def no_blocking(window_ref: list) -> None:
    import zettelapp.ui.editor as editor_mod
    import zettelapp.ui.main_window as main_mod
    import zettelapp.ui.widgets as widgets_mod

    def show_instead(dialog):
        if window_ref:
            place(dialog, window_ref[0])
        dialog.show()
        return 0  # "cancelled": nothing runs after it

    for mod in (widgets_mod, main_mod, editor_mod):
        mod.run_dialog = show_instead
    QMenu.exec = lambda self, pos=None, *a, **k: self.popup(
        pos if isinstance(pos, QPoint) else QPoint(200, 200)
    )
    ok, no = QMessageBox.StandardButton.Ok, QMessageBox.StandardButton.No
    QMessageBox.information = staticmethod(lambda *a, **k: ok)
    QMessageBox.warning = staticmethod(lambda *a, **k: ok)
    QMessageBox.critical = staticmethod(lambda *a, **k: ok)
    QMessageBox.question = staticmethod(lambda *a, **k: no)


def private(widget: QWidget) -> None:
    """No real path on screen: the home and temporary folders become a generic one."""
    home = str(Path.home())
    local = os.environ.get("LOCALAPPDATA", "")  # the screenshots' temporary one by now
    plain = [
        (
            str(cap.TMP / "Demo vault"),
            r"C:\Users\you\Documents\ZettelApp",
        ),  # as the status bar says
        (local, r"C:\Users\you\AppData\Local"),
        (str(cap.TMP), r"C:\Users\you\AppData\Local\Temp\ZettelApp"),
        (home, r"C:\Users\you"),
    ]
    # the same in JSON snippets, where every backslash is doubled
    swaps = plain + [(old.replace("\\", "\\\\"), new.replace("\\", "\\\\")) for old, new in plain]
    swaps = [(old, new) for old, new in swaps if old]
    for cls, get, put in (
        (QLabel, "text", "setText"),
        (QLineEdit, "text", "setText"),
        (QPlainTextEdit, "toPlainText", "setPlainText"),
        (QTextEdit, "toPlainText", "setPlainText"),
    ):
        for w in widget.findChildren(cls):
            text = getattr(w, get)()
            new = text
            for old, generic in swaps:
                new = new.replace(old, generic)
            if new != text:
                getattr(w, put)(new)


def stage_semantic_model() -> bool:
    src = Path(REAL_LOCAL) / "ZettelApp" / "Search" / "model"
    if not (src / "model.onnx").exists():
        print("  (no semantic search model in your profile: that shot is skipped)")
        return False
    from zettelapp.paths import local_data_dir

    dst = local_data_dir() / "Search" / "model"  # the screenshots' own LOCALAPPDATA by now
    assert not dst.is_relative_to(Path(REAL_LOCAL) / "ZettelApp"), dst
    shutil.copytree(src, dst, dirs_exist_ok=True)
    return True


# Targets ---------------------------------------------------------------------------


def _safe(getter):
    def run():
        try:
            return getter()
        except (AttributeError, IndexError, KeyError, RuntimeError, TypeError, ValueError):
            return None

    return run


def text_rect(window, ed, start: str, end: str | None = None):
    """The lines of the note's text from `start` to the end of `end`, across the panel."""
    doc = ed.body.document()
    first = doc.find(start)
    if first.isNull():
        return None
    last = doc.find(end, first.position()) if end else first
    if last.isNull():
        last = first
    a = QTextCursor(doc)
    a.setPosition(first.selectionStart())
    b = QTextCursor(doc)
    b.setPosition(last.selectionEnd())
    ra, rb = ed.body.cursorRect(a), ed.body.cursorRect(b)
    view = ed.body.viewport()
    top = view.mapTo(window, QPoint(0, ra.top()))
    return QRect(top.x(), top.y() - 3, view.width(), rb.bottom() - ra.top() + 6)


def extra_targets(window) -> dict:
    ed, lst, graph, review = window.editor, window.list, window.graph, window.review
    activity = getattr(window, "activity", None)
    insights = window.insights

    def dialogs():
        return [
            w
            for w in QApplication.topLevelWidgets()
            if w.isVisible() and w.windowType() == Qt.WindowType.Dialog
        ]

    def first_row():
        model = lst.view.model()
        if model is None or model.rowCount() == 0:
            return None
        r = lst.view.visualRect(model.index(0, 0))
        return QRect(lst.view.viewport().mapTo(window, r.topLeft()), r.size())

    def tab(tabs, i):
        bar = tabs.tabBar()
        r = bar.tabRect(i)
        return QRect(bar.mapTo(window, r.topLeft()), r.size())

    found = {
        "dialog": dialogs,
        "modes": lambda: [ed.mode_group.button(i) for i in range(3)],
        "fmt": lambda: list(ed.fmt_buttons),
        "tags": lambda: ed.tags,
        "search": lambda: lst.search,
        "list_view": lambda: lst.view,
        "list_top": first_row,
        "tag_filter": lambda: lst.tag_filter,
        "sort_button": lambda: lst.sort_button,
        "scope_ctl": lambda: [
            graph.scope_group.button(0),
            graph.scope_group.button(1),
            graph.depth_spin,
        ],
        "types_button": lambda: graph.types_button,
        "graph_search": lambda: graph.search,
        "diffuse": lambda: [graph.diffuse_button, graph.diffuse_measure],
        "tiles": lambda: list(insights.tiles.values())[:6],
        "hubs": lambda: insights.hubs_card,
        "timeline": lambda: insights.timeline_card,
        "network": lambda: [insights.degrees_card, insights.between_card, insights.rank_card],
        "cards_tab": lambda: tab(ed.tabs, 2),
        "cards": lambda: ed.cards,
        "choices": lambda: [b for b in review.choice_buttons if b.isVisible()],
        "feedback": lambda: review.feedback if review.feedback.text() else None,
        "typed": lambda: review.typed,
        "mcp": lambda: [window.mcp_toggle, window.mcp_label],
        "badge": lambda: window.activity_badge,
        "pending": lambda: activity.pending_tree,
        "pending_view": lambda: activity.pending_view,
        "approve": lambda: activity.approve_button,
        "history_tree": lambda: activity.history_tree,
        "history_filter": lambda: activity.history_filter,
        "info": lambda: window.info,
        "quest_card": lambda: window.quest.card,
        "status": lambda: window.statusBar(),
    }
    found.update(EXTRA)
    return {k: _safe(v) for k, v in found.items()}


_base_targets = cap.targets
cap.targets = lambda window: {**_base_targets(window), **extra_targets(window)}


# The shots -------------------------------------------------------------------------


def seed(vault: Vault, ids: dict[str, str]) -> dict[str, str]:
    """What the demo vault lacks for the review."""
    plan = vault.create_note(title="Study plan", tags=["study"])
    plan.body = STUDY_PLAN
    vault.save_note(plan)
    for source, target, relation in (
        ("learning", "memory", "parent"),
        ("science", "statistics", "parent"),
        ("pkm", "zettelkasten", "synonym"),
        ("productivity", "psychology", "related"),
    ):
        vault.add_tag_relationship(source, target, relation)
    inspired = vault.save_link_type(
        LinkType(
            "",
            "Inspired by",
            "Inspired",
            "#C2185B",
            directed=True,
            line_style="long_dash",
            arrow="diamond_hollow",
        )
    )
    vault.add_link(ids["Writing is thinking"], ids["Feynman technique"], inspired.id)
    # An assistant at work through MCP: one change made, two waiting for approval.
    with vault.acting("mcp", "Claude Desktop"):
        vault.add_link(ids["Interleaving"], ids["Desirable difficulties"], "example")
    with vault.acting("mcp", "Claude Desktop"):
        nid = vault.new_note_id()
        vault.propose(
            "note.create",
            nid,
            {
                "id": nid,
                "title": "Retrieval practice",
                "body": "Pulling an idea out of memory strengthens it more than reading it "
                "again.\n\n"
                "supports:: [[Active recall]]",
                "tags": ["learning", "memory"],
            },
        )
        vault.propose(
            "link.add",
            link_key(ids["Spaced repetition"], ids["Desirable difficulties"], "example"),
            {
                "src": ids["Spaced repetition"],
                "dst": ids["Desirable difficulties"],
                "type": "example",
            },
        )
    return {"Study plan": plan.id}


def open_dialog(window, dialog, dy: int = 0):
    place(dialog, window, dy)
    dialog.show()
    private(dialog)
    return dialog


def main() -> None:
    cap.use_default_accent()
    has_model = stage_semantic_model()
    app = QApplication([sys.argv[0]])
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    settings.put(settings.SEARCH_SEMANTIC_ENABLED, has_model)
    # An API key "set" without the keyring: the Ask page reads it as configured.
    settings.put(
        "llm/keyProfiles",
        json.dumps(
            {
                "anthropic": {
                    "keys": [{"id": "personal", "label": "Personal"}],
                    "active": "personal",
                    "legacy": False,
                }
            }
        ),
    )
    vault_dir = cap.TMP / "Demo vault"
    vault = Vault.open(vault_dir)
    ids = build_demo(vault)
    ids.update(seed(vault, ids))
    vault.close()

    ref: list = []
    no_blocking(ref)
    rec = Recorder(app)
    cap.OUT.mkdir(parents=True, exist_ok=True)
    print("Capturing the features review to", cap.OUT)
    window = cap.make_window(app, vault_dir, "light")
    ref.append(window)
    window._tray_message = lambda *a, **k: None  # never a real Windows notification
    ed = window.editor

    # Formatting, formulas and view modes -----------------------------------------------
    window.open_note(ids["Study plan"])
    ed.set_view_mode(1)
    settle(app, 900, window)
    rec.begin("fmt", window)
    rec.frame("split")
    from zettelapp.ui.dialogs import FormulaDialog

    formula = open_dialog(
        window, FormulaDialog(ed, r"I_{n} = I_{n-1} \times EF", display=True), dy=60
    )
    settle(app, 400)
    rec.frame("formula")
    formula.close()
    settle(app, 200)
    rec.end()

    rec.begin("modes", window)
    for mode, mark in ((0, "edit"), (1, "split"), (2, "reading")):
        ed.set_view_mode(mode)
        settle(app, 500, window)
        rec.frame(mark)
    ed.set_view_mode(1)
    rec.end()

    # A hashtag becomes a tag -----------------------------------------------------------
    window.open_note(ids["Deep work"])
    settle(app, 600, window)
    rec.begin("tags", window)
    cursor = ed.body.textCursor()
    cursor.movePosition(QTextCursor.MoveOperation.End)
    ed.body.setTextCursor(cursor)
    rec.frame("start")
    cap.type_body(app, rec, window, " #focus", every=2)
    ed._refresh_inline_tags()
    settle(app, 400, window)
    rec.frame("chip")
    ed.flush()
    rec.end()

    # A note's history ------------------------------------------------------------------
    target = ids["Desirable difficulties"]
    window.open_note(target)
    settle(app, 400, window)
    ed.body.moveCursor(QTextCursor.MoveOperation.End)
    ed.body.insertPlainText(" Retrieval practice is one of the most useful.")
    ed.flush()
    window.vault.end_editing_session()
    with window.vault.acting("mcp", "Claude Desktop"):
        note = window.vault.get_note(target)
        note.body += " It pairs well with [[Interleaving]]."
        window.vault.save_note(note)
    window.open_note(ids["Deep work"])
    window.open_note(target)
    settle(app, 500, window)
    from zettelapp.ui.history_dialog import NoteHistoryDialog

    history = open_dialog(window, NoteHistoryDialog(window, window.vault, target))
    place(history, window, size=(860, 540))
    EXTRA.update(
        hist_list=lambda: history.list,
        hist_view=lambda: history.view,
        restore=lambda: history.restore,
    )
    settle(app, 400)
    rec.begin("history", window)
    rec.frame("latest")
    history.list.setCurrentRow(1)
    settle(app, 300)
    rec.frame("diff")
    rec.end()
    history.close()
    EXTRA.clear()

    # Link types and their styles -------------------------------------------------------
    from zettelapp.ui.settings_dialog import OptionsDialog

    options = open_dialog(window, OptionsDialog(window, "Link types"))
    items = options.types_list.findItems("Inspired by", Qt.MatchFlag.MatchContains)
    if items:
        options.types_list.setCurrentItem(items[0])
    EXTRA.update(
        types_list=lambda: options.types_list,
        type_style=lambda: [
            options.type_colour,
            options.type_line,
            options.type_arrow,
            options.type_sample,
        ],
    )
    settle(app, 400)
    rec.begin("types", window)
    rec.frame("custom")
    rec.end()
    options.close()
    EXTRA.clear()

    # Search: typos, tags, the ontology, meaning ----------------------------------------
    window.open_note(ids["Spaced repetition"])
    settle(app, 400, window)
    rec.begin("search", window)
    rec.frame("empty")
    for i in range(1, len("pomodro") + 1):
        window.list.search.setText("pomodro"[:i])
        window.list.refresh()
        pump(app, 10)
        rec.frame("typo" if i == len("pomodro") else None)
    window.list.search.setText("")
    window.list.tag_filter.setCurrentIndex(window.list.tag_filter.findData("psychology"))
    window.list.refresh()
    settle(app, 300)
    rec.frame("tagfilter")
    sort = window.list.sort_button
    sort.menu().popup(sort.mapToGlobal(QPoint(0, sort.height())))
    pump(app, 100)
    rec.frame("sort")
    sort.menu().hide()
    window.list.tag_filter.setCurrentIndex(0)
    rec.end()

    from zettelapp.ui.dialogs import TagOntologyDialog

    ontology = open_dialog(window, TagOntologyDialog(window.vault, window))
    place(ontology, window, size=(900, 640))
    ontology.panel.tabs.setCurrentIndex(1)
    settle(app, 600)
    rec.begin("ontology", window)
    rec.frame("graph")
    ontology.close()
    window.list.search.setText("forgetting tag:learning")  # a #memory note, found as learning
    window.list.refresh()
    settle(app, 300)
    rec.frame("found")
    window.list.search.setText("")
    window.list.refresh()
    rec.end()

    if has_model:
        window.semantic.sync(window.vault.folder)
        window.semantic.pool.waitForDone(120000)
        settle(app, 500)
        chosen = None
        for query in SEMANTIC_QUERIES:
            window.list.search.setText(query)
            window.list.refresh()
            window.semantic.pool.waitForDone(30000)
            settle(app, 500)
            if window.list.view.model() is not None and window.list.view.model().rowCount() > 0:
                chosen = query
                break
        print(f"  semantic query: {chosen!r}")
        if chosen:
            rec.begin("semantic", window)
            window.list.search.setText("")
            window.list.refresh()
            for i in range(2, len(chosen) + 1, 2):
                window.list.search.setText(chosen[:i])
                pump(app, 5)
                rec.frame()
            window.list.search.setText(chosen)
            window.list.refresh()
            window.semantic.pool.waitForDone(30000)
            settle(app, 500)
            rec.frame("found")
            rec.end()
        window.list.search.setText("")
        window.list.refresh()

    # The graph: around a note, filtered, found, diffusing ------------------------------
    graph = window.graph
    window.show_local_graph(ids["Active recall"])
    graph.depth_spin.setValue(2)
    settle(app, 900)
    rec.begin("local", window)
    rec.frame("local")
    menu = graph.types_button.menu()
    menu.popup(graph.types_button.mapToGlobal(QPoint(0, graph.types_button.height())))
    pump(app, 150)
    rec.frame("types")
    menu.hide()
    graph.scope_group.button(0).click()
    settle(app, 900)
    graph.search.setText("Bayes")
    graph._find()
    settle(app, 500)
    rec.frame("find")
    graph.search.setText("")
    graph.view2d.select(ids["Spaced repetition"])
    settle(app, 500)
    rec.frame("select")
    graph.diffuse_measure.setCurrentIndex(0)
    graph.diffuse_button.setChecked(True)
    for _ in range(30):
        settle(app, 300)
        if getattr(graph, "_diffusion", None):
            break
    if getattr(graph, "_diffusion", None):
        graph._diffusion_timer.stop()
        graph._diffusion_step = 0
        steps = len(graph._diffusion)
        for i in range(steps):
            graph._next_diffusion_frame()
            pump(app, 60)
            rec.frame("diff0" if i == 0 else "diff1" if i == steps - 1 else None)
        graph.stop_diffusion()
    graph.view2d.select(None)
    rec.end()

    # Insights ----------------------------------------------------------------------------
    window.show_page(2)
    settle(app, 1200)
    rec.begin("insights", window)
    rec.frame("top")
    scroll = window.insights.findChild(QScrollArea)
    if scroll is not None:
        bar = scroll.verticalScrollBar()
        for i in range(1, 13):
            bar.setValue(round(bar.maximum() * i / 12))
            pump(app, 10)
            rec.frame("network" if i == 12 else None)
        bar.setValue(0)
    rec.end()

    # A mind map from a note's links ----------------------------------------------------------
    window.open_note(ids["Zettelkasten method"])
    settle(app, 400, window)
    ed.mindmap_from_links()
    ed.tabs.setCurrentIndex(1)
    ed.mindmap.fit()
    settle(app, 500, window)
    rec.begin("mindlinks", window)
    rec.frame("map")
    ed.tabs.setCurrentIndex(0)
    rec.end()

    # Flashcards in the text, and quizzes ---------------------------------------------------
    window.open_note(ids["Spaced repetition"])
    ed.set_view_mode(1)
    settle(app, 600, window)
    EXTRA.update(qa_lines=lambda: text_rect(window, ed, "Q:", "an easy one."))
    rec.begin("cards", window)
    rec.frame("qa")
    ed.tabs.setCurrentIndex(2)
    settle(app, 300)
    rec.frame("list")
    ed.tabs.setCurrentIndex(0)
    window.open_note(ids["Forgetting curve"])
    settle(app, 500, window)
    EXTRA.update(qa_lines=lambda: text_rect(window, ed, "{{c1::", "syllables."))
    rec.frame("cloze")
    rec.end()
    EXTRA.clear()

    from zettelapp.core.quiz import build_quiz

    review = window.review
    notes = {n.id: n for n in window.vault.all_notes()}
    cards = window.vault.cards_for_notes(set(notes))
    window.show_page(3)
    settle(app, 300)
    rec.begin("quiz", window)
    for mode, seed_, mark in (("choice", 3, "choice"), ("notes", 5, "notes")):
        review._start(build_quiz(mode, notes, cards, count=4, seed=seed_), mode)
        settle(app, 400)
        rec.frame(mark)
        question = review.questions[review.position]
        review._choose(question.correct)
        settle(app, 300)
        rec.frame(mark + "_ok")
    review._start(build_quiz("typed", notes, cards, count=4, seed=7), "typed")
    settle(app, 400)
    rec.frame("typed")
    question = review.questions[review.position]
    words = question.answer.replace("*", "").split()
    review.typed.setText(" ".join(words[: max(1, len(words) - 1)]))
    review._check_typed()
    settle(app, 300)
    rec.frame("typed_ok")
    review.finish()
    rec.end()

    # Zotero: a reference, then a literature note -------------------------------------------
    import zettelapp.core.zotero as zotero

    items = [zotero.ZoteroItem(**item) for item in ZOTERO_ITEMS]
    zotero.ZoteroClient.search = lambda self, q="", limit=25, *a, **k: items
    zotero.ZoteroClient.pdf_attachment = lambda self, key, *a, **k: "PDF12345"
    from zettelapp.ui.zotero_dialog import ZoteroDialog

    window.show_page(0)
    zdlg = open_dialog(window, ZoteroDialog(window))
    settle(app, 500)
    zdlg.results.setCurrentRow(0)
    settle(app, 300)
    EXTRA.update(
        zot_results=lambda: zdlg.results,
        zot_details=lambda: zdlg.details,
        zot_note=lambda: zdlg.note_button,
    )
    rec.begin("zotero", window)
    rec.frame("dialog")
    zdlg.close()
    title, body, tags, url = zotero.literature_note(items[0], "PDF12345")
    lit = window.vault.create_note(title=title, body=body, tags=tags, url=url)
    window.list.refresh()
    window.list.refresh_tags()
    window.open_note(lit.id)
    settle(app, 700, window)
    rec.frame("note")
    rec.end()
    EXTRA.clear()

    # AI providers --------------------------------------------------------------------------
    ai = open_dialog(window, OptionsDialog(window, "AI assistant"))
    settle(app, 400)
    EXTRA.update(provider=lambda: ai.provider)
    rec.begin("ai", window)
    rec.frame("options")
    ai.provider.showPopup()
    pump(app, 150)
    rec.frame("providers")
    ai.provider.hidePopup()
    ai.close()
    rec.end()
    EXTRA.clear()

    # MCP, and what assistants did ------------------------------------------------------------
    window.show_page(0)
    toggle = window.mcp_toggle  # drawn on, but never really switched on
    toggle.blockSignals(True)
    toggle.setChecked(True)
    toggle.blockSignals(False)
    window.mcp_label.setText("MCP on")
    window.update_activity_badge()
    settle(app, 300)
    rec.begin("mcp", window)
    rec.frame("on")
    mcp = open_dialog(window, OptionsDialog(window, "MCP server"))
    mcp.mcp_writes.setChecked(True)
    mcp.mcp_review.setChecked(True)
    settle(app, 200)
    private(mcp)
    EXTRA.update(mcp_options=lambda: [mcp.mcp_writes, mcp.mcp_review])
    rec.frame("options")
    mcp.close()
    EXTRA.clear()
    window.show_changes_to_approve()
    settle(app, 600)
    tree = window.activity.pending_tree
    if tree.topLevelItemCount():
        first = tree.topLevelItem(0)
        tree.setCurrentItem(first.child(0) if first.childCount() else first)
        settle(app, 300)
    rec.frame("approve")
    window.activity.tabs.setCurrentIndex(2)
    flt = window.activity.history_filter
    for i in range(flt.count()):
        if "AI" in flt.itemText(i):
            flt.setCurrentIndex(i)
    settle(app, 500)
    rec.frame("history")
    rec.end()

    # Export and import -----------------------------------------------------------------------
    window.open_note(ids["Zettelkasten method"])
    settle(app, 400, window)
    rec.begin("export", window)
    file_menu = window.menuBar().actions()[0].menu()
    file_menu.popup(window.mapToGlobal(QPoint(6, 28)))
    pump(app, 150)
    rec.frame("menu")
    file_menu.hide()
    from zettelapp.ui.dialogs import ExportDialog

    export = open_dialog(
        window,
        ExportDialog(
            window.vault,
            window.current_note_id(),
            window.resolve_scope,
            window,
            initial_scope="subgraph",
        ),
    )
    for button in export.group.buttons():
        if button.property("fmt") == "html":
            button.setChecked(True)
    settle(app, 400)
    EXTRA.update(formats=lambda: export.group.buttons(), export_scope=lambda: export.scope)
    rec.frame("dialog")
    export.close()
    EXTRA.clear()
    folder = cap.TMP / "Obsidian vault"
    (folder / ".obsidian").mkdir(parents=True)
    for name, text in IMPORTED.items():
        (folder / name).write_text(text, encoding="utf-8")
    window._import(str(folder))
    settle(app, 700, window)
    private(window)
    rec.frame("imported")
    rec.end()

    # Sync and backups ------------------------------------------------------------------------
    rec.begin("data", window)
    tools_menu = next(
        a.menu() for a in window.menuBar().actions() if a.text().replace("&", "") == "Tools"
    )
    tools_menu.popup(window.mapToGlobal(QPoint(220, 28)))
    pump(app, 150)
    rec.frame("tools")
    tools_menu.hide()
    backups = open_dialog(window, OptionsDialog(window, "Backups"))
    settle(app, 300)
    private(backups)
    rec.frame("backups")
    backups.close()
    rec.end()

    # Themes ----------------------------------------------------------------------------------
    window.open_note(ids["Spaced repetition"])
    ed.set_view_mode(1)
    settle(app, 600, window)
    rec.begin("themes", window)
    rec.frame("light")
    for mode in ("dark", "black"):
        window._set_theme(mode)
        settle(app, 600, window)
        rec.frame(mode)
    window._set_theme("light")
    settings.put(settings.THEME_COLOUR + "primary", "#7c3aed")
    window.settings_changed()
    settle(app, 600, window)
    rec.frame("custom")
    settings.put(settings.THEME_COLOUR + "primary", "")
    window.settings_changed()
    settle(app, 400, window)
    rec.end()

    # The Lost Prince of the Archive ------------------------------------------------------------
    rec.begin("quest", window)
    window.quest.offer()
    settle(app, 500)
    rec.frame("offer")
    window.quest.begin()
    settle(app, 600)
    rec.frame("chapter")
    rec.end()

    window.close()
    settle(app, 200)
    print("Done.", datetime.now(UTC).strftime("%H:%M:%S"))


if __name__ == "__main__":
    main()
