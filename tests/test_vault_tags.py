"""Tags and the tag ontology (zettelapp/core/vault/tags.py)."""

import pytest

from zettelapp.core.storage import VaultError


def test_tag_ontology_supports_multiple_parents_and_expands_search(vault):
    note = vault.create_note("Bayesian", tags=["bayesian-inference"])
    vault.add_tag_relationship("mathematics", "bayesian-inference", "parent")
    vault.add_tag_relationship("statistics", "bayesian-inference", "parent")

    assert vault.tag_graph().descendants("mathematics") == {"bayesian-inference"}
    assert vault.search("tag:mathematics") == vault.search("tag:statistics") == [note.id]


def test_tag_ontology_synonyms_and_opt_in_related_search(vault):
    synonym_note = vault.create_note("Bayesian", tags=["bayes"])
    related_note = vault.create_note("Probability", tags=["probability"])
    vault.add_tag_relationship("bayesian", "bayes", "synonym")
    vault.add_tag_relationship("bayesian", "probability", "related")

    assert vault.search("tag:bayesian") == [synonym_note.id]
    assert set(vault.search("tag:bayesian", include_related_tags=True)) == {
        synonym_note.id,
        related_note.id,
    }


def test_tag_ontology_rejects_hierarchical_cycles(vault):
    vault.add_tag_relationship("a", "b", "parent")
    with pytest.raises(VaultError, match="cycle"):
        vault.add_tag_relationship("b", "a", "parent")


def test_tag_ontology_reaches_nested_tags_and_chains(vault):
    nested = vault.create_note("Nested", tags=["bayes/priors"])
    chained = vault.create_note("Chained", tags=["alias-of-child"])
    vault.add_tag_relationship("bayesian", "bayes", "synonym")
    vault.add_tag_relationship("stats", "bayesian", "parent")
    vault.add_tag_relationship("bayesian", "child", "parent")
    vault.add_tag_relationship("child", "alias-of-child", "synonym")

    assert vault.notes_with_tags(["stats"]) == {nested.id, chained.id}
    assert vault.notes_with_tags(["child"]) == {chained.id}


def test_tag_ontology_canonical_grouping(vault):
    vault.create_note("A", tags=["bayes"])
    vault.create_note("B", tags=["child"])
    vault.create_note("C", tags=["bayesian"])
    vault.add_tag_relationship("bayesian", "bayes", "synonym")
    vault.add_tag_relationship("stats", "bayesian", "parent")
    vault.add_tag_relationship("bayesian", "child", "parent")
    graph = vault.tag_graph()
    # synonyms share one name, and everything rolls up to the root, through synonyms too
    assert graph.canonical("bayes") == graph.canonical("bayesian") == "stats"
    assert graph.canonical("child") == "stats"
    assert graph.canonical("stats") == "stats"
    assert graph.canonical("unrelated") == "unrelated"


def test_a_tag_that_forms_no_group_stands_for_no_other(vault):
    vault.add_tag_relationship("culture", "languages", "parent")
    vault.add_tag_relationship("languages", "latin", "parent")
    vault.add_tag_relationship("grammar", "latin", "parent")
    vault.add_tag_relationship("languages", "idioms", "synonym")
    graph = vault.tag_graph()
    assert graph.canonical("latin") == "grammar"  # the first of two parents
    assert graph.canonical("latin", {"grammar"}) == "culture"  # the other one's root
    assert graph.canonical("latin", {"grammar", "culture"}) == "idioms"
    # A synonym is the same concept: it isn't a way back in for the tag left out.
    assert graph.canonical("latin", {"grammar", "culture", "languages"}) == "latin"
    assert graph.canonical("latin", {"grammar", "languages"}) == "culture"  # past the middle one
    assert graph.canonical("languages", {"culture", "idioms"}) == "languages"


def test_related_tags_are_one_step_away(vault):
    near = vault.create_note("Near", tags=["near"])
    vault.create_note("Far", tags=["far"])
    vault.add_tag_relationship("start", "near", "related")
    vault.add_tag_relationship("near", "far", "related")

    assert vault.notes_with_tags(["start"]) == set()
    assert vault.notes_with_tags(["start"], include_related=True) == {near.id}


