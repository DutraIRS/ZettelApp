"""The shortcuts that keep large vaults fluid give the same answers as the long way round."""

from __future__ import annotations

import dataclasses
import unicodedata
from datetime import datetime

import numpy as np
import pytest

from zettelapp.core import cluster, textutil
from zettelapp.core.importer import import_data
from zettelapp.core.models import Note
from zettelapp.core.proximity import MeaningIndex
from zettelapp.core.storage import Vault
from zettelapp.core.textutil import (
    WIKILINK_RE,
    Snippets,
    find_wikilinks,
    fold,
    snippet_around,
)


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


# --- the titles, read once -----------------------------------------------------------


def _statements(vault: Vault, work) -> list[str]:
    seen: list[str] = []
    vault.conn.set_trace_callback(seen.append)
    try:
        work()
    finally:
        vault.conn.set_trace_callback(None)
    return seen


def _title_reads(statements: list[str]) -> int:
    return sum(s.startswith("SELECT id, title FROM notes WHERE deleted = 0") for s in statements)


def test_many_links_read_the_titles_once(vault) -> None:
    notes = [vault.create_note(f"Idea {i}") for i in range(30)]
    found: list[str | None] = []
    seen = _statements(
        vault, lambda: found.extend(vault.resolve_title(f"idea {i}") for i in range(30))
    )
    assert found == [n.id for n in notes]
    assert _title_reads(seen) == 1


def test_an_import_reads_the_titles_once_it_has_made_the_notes(vault) -> None:
    data = {
        "format": "zettelapp",
        "version": 1,
        "notes": [
            {"id": f"202401010000{i:02}", "title": f"N{i}", "body": f"[[N{(i + 1) % 20}]]"}
            for i in range(20)
        ],
    }
    seen = _statements(vault, lambda: import_data(vault, data))
    assert len(vault.all_links()) == 20
    assert _title_reads(seen) == 1


def test_a_title_leads_where_the_notes_now_are(vault) -> None:
    first = vault.create_note("Tide")
    assert vault.resolve_title("TIDE ") == first.id
    second = vault.create_note("tide")
    assert vault.resolve_title("Tide") == first.id  # the oldest owns the title
    vault.trash_note(first.id)
    assert vault.resolve_title("Tide") == second.id
    vault.restore_note(first.id)
    assert vault.resolve_title("Tide") == first.id
    first.title = "Moon"
    vault.save_note(first)
    assert vault.resolve_title("Moon") == first.id
    assert vault.resolve_title("Tide") == second.id
    vault.purge_note(second.id)
    assert vault.resolve_title("Tide") is None


def test_a_title_undone_by_a_rollback_is_forgotten(vault) -> None:
    kept = vault.create_note("Kept")
    with pytest.raises(RuntimeError), vault.transaction():
        vault.create_note("Never was")
        assert vault.resolve_title("Never was")
        raise RuntimeError
    assert vault.resolve_title("Never was") is None
    assert vault.resolve_title("Kept") == kept.id


def test_a_title_written_by_another_program_is_seen(vault) -> None:
    note = vault.create_note("Here")
    assert vault.resolve_title("There") is None
    other = Vault.open(vault.folder)
    try:
        theirs = other.create_note("There")
        assert vault.resolve_title("There") == theirs.id
        other.trash_note(note.id)
        assert vault.resolve_title("Here") is None
    finally:
        other.close()


def test_a_read_only_vault_finds_titles(vault) -> None:
    note = vault.create_note("Seen")
    reader = Vault.open(vault.folder, readonly=True)
    try:
        assert reader.resolve_title("seen") == note.id
    finally:
        reader.close()


def test_creating_many_notes_looks_for_each_free_id_once(vault) -> None:
    made: list[str] = []
    seen = _statements(vault, lambda: made.extend(vault.create_note(str(i)).id for i in range(60)))
    assert made == sorted(set(made))
    looked = sum(s.startswith("SELECT 1 FROM notes WHERE id = ") for s in seen)
    assert looked < 60 * 4  # one by one from the clock's second would be some 1 800


def test_an_id_freed_by_a_rollback_is_used_again(vault) -> None:
    when = datetime(2026, 1, 1, 12, 0, 0)
    with pytest.raises(RuntimeError), vault.transaction():
        for _ in range(3):
            vault.create_note(note_id=vault.new_note_id(when))
        raise RuntimeError
    assert vault.new_note_id(when) == "20260101120000"


def test_an_earlier_time_still_gets_its_own_second(vault) -> None:
    late, early = datetime(2026, 1, 1, 12, 0, 0), datetime(2020, 5, 5, 8, 0, 0)
    for when in (late, late, early):
        vault.create_note(note_id=vault.new_note_id(when))
    assert vault.new_note_id(early) == "20200505080001"
    assert vault.new_note_id(late) == "20260101120002"


def test_emptying_the_trash_writes_to_the_disk_once(vault) -> None:
    for i in range(5):
        vault.trash_note(vault.create_note(str(i)).id)
    seen = _statements(vault, vault.empty_trash)
    assert seen.count("COMMIT") == 1
    assert vault.count_notes(deleted=True) == 0


@pytest.mark.parametrize(
    "text",
    [
        "",
        "[[",
        "a [[b]] c [[d|e]]",
        "supports::[[y]]\n[[z#h|w]]\nno link here\n[[ two words ]]",
        "[[a\nb]] then [[c]]",
        "supports::\n[[a]]",
        "t::  [[a]]\r\n[[b]]\r\n",
        "[[[a]]] ]] [[e]] [[",
    ],
)
def test_links_are_found_line_by_line_as_in_the_whole_text(text) -> None:
    whole = [(m.group("target").strip(), m.start(), m.end()) for m in WIKILINK_RE.finditer(text)]
    assert [(w.target, w.start, w.end) for w in find_wikilinks(text)] == whole


def test_the_phone_works_insights_out_again_only_after_a_change(tmp_path, monkeypatch) -> None:
    from zettelapp import mobile
    from zettelapp.core import network

    monkeypatch.setattr(mobile, "seed_new_vault", lambda vault: None)
    worked = []
    original = network.network_stats
    monkeypatch.setattr(
        network, "network_stats", lambda *a, **k: worked.append(a) or original(*a, **k)
    )
    session = mobile.Session(tmp_path / "vault")
    try:
        one = session.create_note("One", "text")
        two = session.create_note("Two", "text")
        assert session.insights_network()["parts"] == 2
        assert session.insights_network()["parts"] == 2 and len(worked) == 1
        session.add_link(one["id"], two["id"])
        assert session.insights_network()["parts"] == 1 and len(worked) == 2
    finally:
        session.close()
