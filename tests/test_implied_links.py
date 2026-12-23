"""Links that follow from those of a transitive type (zettelapp/core/implied.py)."""

import sqlite3

import pytest

from zettelapp.core import export as ex
from zettelapp.core.implied import Implications
from zettelapp.core.importer import import_path
from zettelapp.core.models import Link, LinkType
from zettelapp.core.storage import SCHEMA_VERSION, Vault

SAME = LinkType("equivalent_to", "Equivalent to", "", "#123456", directed=False, transitive=True)
PART = LinkType("part_of", "Part of", "Has part", "#654321", transitive=True)
CITES = LinkType("cites", "Cites", "Cited by", "#111111")


def _links(kind, *pairs):
    return [Link(src, dst, kind.id) for src, dst in pairs]


def _said(implied):
    return {(i.link.src, i.link.dst): i.through for i in implied}


def test_what_is_equivalent_to_the_same_note_is_equivalent():
    rules = Implications(_links(SAME, "ab", "bc"), [SAME])
    assert _said(rules.of("a")[0]) == {("a", "c"): ["b"]}
    assert _said(rules.of("c")[0]) == {("c", "a"): ["b"]}
    assert rules.of("b") == ([], False)  # it is linked to both itself
    assert [(l.src, l.dst, l.implied) for l in rules.between("abc")] == [("a", "c", True)]


def test_it_doesnt_matter_which_way_an_undirected_link_was_written():
    for pairs in (("ba", "bc"), ("ab", "cb"), ("ba", "cb")):
        rules = Implications(_links(SAME, *pairs), [SAME])
        assert _said(rules.of("a")[0]) == {("a", "c"): ["b"]}


def test_a_directed_type_is_followed_one_way():
    rules = Implications(_links(PART, ("wheel", "car"), ("car", "fleet"), ("seat", "car")), [PART])
    assert _said(rules.of("wheel")[0]) == {("wheel", "fleet"): ["car"]}  # and not to the seat
    assert _said(rules.of("fleet")[0]) == {("wheel", "fleet"): ["car"], ("seat", "fleet"): ["car"]}
    assert rules.of("car") == ([], False)


def test_the_path_reads_from_the_source_to_the_target():
    rules = Implications(_links(PART, "ab", "bc", "cd"), [PART])
    assert _said(rules.of("a")[0]) == {("a", "c"): ["b"], ("a", "d"): ["b", "c"]}
    assert _said(rules.of("d")[0])["a", "d"] == ["b", "c"]


def test_a_link_that_is_there_isnt_implied_too():
    rules = Implications(_links(SAME, "ab", "bc", "ac"), [SAME])
    assert not rules.of("a")[0] and not rules.between("abc")


def test_a_circle_ends_and_says_nothing_of_a_note_to_itself():
    rules = Implications(_links(PART, "ab", "bc", "ca", "aa"), [PART])
    assert _said(rules.of("a")[0]) == {("a", "c"): ["b"], ("b", "a"): ["c"]}
    assert all(l.src != l.dst for l in rules.between("abc"))


def test_types_dont_mix_and_others_imply_nothing():
    mixed = _links(SAME, "ab") + _links(PART, "bc") + _links(CITES, "ab", "bc")
    assert not Implications(mixed, [SAME, PART, CITES]).between("abc")


def test_only_the_nearest_are_listed_and_it_is_said_when_there_are_more():
    chain = [(f"n{i:03}", f"n{i + 1:03}") for i in range(10)]  # n000 implies 9 links
    rules = Implications(_links(PART, *chain), [PART])
    all_nine, more = rules.of("n000", nearest=9)
    assert len(all_nine) == 9 and not more
    near, more = rules.of("n000", nearest=3)
    assert [i.link.dst for i in near] == ["n002", "n003", "n004"] and more
    assert len(rules.between([f"n{i:03}" for i in range(11)], most=5)) == 5


# --- in a vault ---------------------------------------------------------------------------


def _chain(vault, kind=SAME):
    """Three notes linked in a row in their text, as the user writes them."""
    vault.save_link_type(kind)
    c = vault.create_note("Imperativo", "")
    b = vault.create_note("Imperative", "equivalent_to::[[Imperativo]]")
    a = vault.create_note("Imperativus", "equivalent_to::[[Imperative]]")
    return a, b, c