def test_tag_relationships_have_no_duplicates_and_can_be_removed_either_way(vault):
    vault.add_tag_relationship("b", "a", "synonym")
    vault.add_tag_relationship("a", "b", "synonym")
    assert [(r.source, r.target) for r in vault.tag_relationships()] == [("a", "b")]
    vault.remove_tag_relationship("b", "a", "synonym")
    assert vault.tag_relationships() == []


@pytest.mark.parametrize(
    "source, target, relation",
    [("same", "same", "parent"), ("", "tag", "parent"), ("a", "b", "unknown")],
)
def test_bad_tag_relationships_are_refused(vault, source, target, relation):
    with pytest.raises(VaultError):
        vault.add_tag_relationship(source, target, relation)
    assert vault.tag_relationships() == []


def test_tag_filter_counts_what_the_filter_shows(vault):
    live = vault.create_note("Live", tags=["math/algebra"])
    gone = vault.create_note("Gone", tags=["math/algebra"])
    vault.trash_note(gone.id)
    vault.create_note("Only trash", tags=["unused"])
    vault.trash_note(vault.search("tag:unused")[0])
    vault.create_note("Other", tags=["bayes"])
    vault.add_tag_relationship("sciences", "math/algebra", "parent")
    vault.add_tag_relationship("empty-concept", "nothing-here", "parent")

    assert vault.tag_filter_counts() == [
        ("bayes", 1),
        ("math/algebra", 1),
        ("sciences", 1),
    ]
    assert vault.notes_with_tags(["sciences"]) >= {live.id}


def test_refreshing_tag_counts_needs_few_queries_however_large_the_ontology(vault):
    vault.create_note("Note", tags=["tag0"])
    with vault.transaction():
        for i in range(200):
            vault.add_tag_relationship(f"tag{i}", f"tag{i + 1}", "parent")
    queries = []
    vault.conn.set_trace_callback(queries.append)
    vault.tag_filter_counts()
    vault.conn.set_trace_callback(None)
    assert len(queries) < 10  # used to be thousands: a filter over them froze the app


def test_hashtags_in_the_text_become_tags(vault):
    note = vault.create_note("Tags", "About #learning and #Memory/long-term.", tags=["manual"])
    assert note.tags == ["learning", "manual", "memory/long-term"]
    assert vault.manual_tags(note.id) == ["manual"]
    assert vault.search("tag:learning") == [note.id]
    # Deleting the #tag from the text removes it, even when a caller passes every tag back.
    loaded = vault.get_note(note.id)
    loaded.body = "Only #learning now."
    vault.save_note(loaded)
    assert vault.get_note(note.id).tags == ["learning", "manual"]
    assert vault.manual_tags(note.id) == ["manual"]


def test_hashtags_ignore_code_links_and_headings():
    from zettelapp.core.textutil import extract_hashtags

    text = (
        "# Heading\n#real tag, `#code`, [[Note#Section]], [[#Heading]], [x](#anchor), "
        "https://example.com/#frag, &#123; and\n```\n#fenced\n```\n#trailing- #a/b/ #1st"
    )
    assert extract_hashtags(text) == ["a/b", "real", "trailing"]


def test_editor_says_which_tags_were_added_by_hand(vault):
    note = vault.create_note("Both", "Text with #idea", tags=["idea"])
    assert vault.manual_tags(note.id) == []  # given and written in the text: derived
    vault.save_note(note, manual_tags=["idea"])  # pinned in the tag box
    assert vault.manual_tags(note.id) == ["idea"]
    note.body = "No tag in the text any more"
    vault.save_note(note, manual_tags=["idea"])
    assert vault.get_note(note.id).tags == ["idea"]  # a pinned tag outlives the text
    vault.save_note(note, manual_tags=[])
    assert vault.get_note(note.id).tags == []
