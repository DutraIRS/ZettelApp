"""Link types written in the text: the \\ menu's logic, unknown names, and new types taking the
links already written with their name."""

import pytest

from zettelapp.core import type_names as tn
from zettelapp.core.models import LinkType, link_type_tokens
from zettelapp.core.storage import Vault


@pytest.fixture
def vault(tmp_path):
    vault = Vault.open(tmp_path / "vault")
    yield vault
    vault.close()


def _types(vault, note):
    return [(l.dst, l.type) for l in vault.links_from(note.id)]


@pytest.mark.parametrize(
    ("before", "typed"),
    [
        ("\\", ""),
        ("text \\sup", "sup"),
        ("- \\part of", "part of"),
        ("first\n\\é", "é"),
        ("a\\sup", None),  # C:\folder
        ("\\*", None),
        ("\\frac{", None),
        ("$x + \\fr", None),
        ("$$\nx + \\fr", None),
        ("$x$ \\sup", "sup"),
        ("`a \\sup", None),
        ("```\n\\sup", None),
        ("```\ncode\n```\n\\sup", "sup"),
        ("\\sup\n", None),
    ],
)
def test_where_the_menu_opens(before, typed):
    assert tn.menu_text(before) == typed


@pytest.mark.parametrize(
    ("after", "tail"),
    [
        ("", "::[["),
        (" and more", "::[["),
        ("[[B]]", "::"),
        (" \t[[B]] x", "::"),
        ("x [[B]]", "::[["),
    ],
)
def test_a_link_right_after_the_caret_takes_the_type(after, tail):
    assert tn.link_tail(after) == tail


def test_the_menu_has_directed_types_from_both_ends():
    types = [
        LinkType("part_of", "Part of", "Contains", "#111111"),
        LinkType("same", "Same as", "Same as", "#222222", directed=False),
    ]
    choices = tn.type_choices(types)
    assert [(c.name, c.label) for c in choices] == [
        ("part_of", "Part of"),
        ("contains", "Contains"),
        ("same", "Same as"),
    ]
    assert [c.name for c in tn.matching_types(choices, "")] == ["part_of", "contains", "same"]
    assert [c.name for c in tn.matching_types(choices, "part of")] == ["part_of"]
    assert [c.name for c in tn.matching_types(choices, "part_of")] == ["part_of"]
    assert [c.name for c in tn.matching_types(choices, "as")] == ["same"]
    assert tn.matching_types(choices, "frac") == []
    part, _contains, same = choices
    assert tn.begins(part, "par") and tn.begins(same, "same as")
    assert not tn.begins(same, "as")  # it only has it: Enter must not take it
    assert not tn.begins(part, "")


@pytest.mark.parametrize(
    ("typed", "can"),
    [("equivalent", True), ("equivalent to", True), ("É", False), ("x", False), ("a" * 40, False)],
)
def test_what_can_name_a_new_type(typed, can):
    assert tn.creatable(typed) is can


def test_every_choice_is_a_name_the_text_can_use(vault):
    types = vault.link_types()
    tokens = link_type_tokens(types)
    assert all(tokens[c.name][0] == c.type.id for c in tn.type_choices(types))


def test_unknown_names(vault):
    known = link_type_tokens(vault.link_types())
    text = "supports::[[A]] and Equivalent-to::[[B]] and [[C]]"
    assert [(u.name, u.target) for u in tn.unknown_types(text, known)] == [("Equivalent-to", "B")]
    assert text[slice(*tn.unknown_types(text, known)[0][1:3])] == "Equivalent-to"
    assert tn.unknown_in_line("`foo::[[A]]`", known) == []
    assert tn.label_of("equivalent_to") == "Equivalent to"


def test_the_type_a_slip_was_meant_to_be(vault):
    types = vault.link_types()
    assert tn.closest_type("suports", types).name == "supports"
    assert tn.closest_type("equivalent_to", types) is None


def test_a_new_type_takes_the_links_already_written(vault):
    b = vault.create_note("B")
    a = vault.create_note("A", "equivalent_to::[[B]]")
    assert _types(vault, a) == [(b.id, "related")]
    assert vault.unknown_link_types(a.id) == {(a.id, b.id): "equivalent_to"}
    assert vault.unknown_link_types(b.id) == {(a.id, b.id): "equivalent_to"}
    vault.save_link_type(LinkType("", "Equivalent to", "", "#123456", directed=False))
    assert _types(vault, a) == [(b.id, "equivalent_to")]
    assert vault.unknown_link_types(a.id) == {}


def test_a_reverse_name_turns_the_written_link_round(vault):
    b = vault.create_note("B")
    a = vault.create_note("A", "made_by::[[B]]")
    vault.save_link_type(LinkType("", "Makes", "Made by", "#123456"))
    assert _types(vault, a) == []
    assert _types(vault, b) == [(a.id, "makes")]


def test_renaming_a_type_takes_the_links_written_with_the_new_name(vault):
    b = vault.create_note("B")
    a = vault.create_note("A", "same_as::[[B]]")
    vault.save_link_type(LinkType("equal", "Equal", "", "#123456", directed=False))
    assert _types(vault, a) == [(b.id, "related")]
    vault.save_link_type(LinkType("equal", "Same as", "", "#123456", directed=False))
    assert _types(vault, a) == [(b.id, "equal")]


def test_a_name_a_type_no_longer_has_stops_meaning_it(vault):
    b = vault.create_note("B")
    a = vault.create_note("A", "same_as::[[B]]")
    vault.save_link_type(LinkType("equal", "Same as", "", "#123456", directed=False))
    assert _types(vault, a) == [(b.id, "equal")]
    vault.save_link_type(LinkType("equal", "Identical", "", "#123456", directed=False))
    assert _types(vault, a) == [(b.id, "related")]
    assert vault.unknown_link_types(a.id) == {(a.id, b.id): "same_as"}


def test_deleting_a_type_frees_a_name_it_hid(vault):
    b = vault.create_note("B")
    vault.save_link_type(LinkType("cause", "Cause", "", "#123456", directed=False))
    vault.save_link_type(LinkType("origin", "Cause", "", "#654321", directed=False))
    a = vault.create_note("A", "cause::[[B]]")
    assert _types(vault, a) == [(b.id, "cause")]  # a type's id comes before another's name
    vault.delete_link_type("cause")
    assert _types(vault, a) == [(b.id, "origin")]


def test_taking_links_leaves_the_notes_and_the_journal_alone(vault):
    vault.create_note("B")
    vault.create_note("A", "equivalent_to::[[B]]")
    rows = len(vault.changes())
    vault.save_link_type(LinkType("", "Equivalent to", "", "#123456"))
    assert len(vault.changes()) == rows  # what the text says is the note's, already there


def test_taking_links_does_not_touch_the_notes(vault):
    vault.create_note("B")
    a = vault.create_note("A", "equivalent_to::[[B]]")
    modified = vault.get_note(a.id).modified
    vault.save_link_type(LinkType("", "Equivalent to", "", "#123456"))
    assert vault.get_note(a.id).modified == modified
