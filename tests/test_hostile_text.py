"""Text made to be slow to read (an imported or synced note can hold anything) stays quick.

Each parser gets thousands of the same opening mark with nothing to close it, which made
patterns that search for the closing one take seconds or minutes. The limit is generous, so
a busy computer doesn't fail the test: the patterns these replaced took far longer."""

import time

import pytest

from zettelapp.core import anki_import, anki_template, importer, mathml, textutil
from zettelapp.core.enex import enml_to_markdown
from zettelapp.core.render import NoteRenderer

LENGTH = 12_000
LIMIT = 2.0  # seconds; what is left takes a few hundredths
MARKS = [
    "[",
    "[[",
    "![",
    "![[",
    "![a](",
    "[a](",
    "{{c1::",
    "{{c1::a::",
    "{{",
    "\n",
    "Q:\n\n",
    "_a ",
    "a* ",
    "<",
    "<ul><li>",
    "\\(",
    "[$]",
    "a[",
    "$",
    "`",
    "| ",
    "|a\n",
]


def _anki(text: str) -> None:
    anki_template.plain_text(text)
    anki_template.render(text, anki_template._Context({}, 1, False))
    for pattern, _form in anki_import._MATH:
        pattern.sub("", text)


def _imported(text: str) -> None:
    for pattern in (
        importer._MD_IMAGE_RE,
        importer._EMBED_RE,
        importer._NOTE_EMBED_RE,
        importer._MD_LINK_RE,
    ):
        pattern.sub("", text)


def _highlighted(text: str) -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QTextDocument
    from PySide6.QtWidgets import QApplication

    from zettelapp.ui.markdown_editor import MarkdownHighlighter

    app = QApplication.instance() or QApplication([])
    document = QTextDocument()
    highlighter = MarkdownHighlighter(document, 10.0)
    document.setPlainText(text)
    highlighter.rehighlight()
    del highlighter, app


PARSERS = {
    "plain text": textutil.strip_markdown,
    "links": textutil.find_wikilinks,
    "hashtags": textutil.extract_hashtags,
    "emphasis": textutil.emphasis_spans,
    "flashcards": textutil.extract_inline_cards,
    "cloze": lambda text: textutil.cloze_front(text, 1),
    "reading view": NoteRenderer(lambda title: None, math_markup=mathml.to_mathml).render,
    "Markdown import": _imported,
    "Evernote import": lambda text: enml_to_markdown(text, lambda *args: ""),
    "Anki import": _anki,
    "editor": _highlighted,
}


@pytest.mark.parametrize("parser", PARSERS)
def test_unclosed_marks_are_read_quickly(parser):
    slow = {}
    for mark in MARKS:
        started = time.perf_counter()
        PARSERS[parser]((mark * LENGTH)[:LENGTH])
        if (took := time.perf_counter() - started) > LIMIT:
            slow[mark] = round(took, 1)
    assert not slow


def test_cloze_deletions_end_at_the_first_closing_braces():
    text = "{{c1::a}b::hint}} and {{c2::x::y}}, {{c3::not closed"
    assert [(c.number, c.text, c.hint) for c in textutil.find_clozes(text)] == [
        (1, "a}b", "hint"),
        (2, "x", "y"),
    ]
    assert textutil.cloze_front(text, 2) == "a}b and [y], {{c3::not closed"
    assert textutil.replace_clozes(text, lambda cloze: "_") == "_ and _, {{c3::not closed"


def test_links_with_brackets_around_them_still_read():
    assert textutil.strip_markdown("[![logo](a.png)](http://x.y) [text](b_(c)").endswith("text")
    assert [link.target for link in textutil.find_wikilinks("[see [[Note]] here]")] == ["Note"]
