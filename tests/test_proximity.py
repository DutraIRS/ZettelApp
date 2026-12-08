"""Closeness to a note, by meaning and by links, and the search by meaning built on it."""

from __future__ import annotations

import random

from zettelapp.core.models import Link, Note
from zettelapp.core.proximity import MeaningIndex, link_closeness


def _two_subjects(count: int = 200) -> list[Note]:
    """Notes on plants or on the sea, a vault's worth (LSA needs more notes than dimensions):
    each draws words from its subject and a few from everywhere; every other plant note says
    "garden"."""
    rng = random.Random(3)
    plants = [f"plant{chr(97 + i // 26)}{chr(97 + i % 26)}" for i in range(60)]
    sea = [f"sea{chr(97 + i // 26)}{chr(97 + i % 26)}" for i in range(60)]
    anywhere = [f"misc{chr(97 + i // 26)}{chr(97 + i % 26)}" for i in range(600)]
    notes = []
    for k in range(count):
        plant = k % 2 == 0
        words = rng.sample(plants if plant else sea, 12) + rng.sample(anywhere, 6)
        if plant and k % 4 == 0:
            words.append("garden")
        note_id = f"{'p' if plant else 's'}{k:03}"
        notes.append(Note(id=note_id, title=words[0], body=" ".join(words)))
    return notes


def test_a_search_by_meaning_finds_the_subject_beyond_its_word() -> None:
    notes = _two_subjects()
    hits = MeaningIndex(notes).search("garden")
    saying = {n.id for n in notes if "garden" in n.body}
    assert hits and len(hits) <= MeaningIndex.SEARCH_HITS
    assert all(i.startswith("p") for i in hits)  # the sea never comes up
    assert hits.keys() & saying  # notes that say it
    assert hits.keys() - saying  # and plant notes that don't
    assert MeaningIndex(notes).search("xylophone") == {}


def test_a_search_by_meaning_needs_notes_to_learn_from() -> None:
    assert MeaningIndex([Note(id="a", title="Garden", body="garden")]).search("garden") == {}
    assert MeaningIndex([]).search("garden") == {}


def test_closeness_in_meaning_puts_the_same_subject_first() -> None:
    notes = _two_subjects(120)
    close = MeaningIndex(notes).closeness("p000")
    assert close["p000"] > 0.99
    ranked = sorted((i for i in close if i != "p000"), key=lambda i: -close[i])
    assert all(i.startswith("p") for i in ranked[:20])
    assert MeaningIndex(notes).closeness("unknown") == {}


def test_link_closeness_counts_the_links_between() -> None:
    links = [Link(src="a", dst="b"), Link(src="c", dst="b"), Link(src="c", dst="d")]
    assert link_closeness("a", links) == {"a": 1.0, "b": 0.5, "c": 1 / 3, "d": 0.25}
    assert link_closeness("x", links) == {"x": 1.0}