def test_implied_links_are_neither_stored_nor_counted_nor_written(vault):
    a, b, c = _chain(vault)
    bodies = {n.id: n.body for n in vault.all_notes()}
    ((link, through),), more = vault.implied_links(a.id)
    assert (link.src, link.dst, link.type, through) == (a.id, c.id, "equivalent_to", [b.id])
    assert link.implied and not more
    assert len(vault.implied_between([a.id, b.id, c.id])) == 1
    assert vault.implied_between([a.id, c.id])  # through a note the graph doesn't draw
    assert not vault.implied_between([a.id, b.id, c.id], ["equivalent_to"])
    assert vault.count_links() == 2 and len(vault.relations()) == 2
    assert {n.id: n.body for n in vault.all_notes()} == bodies


def test_what_followed_from_a_link_goes_with_it(vault):
    a, b, c = _chain(vault)
    b.body = ""
    vault.save_note(b)
    assert vault.implied_links(a.id) == ([], False)
    b.body = "equivalent_to::[[Imperativo]]"
    vault.save_note(b)
    assert vault.implied_links(a.id)[0]
    vault.trash_note(b.id)  # the note in between
    assert vault.implied_links(a.id) == ([], False)


def test_a_type_is_transitive_only_when_told_so(vault):
    assert not any(lt.transitive for lt in vault.link_types())
    a, _b, _c = _chain(vault)
    same = vault.link_type_map()["equivalent_to"]
    same.transitive = False
    vault.save_link_type(same)
    assert vault.implied_links(a.id) == ([], False)


def test_a_vault_from_before_is_opened_and_keeps_its_version(tmp_path):
    folder = tmp_path / "old"
    Vault.open(folder).close()
    conn = sqlite3.connect(folder / Vault.DB_NAME)
    conn.execute("ALTER TABLE link_types DROP COLUMN transitive")
    conn.commit()
    conn.close()

    only_read = Vault.open(folder, readonly=True)  # nothing may be added to it
    assert not any(lt.transitive for lt in only_read.link_types())
    only_read.close()

    vault = Vault.open(folder)
    assert vault.get_meta("schema_version") == str(SCHEMA_VERSION) == "8"  # 1.7.0 opens it too
    vault.save_link_type(PART)
    vault.close()
    vault = Vault.open(folder)
    assert [lt.id for lt in vault.link_types() if lt.transitive] == ["part_of"]
    vault.close()


def test_the_setting_goes_with_an_export(vault, tmp_path):
    _chain(vault)
    dest = tmp_path / "archive.zip"
    ex.export(vault, "archive", {n.id for n in vault.all_notes()}, dest)
    other = Vault.open(tmp_path / "other")
    import_path(other, dest)
    assert other.link_type_map()["equivalent_to"].transitive
    assert not other.link_type_map()["supports"].transitive
    other.close()


# --- what the phone gets ------------------------------------------------------------------


@pytest.fixture
def session(tmp_path, monkeypatch):
    from zettelapp import mobile

    monkeypatch.setattr(mobile, "seed_new_vault", lambda vault: None)
    s = mobile.Session(tmp_path / "vault")
    yield s
    s.close()


def test_the_phone_lists_and_draws_them(session):
    s = session
    made = s.save_link_type("", "Inside", "Holds", "#123456", True, transitive=True)
    assert made["transitive"]
    kept = s.save_link_type(made["id"], "Inside", "Contains", "#123456", True)
    assert kept["transitive"]  # an app that doesn't know the setting doesn't lose it
    a, b, c = (s.create_note(t)["id"] for t in ("Wheel", "Car", "Fleet"))
    s.add_link(a, b, made["id"])
    s.add_link(b, c, made["id"])

    (ahead,) = s.note_details(a)["implied"]
    assert (ahead["id"], ahead["outgoing"], ahead["label"]) == (c, True, "Inside")
    (behind,) = s.note_details(c)["implied"]
    assert (behind["id"], behind["outgoing"], behind["label"]) == (a, False, "Contains")
    assert ahead["via"] == behind["via"] == "Car" and not s.note_details(a)["implied_cut"]
    assert len(s.note_details(a)["links"]) == 1 and not s.note_details(b)["implied"]

    plain, drawn = s.graph(), s.graph(implied=True)
    assert len(plain["edges"]) == 2 and not any(e["implied"] for e in plain["edges"])
    (extra,) = (e for e in drawn["edges"] if e["implied"])
    assert (extra["src"], extra["dst"], len(drawn["edges"])) == (a, c, 3)
    assert drawn["nodes"] == plain["nodes"]  # no note moves
    assert not s.graph(implied=True, hidden_types=[made["id"]])["edges"]
