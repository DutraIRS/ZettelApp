"""The shortcuts that keep large vaults fluid give the same answers as the long way round."""

from __future__ import annotations

import dataclasses
import unicodedata

import numpy as np

from zettelapp.core import cluster, textutil
from zettelapp.core.models import Note
from zettelapp.core.proximity import MeaningIndex
from zettelapp.core.textutil import Snippets, fold, snippet_around


def _long_way(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def test_folding_is_the_same_for_every_character() -> None:
    characters = "".join(chr(c) for c in range(0x30000) if not 0xD800 <= c <= 0xDFFF)
    pieces = [characters[i : i + 991] for i in range(0, len(characters), 991)]
    for text in [*pieces, "plain ASCII Words_1", "Informação À ß ﬁ İstanbul", ""]:
        assert fold(text) == _long_way(text)


def test_a_remembered_snippet_follows_the_note_and_the_search(monkeypatch) -> None:
    body = "# Title\n\n" + "**bold** words and [[a link|an alias]] " * 20 + "needle at the end"
    stripped = []
    original = textutil.strip_markdown
    monkeypatch.setattr(textutil, "strip_markdown", lambda t: stripped.append(t) or original(t))
    snippets = Snippets()
    for words in ("", "needle", "alias", ""):
        assert snippets.around("n", body, words, 160) == snippet_around(body, words, 160)
    del stripped[:]
    snippets.around("n", body, "bold")
    assert not stripped  # the text was already stripped
    assert snippets.around("n", "changed text", "") == "changed text"
    assert snippets.around("other", body, "") == snippet_around(body, "")


def _notes() -> list[Note]:
    words = ("sea tide moon salt fern moss root leaf star comet orbit dust").split()
    return [
        Note(
            id=f"n{i:02}",
            title=f"{words[i % 12]} {words[(i * 5) % 12]}",
            body=" ".join(words[(i * k + k) % 12] for k in range(30)),
            tags=[words[i % 3]],
        )
        for i in range(60)
    ]


def test_a_remembered_meaning_index_equals_a_fresh_one(monkeypatch) -> None:
    notes = _notes()
    kept: dict = {}
    MeaningIndex(notes, kept)
    split = []
    original = cluster.tokenize
    monkeypatch.setattr(cluster, "tokenize", lambda t: split.append(t) or original(t))
    notes[3] = dataclasses.replace(notes[3], body="comet dust and a wholly new thought")
    again = MeaningIndex(notes, kept)
    assert split == [notes[3].title, notes[3].body]  # only the edited note
    monkeypatch.setattr(cluster, "tokenize", original)
    fresh = MeaningIndex(notes)
    np.testing.assert_array_equal(again.vectors, fresh.vectors)
    assert again.closeness("n03") == fresh.closeness("n03")


def test_the_phone_lays_the_graph_out_again_only_when_it_must(tmp_path, monkeypatch) -> None:
    from zettelapp import mobile
    from zettelapp.core import graph

    monkeypatch.setattr(mobile, "seed_new_vault", lambda vault: None)
    laid_out = []
    original = graph.force_layout
    monkeypatch.setattr(
        graph, "force_layout", lambda *a, **k: laid_out.append(a) or original(*a, **k)
    )
    session = mobile.Session(tmp_path / "vault")
    try:
        one = session.create_note("One", "text", tags=["a"])
        two = session.create_note("Two", "text", tags=["a"])
        first = session.graph()
        session.save_note(one["id"], "One", "other words")
        assert session.graph()["nodes"][0]["x"] == first["nodes"][0]["x"] and len(laid_out) == 1
        session.graph(dims=3)
        session.graph()
        assert len(laid_out) == 2  # 2D was still at hand
        session.add_link(one["id"], two["id"])
        session.graph()
        assert len(laid_out) == 3
        session.relayout()
        session.graph()
        assert len(laid_out) == 4
    finally:
        session.close()
