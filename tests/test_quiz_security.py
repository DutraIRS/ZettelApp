from datetime import date

import pytest

from zettelapp.core.models import Flashcard, Note, ReviewState, sanitize_mindmap
from zettelapp.core.quiz import build_quiz, grade_typed, neighbourhood_quiz, schedule
from zettelapp.core.security import (
    UnsafeInputError,
    normalize_web_url,
    parse_app_url,
    safe_filename,
    safe_member_path,
    sniff_image_type,
)
from zettelapp.core.textutil import extract_inline_cards, find_wikilinks


def test_sm2_progression():
    s = ReviewState(1)
    today = date(2026, 1, 1)
    s = schedule(s, "good", today)
    assert (s.interval, s.reps, s.due) == (1, 1, "2026-01-02")
    s = schedule(s, "good", today)
    assert s.interval == 6
    s = schedule(s, "easy", today)
    assert s.interval > 15
    s = schedule(s, "again", today)
    assert (s.interval, s.reps, s.lapses) == (1, 0, 1)
    assert s.ease >= 1.3


def test_typed_grading():
    assert grade_typed("Hermann Ebbinghaus", "Hermann Ebbinghaus")[1] == "correct"
    assert grade_typed("hermann ebinghaus", "Hermann Ebbinghaus")[1] == "correct"
    assert grade_typed("Ebbing", "Hermann Ebbinghaus")[1] == "wrong"
    assert grade_typed("", "x")[1] == "wrong"


def test_cloze_cards_mark_the_blank_and_fill_it_in_place():

    note = Note(id="20260101000000", title="Declension", body="")
    table = "Case | Sg\n--- | ---\nNom. | ros-{{c1::a}}\nGen. | ros-{{c2::ae}}"
    card = Flashcard(7, note.id, table, "", "cloze")
    questions = build_quiz("flashcards", {note.id: note}, [card], seed=1)
    by_answer = {q.answer: q for q in questions}
    first = next(q for q in questions if "**[…]**" in q.prompt and "ros-ae" in q.prompt)
    assert first.in_place
    assert "ros-**a**" in first.answer and "ros-ae" in first.answer
    assert len(by_answer) == 2


def test_quiz_modes(vault, sample):
    notes = {n.id: n for n in vault.all_notes()}
    cards = vault.cards_for_notes()
    assert len(build_quiz("flashcards", notes, cards, seed=1)) == 2
    choice = build_quiz("choice", notes, cards, seed=1)
    assert all(0 <= q.correct < len(q.choices) for q in choice)
    typed = build_quiz("typed", notes, cards, seed=1)
    assert any(q.answer == "Retrieval practice" for q in typed)
    named = build_quiz("notes", notes, cards, seed=1)
    assert named and all(q.choices[q.correct] == q.note_title for q in named)
    assert all(
        "▁▁▁" in q.prompt or q.note_title.split()[0].lower() not in q.prompt.lower() for q in named
    )


def test_a_neighbourhood_quiz_asks_what_its_cards_allow():
    """Multiple choice with enough answers to choose from, typed with too few, and the
    notes named when there are no cards."""
    long = "a note long enough to be named in a quiz, with a body of some length"
    notes = {str(i): Note(id=str(i), title=f"Note {i}", body=f"{i} is {long}") for i in range(4)}
    cards = [Flashcard(i, str(i), f"Question {i}?", f"Answer {i}", "basic") for i in range(4)]
    assert neighbourhood_quiz(notes, cards)[0] == "choice"
    mode, questions = neighbourhood_quiz(notes, cards[:1])
    assert mode == "typed" and [q.answer for q in questions] == ["Answer 0"]
    mode, questions = neighbourhood_quiz(notes, [])
    assert mode == "notes" and questions


def test_wikilink_and_card_parsing():
    links = find_wikilinks("a [[One]] supports:: [[Two|2]] [[Three#Section]] `[[code]]`")
    assert [(l.target, l.link_type, l.alias) for l in links][:3] == [
        ("One", None, None),
        ("Two", "supports", "2"),
        ("Three", None, None),
    ]
    cards = extract_inline_cards(
        "Q: Multi\nline?\nA: Yes\nand more\n\n```\nQ: not a card\nA: no\n```"
    )
    assert [(c.front, c.back) for c in cards] == [("Multi\nline?", "Yes\nand more")]


@pytest.mark.parametrize(
    "url,expected",
    [
        ("example.com", "https://example.com"),
        ("https://example.com/a?b=c", "https://example.com/a?b=c"),
        ("me@example.com", "mailto:me@example.com"),
        ("javascript:alert(1)", None),
        ("file:///C:/Windows", None),
        ("http://", None),
        ("ms-settings:display", None),
    ],
)
def test_url_normalization(url, expected):
    assert normalize_web_url(url) == expected


def test_protocol_urls():
    assert parse_app_url("zettelapp://note/20261027120000") == "20261027120000"
    assert parse_app_url("zettelapp://note/../../etc") is None
    assert parse_app_url("zettelapp://run/calc") is None
    assert parse_app_url("https://note/20261027120000") is None


def test_filenames_and_paths():
    assert safe_filename("CON") == "untitled"
    assert safe_filename('a<b>:"c"/d\\e|f?*') == "a-b---c--d-e-f--"
    assert safe_filename("  trailing. ") == "trailing"
    # Linux and Android count in bytes; only names that would not fit are cut shorter
    assert safe_filename("笔" * 100) == "笔" * 80
    assert safe_filename("😀" * 100) == "😀" * 61
    for bad in ("../x", "/abs", "C:/x", "a/../../b"):
        with pytest.raises(UnsafeInputError):
            safe_member_path(bad)
    assert str(safe_member_path("assets/x.png")) == "assets/x.png"


def test_image_sniffing():
    assert sniff_image_type(b"\x89PNG\r\n\x1a\n....") == "png"
    assert sniff_image_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "webp"
    assert sniff_image_type(b"<svg></svg>") is None
    assert sniff_image_type(b"MZ\x90\x00") is None


def test_mindmap_sanitizing():
    deep = {"text": "x", "children": []}
    node = deep
    for _ in range(100):
        child = {"text": "y", "children": []}
        node["children"].append(child)
        node = child
    clean = sanitize_mindmap(deep)
    depth, node = 0, clean
    while node["children"]:
        node = node["children"][0]
        depth += 1
    assert depth == 40
    assert sanitize_mindmap("not a dict") is None
    assert "note" not in sanitize_mindmap({"text": "a", "note": "../evil"})
