"""Tests for the Qt-free facade the Android app calls (zettelapp.mobile)."""

from __future__ import annotations

import json
import queue
import threading
from datetime import date
from pathlib import Path

import pytest

from zettelapp import androidintegration, mobile, settings
from zettelapp.core.security import UnsafeInputError
from zettelapp.core.storage import Vault
from zettelapp.mobile import Session
from zettelapp.platforms import android


@pytest.fixture()
def s(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """A session on an empty vault in tmp (no starter notes). API keys stay in memory: never
    in this computer's Credential Manager or keyring."""
    from zettelapp.core import secrets

    monkeypatch.setattr(secrets, "secrets_available", lambda: False)
    monkeypatch.setattr(secrets, "_memory", {})
    monkeypatch.setattr(mobile, "seed_new_vault", lambda vault: None)
    session = Session(tmp_path / "vault")
    yield session
    session.close()


def call(method: str, **args) -> dict:
    return json.loads(mobile.call(method, json.dumps(args)))


def test_bootstrap_registers_dirs_and_activity(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    seen: dict = {}

    def fake_set_dirs(base, cache):
        seen["base"], seen["cache"] = base, cache

    monkeypatch.setattr(android, "set_dirs", fake_set_dirs)
    androidintegration.bootstrap(str(tmp_path / "f"), str(tmp_path / "c"), activity="act")
    assert seen == {"base": str(tmp_path / "f"), "cache": str(tmp_path / "c")}
    assert androidintegration._activity == "act"
    androidintegration.set_activity(None)


def test_call_returns_json_results_and_translated_errors(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(mobile, "seed_new_vault", lambda vault: None)
    monkeypatch.setattr(mobile, "_session", Session(tmp_path / "v"))
    try:
        started = call("start", language="en")
        assert started["ok"]["notes"] == 0 and started["ok"]["language"] == "en"
        created = call("create_note", title="Één", body="text")["ok"]
        assert call("read_note", note_id=created["id"])["ok"]["title"] == "Één"
        assert call("read_note", note_id="20000101000000")["error"] == "That note no longer exists."
        unknown = call("no_such_method")
        assert unknown["bug"] is True and "no_such_method" in unknown["error"]
        bad_args = call("read_note", wrong="x")
        assert bad_args["bug"] is True
    finally:
        mobile.close()


def test_the_first_vault_is_remembered_and_seeded_once(monkeypatch, tmp_path) -> None:
    from zettelapp.core.starter import create_starter_notes

    monkeypatch.setattr(mobile, "documents_dir", lambda: tmp_path / "Documents")
    monkeypatch.setattr(mobile, "seed_new_vault", create_starter_notes)
    first = Session()
    assert len(first.list_notes()) > 5
    folder = first.folder
    assert settings.get(settings.LAST_VAULT) == str(folder)
    for row in first.list_notes():
        first.trash_note(row["id"])
    first.empty_trash()
    first.close()
    again = Session()
    assert again.list_notes() == []  # an emptied vault stays empty on the next start
    assert again.folder == folder
    again.close()


def test_a_vault_chosen_by_an_older_version_is_found(monkeypatch, tmp_path) -> None:
    old = tmp_path / "old-vault"
    data = tmp_path / "data"
    data.mkdir()
    (data / "mobile-vault.json").write_text(json.dumps({"vault": str(old)}), encoding="utf-8")
    monkeypatch.setattr(mobile, "local_data_dir", lambda: data)
    monkeypatch.setattr(mobile, "documents_dir", lambda: tmp_path / "Documents")
    monkeypatch.setattr(mobile, "seed_new_vault", lambda vault: None)
    session = Session()
    session.list_notes()
    assert session.folder == old
    session.close()


def test_notes_round_trip_and_an_unchanged_save_keeps_the_date(s: Session) -> None:
    created = s.create_note("First", "# Hello\n\nBody text.", tags=["idea"])
    assert created["title"] == "First" and created["tags"] == ["idea"]
    saved = s.save_note(created["id"], "First (edited)", "Updated #topic", tags=["idea"])
    assert saved["title"] == "First (edited)"
    assert sorted(saved["tags"]) == ["idea", "topic"] and saved["manual_tags"] == ["idea"]
    again = s.save_note(created["id"], "First (edited)", "Updated #topic", tags=["idea"])
    assert again["modified"] == saved["modified"]
    copy = s.duplicate_note(created["id"])
    assert copy["title"] == "First (edited) (copy)" and copy["id"] != created["id"]


def test_the_list_sorts_filters_by_tag_and_searches_with_typos(s: Session) -> None:
    b = s.create_note("Bayesian inference", "Priors and posteriors.", tags=["statistics"])
    q = s.create_note("Quantum mechanics", "Waves.", tags=["physics"])
    s.save_note(b["id"], "Bayesian inference", "Priors and posteriors, touched.")
    assert [r["title"] for r in s.list_notes()] == ["Bayesian inference", "Quantum mechanics"]
    assert [r["title"] for r in s.list_notes(sort="title")][0] == "Bayesian inference"
    assert [r["id"] for r in s.list_notes(tags=["physics"])] == [q["id"]]
    assert [r["id"] for r in s.list_notes(query="Bayesan infrence")] == [b["id"]]
    found = s.list_notes(query="posteriors")
    assert found[0]["id"] == b["id"] and "posteriors" in found[0]["snippet"]


def test_search_feedback_counts_the_kinds_of_match_of_a_result(s: Session) -> None:
    from zettelapp import settings
    from zettelapp.core.adaptive import FeedbackModel

    b = s.create_note("Bayesian inference", "Priors and posteriors.")
    settings.put(settings.SEARCH_ADAPTIVE_ENABLED, True)
    settings.put(settings.SEARCH_ADAPTIVE_STATE, "")
    with pytest.raises(ValueError):
        s.search_feedback(b["id"], True)  # not found by a search yet
    assert [r["id"] for r in s.list_notes(query="posteriors")] == [b["id"]]
    s.search_feedback(b["id"], True)
    model = FeedbackModel.from_json(settings.get(settings.SEARCH_ADAPTIVE_STATE))
    assert model.relevant["lexical"] > 0 and not any(model.irrelevant.values())
    assert [r["id"] for r in s.list_notes(query="posteriors")] == [b["id"]]  # ranked with it


def _garden(s: Session) -> dict[str, str]:
    """Notes on two subjects: plants (some never say "garden") and the sea."""
    texts = {
        "Roses": "Roses in the garden need sun, compost and water.",
        "Tomatoes": "Tomatoes in the garden need sun, compost and water.",
        "Herbs": "Basil and thyme need sun, compost and water.",
        "Tides": "Tides follow the moon over the sea and the shore.",
        "Waves": "Waves break on the shore when the sea is rough.",
        "Boats": "Boats leave the shore when the sea is calm.",
    }
    return {title: s.create_note(title, body)["id"] for title, body in texts.items()}


def test_the_list_sorts_around_the_note_opened_last(s: Session) -> None:
    ids = _garden(s)
    near = [r["id"] for r in s.list_notes(sort="meaning", anchor=ids["Roses"])]
    assert near[0] == ids["Roses"]
    assert set(near[1:3]) == {ids["Tomatoes"], ids["Herbs"]}  # the plants before the sea
    s.add_link(ids["Tides"], ids["Waves"])
    s.add_link(ids["Waves"], ids["Boats"])
    far = [r["id"] for r in s.list_notes(sort="distance", anchor=ids["Tides"])]
    assert far[:3] == [ids["Tides"], ids["Waves"], ids["Boats"]]
    newest = [r["id"] for r in s.list_notes(sort="modified")]
    assert [r["id"] for r in s.list_notes(sort="meaning")] == newest  # nothing opened yet
    assert [r["id"] for r in s.list_notes(sort="distance", anchor="gone")] == newest


def test_a_search_finds_notes_close_in_meaning(s: Session, monkeypatch) -> None:
    from zettelapp.core.proximity import MeaningIndex

    ids = _garden(s)
    asked = []

    def by_meaning(index, words):  # what LSA finds in a big vault (see test_proximity)
        asked.append((words, len(index.position)))
        return {ids["Roses"]: 0.9, ids["Herbs"]: 0.6}

    monkeypatch.setattr(MeaningIndex, "search", by_meaning)
    found = {r["id"]: r for r in s.list_notes(query="garden tag:flowers")}
    assert asked == [("garden", 6)]  # the words, over every live note
    assert found == {}  # no note is tagged #flowers
    found = {r["id"]: r for r in s.list_notes(query="garden")}
    assert set(found) == {ids["Roses"], ids["Tomatoes"], ids["Herbs"]}
    assert not found[ids["Roses"]]["meaning"]  # it says "garden"
    assert found[ids["Herbs"]]["meaning"]  # only its meaning brought it
    s.trash_note(ids["Herbs"])
    assert ids["Herbs"] not in {r["id"] for r in s.list_notes(query="garden")}
    assert asked[-1] == ("garden", 5)  # the index was built again without it
    asked.clear()
    s.list_notes(query="garden", trash=True)
    assert asked == []  # the trash is searched by its words alone


def test_a_search_in_a_large_vault_keeps_its_index_through_a_few_edits(s: Session) -> None:
    ids = []
    with s.vault.bulk_writes():
        for i in range(200):
            ids.append(s.vault.create_note(f"Note {i}", f"moss fern word{i} leaf{i % 7}").id)
    s.list_notes(query="moss")
    kept = s._meaning
    s.save_note(ids[3], "Note 3", "heron by the river")
    assert ids[3] in {r["id"] for r in s.list_notes(query="heron")}  # by its words
    s.trash_note(ids[4])
    assert ids[4] not in {r["id"] for r in s.list_notes(query="word4")}
    assert s._meaning is kept
    assert s._meaning_index() is not kept[1]  # sorting by closeness asks for a recent one
    kept = s._meaning
    for i in range(5, 9):
        s.save_note(ids[i], f"Note {i}", "changed")
    s.list_notes(query="moss")
    assert s._meaning is not kept  # more than one change for each hundred notes


def test_trash_restore_and_purge(s: Session) -> None:
    note = s.create_note("Gone soon")
    s.trash_note(note["id"])
    assert s.list_notes() == [] and [r["id"] for r in s.list_notes(trash=True)] == [note["id"]]
    s.restore_note(note["id"])
    assert [r["id"] for r in s.list_notes()] == [note["id"]]
    s.trash_note(note["id"])
    s.purge_note(note["id"])
    assert s.list_notes(trash=True) == []


def test_a_mutual_link_is_listed_once_and_clozes_have_blanks(s: Session) -> None:
    a = s.create_note("A", "[[B]]")
    b = s.create_note("B", "related::[[A]]\n\n{{c1::Paris}} is the capital of France.")
    s.save_note(a["id"], "A", "[[B]] again")  # resolve the link now that B exists
    details = s.note_details(a["id"])
    assert [l["id"] for l in details["links"]] == [b["id"]] and details["backlinks"] == []
    assert details["links"][0]["from_text"] is True
    card = s.note_details(b["id"])["cards"][0]
    assert card["front"] == "[…] is the capital of France."
    assert card["back"] == "Paris is the capital of France."
    assert len(s.graph()["edges"]) == 1


def test_the_editor_is_told_what_link_types_fit_at_the_cursor(s: Session) -> None:
    b = s.create_note("B")
    a = s.create_note("A", "equivalent_to::[[B]]")
    menu = s.link_type_help("see \\contains")
    assert [c["insert"] for c in menu["choices"]] == ["contains::[["]
    assert (menu["back"], menu["ahead"], menu["create"]) == (len("\\contains"), 0, "")
    assert len(s.link_type_help("\\")["choices"]) > len(s.link_types())  # both directions
    ahead = s.link_type_help("\\contains", " [[B]] and more")  # a link there takes the type
    assert ([c["insert"] for c in ahead["choices"]], ahead["create_tail"]) == (["contains::"], "::")
    new = s.link_type_help("\\equivalent")
    assert (new["choices"], new["create_label"], new["create_tail"]) == ([], "Equivalent", "::[[")
    slip = s.link_type_help("x supo", "rts::[[B]]")
    assert (slip["choices"][0]["insert"], slip["back"], slip["ahead"]) == ("supports", 4, 3)
    assert slip["create"] == "suports"
    for before, after in (
        ("x ", "supports::[[B]]"),
        ("supp", "orts::[[B]]"),
        ("```\nfo", "o::[[B]]"),
    ):
        nothing = s.link_type_help(before, after)
        assert nothing["choices"] == [] and nothing["create"] == ""
    link = s.note_details(a["id"])["links"][0]
    assert (link["type"], link["label"], link["unknown"]) == (
        "related",
        "Related to",
        "equivalent_to",
    )
    astral = s.link_type_help("x a𝒜", "b::[[B]]")  # places are counted as Kotlin counts them
    assert (astral["create"], astral["back"], astral["ahead"]) == ("a𝒜b", 3, 1)
    s.save_link_type("", "Equivalent to", "", "#123456", False)
    assert "equivalent_to" in s.link_type_names()
    link = s.note_details(a["id"])["links"][0]
    assert (link["id"], link["type"], link["label"]) == (b["id"], "equivalent_to", "Equivalent to")
    assert link["unknown"] == ""
    with pytest.raises(UnsafeInputError):  # a new type doesn't write over another
        s.save_link_type("", "Supports", "", "#123456", True)


def test_links_by_hand_and_link_types(s: Session) -> None:
    a, b = s.create_note("A"), s.create_note("B")
    assert s.add_link(a["id"], b["id"], "supports")["added"] is True
    back = s.note_details(b["id"])["backlinks"]
    assert back[0]["id"] == a["id"] and back[0]["label"] == "Supported by"
    s.change_link_type(a["id"], b["id"], "supports", "contradicts")
    assert s.note_details(a["id"])["links"][0]["type"] == "contradicts"
    made = s.save_link_type("", "inspires", "inspired by", "#123456", True)
    assert made["id"] == "inspires"
    assert "inspires" in {t["id"] for t in s.link_types()}
    styled = s.save_link_type(
        "inspires", "inspires", "inspired by", "#123456", True, "dash_dot", "diamond", "circle"
    )
    assert (styled["line_style"], styled["arrow"], styled["start_arrow"]) == (
        "dash_dot",
        "diamond",
        "circle",
    )
    kept = s.save_link_type("inspires", "inspires", "inspired by", "#123456", True, "dotted")
    assert kept["start_arrow"] == "circle"  # not given: the start tip stays
    with pytest.raises(UnsafeInputError):
        s.save_link_type("inspires", "inspires", "", "#123456", True, "wavy")
    s.remove_link(a["id"], b["id"], "contradicts")
    assert s.note_details(a["id"])["links"] == []
    # adding the same link twice does nothing, unless the setting allows it (as on the desktop)
    assert s.add_link(a["id"], b["id"], "related")["added"] is True
    assert s.add_link(a["id"], b["id"], "related")["added"] is False
    settings.put(settings.LINKS_ALLOW_DUPLICATE, True)
    assert s.add_link(a["id"], b["id"], "related")["added"] is True


def test_the_reading_view_html_is_safe_and_links_resolve(s: Session) -> None:
    target = s.create_note("Target")
    note = s.create_note(
        "Note", "See [[Target]] and [[Nowhere]].\n\n- [ ] a task\n\n<script>x()</script>"
    )
    html = s.render(note["id"])["html"]
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert f'href="zettel:{target["id"]}"' in html and "zettel-new:" in html
    assert s.resolve_link(f"zettel:{target['id']}") == {"id": target["id"], "new_title": ""}
    assert s.resolve_link("zettel-new:Nowhere")["new_title"] == "Nowhere"
    ticked = s.toggle_task(note["id"], 0)
    assert "- [x] a task" in ticked["body"]


def test_pictures_are_served_from_the_vault_assets_address(s: Session, tmp_path) -> None:
    from tests.conftest import tiny_png

    picture = tmp_path / "photo.png"
    picture.write_bytes(tiny_png())
    added = s.add_image(str(picture))
    note = s.create_note("Pic", added["markdown"])
    assert mobile.ASSET_BASE + added["name"] in s.render(note["id"])["html"]


def test_the_title_image_is_one_of_the_note_pictures(s: Session, tmp_path) -> None:
    from tests.conftest import tiny_png

    (tmp_path / "a.png").write_bytes(tiny_png())
    (tmp_path / "b.png").write_bytes(tiny_png((200, 10, 10)))
    note = s.create_note("Pics")
    first = s.add_image(str(tmp_path / "a.png"), note["id"])
    second = s.add_image(str(tmp_path / "b.png"), note["id"])
    assert s.read_note(note["id"])["image"] == first["name"]  # the first one, as on the desktop
    body = f"{first['markdown']}\n{second['markdown']}\n{first['markdown']}"
    s.save_note(note["id"], "Pics", body)
    pictures = s.note_pictures(body)
    assert [p["name"] for p in pictures] == [first["name"], second["name"]]
    assert pictures[1]["url"] == mobile.ASSET_BASE + second["name"]
    assert s.set_title_image(note["id"], second["name"])["image"] == second["name"]
    assert s.set_title_image(note["id"], "")["image"] == ""
    with pytest.raises(ValueError):
        s.set_title_image(note["id"], "elsewhere.png")
    s.set_title_image(note["id"], first["name"])
    kept = s.save_note(note["id"], "Pics", second["markdown"])  # its picture taken out
    assert kept["image"] == ""


def test_web_links_and_formulas_are_written_as_on_the_desktop(s: Session) -> None:
    assert s.web_link("example.org/page", "An [example]")["markdown"] == (
        "[An (example)](https://example.org/page)"
    )
    assert (
        s.web_link("me@example.org")["markdown"] == "[mailto:me@example.org](mailto:me@example.org)"
    )
    with pytest.raises(UnsafeInputError):
        s.web_link("javascript:alert(1)")
    inline = s.formula("x^2\n+ 1")
    assert inline["markdown"] == "$x^2 + 1$" and "<msup>" in inline["html"] and not inline["error"]
    block = s.formula(r"\frac{a}{b}", display=True)
    assert block["markdown"] == r"$$\frac{a}{b}$$" and 'display="block"' in block["html"]
    broken = s.formula(r"\frac{a")
    assert broken["html"] == "" and broken["error"].startswith("Not understood:")
    assert s.formula("  ") == {"html": "", "error": "", "markdown": ""}


def test_review_uses_the_desktop_schedule_with_four_grades(s: Session) -> None:
    note = s.create_note("Cards", "Q: Capital of France?\nA: Paris")
    home = s.review_home()
    assert home["due"] == 1 and home["total"] == 1
    assert {m["id"] for m in home["modes"]} == {"flashcards", "choice", "typed", "notes"}
    [question] = s.start_quiz("flashcards")
    assert question["note_id"] == note["id"] and "Capital of France?" in question["prompt"]
    assert set(question["intervals"]) == {"again", "hard", "good", "easy"}
    assert question["intervals"]["again"] == 1
    graded = s.grade_card(question["card_id"], "good")
    assert graded["interval"] == question["intervals"]["good"]
    assert s.review_home()["due"] == 0
    assert s.check_typed("paris", "Paris")["score"] == 1.0


def test_a_quiz_draws_on_a_scope_as_on_the_desktop(s: Session) -> None:
    """The whole vault, a note and those near it, or a tag's notes; the neighbourhood quiz
    asks multiple choice when there are cards and names the notes otherwise."""
    a = s.create_note("A", "Q: One?\nA: 1", tags=["math"])
    b = s.create_note("B", "Q: Two?\nA: 2")
    c = s.create_note("C", "Q: Three?\nA: 3")
    far = s.create_note("Far", "Q: Four?\nA: 4", tags=["math"])
    s.add_link(a["id"], b["id"])
    s.add_link(b["id"], c["id"])
    assert s.review_home()["tags"] == [{"tag": "math", "count": 2}]

    def drawn(**scope) -> set[str]:
        return {q["note_id"] for q in s.start_quiz("typed", count=50, **scope)}

    assert drawn() == {a["id"], b["id"], c["id"], far["id"]}
    assert drawn(around=a["id"], depth=1) == {a["id"], b["id"]}
    assert drawn(around=a["id"], depth=2) == {a["id"], b["id"], c["id"]}
    assert drawn(tag="math") == {a["id"], far["id"]}
    assert len(s.start_quiz("typed", count=2)) == 2
    assert {q["kind"] for q in s.start_quiz("auto", around=a["id"])} == {"choice"}
    plain = [
        s.create_note(t, f"{t} is a note with no cards, long enough to be named.") for t in "PQR"
    ]
    s.add_link(plain[0]["id"], plain[1]["id"])
    s.add_link(plain[1]["id"], plain[2]["id"])
    named = s.start_quiz("auto", around=plain[1]["id"])
    assert named and all("Which note is this?" in q["prompt"] for q in named)


def test_the_graph_is_laid_out_and_a_local_graph_keeps_near_notes(s: Session) -> None:
    a, b, c, far = (s.create_note(t) for t in ("A", "B", "C", "Far"))
    s.add_link(a["id"], b["id"])
    s.add_link(b["id"], c["id"])
    whole = s.graph()
    assert {n["id"] for n in whole["nodes"]} == {a["id"], b["id"], c["id"], far["id"]}
    assert all(0 <= n["x"] <= 1 and 0 <= n["y"] <= 1 for n in whole["nodes"])
    assert s.graph() == whole  # the cached layout comes back unchanged
    local = s.graph(center=a["id"], depth=1)
    assert {n["id"] for n in local["nodes"]} == {a["id"], b["id"]}


def test_the_graph_has_the_desktops_tools(s: Session) -> None:
    a = s.create_note("Bees", "Pollination by bees.", tags=["nature"])
    b = s.create_note("Flowers", "Flowers need bees.", tags=["nature", "todo"])
    c = s.create_note("Taxes", "Forms and deadlines.", tags=["admin"])
    s.add_link(a["id"], b["id"], "supports")
    by_tag = s.graph()
    group = {n["id"]: n["group"] for n in by_tag["nodes"]}
    assert by_tag["groups"][group[a["id"]]] == "#nature" and group[a["id"]] == group[b["id"]]
    assert by_tag["quality"] and by_tag["dims"] == 2
    # 3D: every note has a depth too, inside the unit box
    deep = s.graph(dims=3, group=True)
    assert all(0 <= n["z"] <= 1 for n in deep["nodes"]) and deep["dims"] == 3
    # the filters: a hidden tag hides its notes, a hidden link type its links
    assert {n["id"] for n in s.graph(hidden_tags=["admin"])["nodes"]} == {a["id"], b["id"]}
    assert len({n["id"] for n in s.graph(hidden_tags=["todo"], any_tag=False)["nodes"]}) == 3
    assert not s.graph(hidden_types=["supports"])["edges"]
    plain = s.graph(color_by="none")
    assert not plain["groups"] and all(n["group"] is None for n in plain["nodes"])
    assert s.graph(color_by="kmeans", k=2)["quality"]  # three notes are enough to cluster
    frames = s.diffusion(a["id"], [n["id"] for n in by_tag["nodes"]])
    assert len(frames) == 5 and frames[0] == {a["id"]: 1.0} and b["id"] in frames[-1]
    assert c["id"] not in frames[-1]  # not linked: the influence never reaches it
    # Recompute layout starts afresh: the same graph, the notes elsewhere
    where = {n["id"]: (n["x"], n["y"]) for n in s.graph()["nodes"]}
    assert {n["id"]: (n["x"], n["y"]) for n in s.graph()["nodes"]} == where  # kept
    s.relayout()
    assert {n["id"]: (n["x"], n["y"]) for n in s.graph()["nodes"]} != where


def test_an_ungrouped_parent_tag_gathers_no_child_tags(s: Session) -> None:
    s.create_note("Rosa", "", tags=["languages", "latin"])
    s.create_note("Logos", "", tags=["languages", "greek"])
    s.vault.add_tag_relationship("languages", "latin", "parent")
    s.vault.add_tag_relationship("languages", "greek", "parent")
    assert s.graph()["groups"] == ["#languages"]
    assert sorted(s.graph(ungrouped_tags=["languages"])["groups"]) == ["#greek", "#latin"]
    both = s.graph(ungrouped_tags=["languages"], overlap=True)
    assert sorted(both["groups"]) == ["#greek", "#latin"]


def test_the_tag_ontology_is_a_graph_too(s: Session) -> None:
    s.create_note("Bees", "", tags=["bees"])
    s.add_tag_relationship("insects", "bees", "parent")
    onto = s.tag_ontology_graph()
    nodes = {n["id"]: n for n in onto["nodes"]}
    assert set(nodes) == {"insects", "bees"}
    assert nodes["bees"]["group"] == 0 and nodes["insects"]["group"] is None  # only in it
    assert onto["edges"] == [{"src": "insects", "dst": "bees", "type": "parent"}]
    assert {t["id"] for t in onto["types"]} == {"parent", "synonym", "related"}


def test_suggestions_learn_from_feedback(s: Session) -> None:
    s.put_setting(settings.SUGGEST_MIN_PROB, 0.0)  # an untrained model is unsure of everything
    base = s.create_note("Spaced repetition", "Reviewing flashcards at growing intervals.")
    near = s.create_note("Flashcards", "Spaced repetition reviews flashcards at intervals.")
    for i in range(6):
        s.create_note(f"Cooking {i}", "Recipes with onions and garlic and olive oil.")
    found = s.suggestions(base["id"])
    assert found and found[0]["id"] == near["id"] and found[0]["reasons"]
    s.suggestion_feedback(base["id"], near["id"], accepted=False)
    assert near["id"] not in {f["id"] for f in s.suggestions(base["id"])}
    s.forget_dismissed_suggestions()
    assert near["id"] in {f["id"] for f in s.suggestions(base["id"])}


def test_suggestions_weigh_only_the_chosen_features(s: Session) -> None:
    assert all(f["on"] for f in s.suggestion_features())
    s.put_setting(settings.SUGGEST_MIN_PROB, 0.0)
    s.put_setting(settings.SUGGEST_FEATURES, ["tags", "no such feature"])
    assert [f["key"] for f in s.suggestion_features() if f["on"]] == ["tags"]
    base = s.create_note("Spaced repetition", "Reviewing flashcards.", tags=["memory"])
    s.create_note("Flashcards", "Spaced repetition reviews flashcards.", tags=["memory"])
    s.create_note("Cooking", "Recipes with onions.")
    reasons = {r for f in s.suggestions(base["id"]) for r in f["reasons"]}
    assert reasons <= {"Shared tags (Jaccard)"}


def test_insights_and_settings(s: Session) -> None:
    a = s.create_note("A", "one two three", tags=["x"])
    s.create_note("B")
    data = s.insights()
    assert data["notes"] == 2 and data["unlinked"] == 2 and data["words"] == 3
    assert len(data["months"]) == 12 and data["months"][-1]["count"] == 2
    assert data["top_tags"] == [{"tag": "x", "count": 1}]
    assert data["orphans"][0]["id"] in {a["id"], s.list_notes()[0]["id"]}
    s.put_setting(settings.NOTES_SORT, "title")
    assert s.get_settings([settings.NOTES_SORT]) == {settings.NOTES_SORT: "title"}


def test_insights_topics_and_network(s: Session) -> None:
    ids = {}
    for title, body in (
        ("Tides", "the moon pulls the sea into tides"),
        ("Waves", "wind on the sea makes waves and tides"),
        ("Boats", "boats sail the sea on waves"),
        ("Bread", "flour water yeast bake bread"),
        ("Cake", "flour sugar eggs bake cake"),
        ("Pizza", "flour yeast tomato bake pizza"),
    ):
        ids[title] = s.create_note(title, body)["id"]
    s.add_link(ids["Tides"], ids["Waves"])
    s.add_link(ids["Waves"], ids["Boats"])
    s.add_link(ids["Bread"], ids["Cake"])
    topics = s.insights_topics()
    assert sum(t["count"] for t in topics) == 6 and topics[0]["label"].startswith("1: ")
    net = s.insights_network()
    assert net["parts"] == 3 and net["largest"] == 0.5  # sea, baking, and Pizza alone
    assert net["degrees"] == [
        {"label": "0", "count": 1},
        {"label": "1", "count": 4},
        {"label": "2", "count": 1},
    ]
    assert net["power_law"] is None  # far too few notes to fit
    assert net["bridges"] == [{"id": ids["Waves"], "title": "Waves", "share": 0.1}]  # 1 of 10 pairs
    assert net["central"][0]["id"] == ids["Waves"]


def test_alarms_are_set_scheduled_and_announced_once(s: Session) -> None:
    soon = s.create_note("Call the bank", "About the **loan**")
    later = s.create_note("Renew passport")
    shown = s.set_alarm(soon["id"], "2020-01-02T09:00:00+01:00")
    assert shown["alarm"] == "2020-01-02T08:00:00+00:00"
    s.set_alarm(later["id"], "2999-05-01T10:30:00+00:00")
    assert [r["alarm"] for r in s.list_notes() if r["id"] == soon["id"]] == [True]
    pending = s.pending_alarms()
    assert [a["id"] for a in pending] == [soon["id"], later["id"]]
    assert pending[0]["text"] == "About the loan"
    assert [a["title"] for a in s.take_due_alarms()] == ["Call the bank"]
    assert s.take_due_alarms() == []  # announced once
    assert [a["id"] for a in s.pending_alarms()] == [later["id"]]
    assert s.set_alarm(later["id"], "")["alarm"] == ""
    assert s.pending_alarms() == []
    with pytest.raises(ValueError):
        s.set_alarm(later["id"], "tomorrow")


def test_mindmap_from_links_and_as_freemind(s: Session) -> None:
    a = s.create_note("Alpha")
    b = s.create_note("Beta")
    with pytest.raises(mobile.VaultError):
        s.mindmap_from_links(a["id"])
    s.add_link(a["id"], b["id"])
    made = s.mindmap_from_links(a["id"])
    assert made["root"]["text"] == "Alpha" and made["left_out"] == 0
    assert s.mindmap(a["id"])["root"] is None  # not saved until the app saves it
    xml = s.mindmap_freemind(made["root"])["text"]
    assert xml.startswith("<map") and 'TEXT="Beta"' in xml


def test_titles_complete_links(s: Session) -> None:
    s.create_note("Alpha")
    beta = s.create_note("Alphabet")
    s.create_note("Gamma alpha")
    assert [t["title"] for t in s.titles("alph")] == ["Alpha", "Alphabet", "Gamma alpha"]
    assert "Alphabet" not in [t["title"] for t in s.titles("alph", exclude=beta["id"])]


def test_reading_spacing_is_roomier_on_a_phone_until_chosen(s: Session) -> None:
    keys = [settings.PREVIEW_LINE_SPACING, settings.PREVIEW_PARAGRAPH_SPACING]
    shown = s.render(text="Text")
    assert (shown["line_spacing"], shown["paragraph_spacing"]) == (160, 80)
    assert list(s.get_settings(keys).values()) == [160, 80]
    s.put_setting(settings.PREVIEW_LINE_SPACING, 125)
    s.put_setting(settings.PREVIEW_PARAGRAPH_SPACING, 0)
    shown = s.render(text="Text")
    assert (shown["line_spacing"], shown["paragraph_spacing"]) == (125, 0)


def test_formulas_render_as_mathml(s: Session) -> None:
    html = s.render(text=r"Inline $x^2$ and $\nope$")["html"]
    assert '<math dir="ltr"><semantics><msup><mi>x</mi><mn>2</mn></msup>' in html
    assert r"<code>\nope</code>" in html  # what it cannot read stays the source
    cards = s.render_markdown([r"$$\frac{1}{2}$$"])
    assert '<math display="block" dir="ltr">' in cards[0]


def test_mindmap_is_edited_and_turned_into_notes(s: Session) -> None:
    note = s.create_note(title="Plan")
    empty = s.mindmap(note["id"])
    assert empty["root"] is None and empty["max_nodes"] > 0 and empty["max_depth"] > 0
    root = {"id": "r1", "text": "Plan", "children": [{"id": "c1", "text": "Idea", "children": []}]}
    saved = s.save_mindmap(note["id"], root)["root"]
    assert saved["children"][0]["text"] == "Idea"
    assert s.read_note(note["id"])["has_mindmap"] is True
    made = s.mindmap_to_notes(note["id"])
    assert len(made["created"]) == 2  # the central idea and its branch
    assert made["root"]["children"][0]["note"] == made["created"][1]
    assert s.mindmap_to_notes(note["id"])["created"] == []  # nothing new the second time
    run = s.vault.changes(limit=1)[0].batch  # of its own, so the history can undo just it
    assert {c.target for c in s.vault.changes(batch=run) if c.action == "note.create"} == set(
        made["created"]
    )
    assert note["id"] not in made["created"]
    s.trash_note(made["created"][1])  # its idea shows no note, and gets a new one
    assert "note" not in s.mindmap(note["id"])["root"]["children"][0]
    again = s.mindmap_to_notes(note["id"])
    assert len(again["created"]) == 1
    assert again["root"]["children"][0]["note"] == again["created"][0]
    assert s.save_mindmap(note["id"], None)["root"] is None
    assert s.read_note(note["id"])["has_mindmap"] is False
    with pytest.raises(mobile.VaultError):
        s.mindmap_to_notes(note["id"])


def test_a_mindmap_past_the_limits_is_refused(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(mobile, "seed_new_vault", lambda vault: None)
    monkeypatch.setattr(mobile, "_session", Session(tmp_path / "v"))
    try:
        note = call("create_note", title="Deep")["ok"]
        root: dict = {"id": "n0", "text": "0", "children": []}
        node = root
        for depth in range(1, 60):
            child = {"id": f"n{depth}", "text": str(depth), "children": []}
            node["children"].append(child)
            node = child
        refused = call("save_mindmap", note_id=note["id"], root=root)
        assert "deeper" in refused["error"] and "bug" not in refused
    finally:
        mobile.close()


def test_a_note_history_compares_versions_and_restores_one(s: Session) -> None:
    note = s.create_note(title="Fox", body="The quick fox")
    s.open_note(note["id"])  # a new edit in the journal, as opening the note does
    s.save_note(note["id"], title="Fox", body="The slow fox", tags=["animal"])
    versions = s.note_history(note["id"])
    assert [v["what"] for v in versions] == ["Note edited", "Note created"]
    assert versions[0]["current"] and not versions[0]["restorable"]
    assert versions[1]["restorable"] and versions[1]["who"] == "You"
    edit = s.note_version(note["id"], versions[0]["id"])
    assert ["-", "quick"] in edit["runs"] and ["+", "slow"] in edit["runs"]
    assert "Tags added: animal" in edit["summary"]
    created = s.note_version(note["id"], versions[1]["id"])
    assert created["title"] == "Fox" and created["runs"] == [["=", "The quick fox"]]
    restored = s.restore_version(note["id"], versions[1]["id"])
    assert restored["body"] == "The quick fox"
    assert len(s.note_history(note["id"])) == 3  # the restore is a version of its own
    with pytest.raises(mobile.VaultError):
        s.note_version(note["id"], 999_999)


def test_activity_lists_changes_and_undoes_a_batch(s: Session) -> None:
    a = s.create_note(title="Alpha")
    b = s.create_note(title="Beta")
    s.add_link(a["id"], b["id"])
    rows = s.activity()["rows"]
    assert rows[0]["what"] == "Linked «Alpha» → «Beta» (Related to)"
    assert rows[-1]["what"] == "Created «Alpha»" and rows[-1]["note"] == a["id"]
    assert s.activity(actor="sync")["rows"] == []
    batch = rows[0]["batch"]
    count = s.batch_size(batch)["count"]
    assert count >= 1 and rows[0]["can_undo"]
    assert s.undo_batch(batch)["count"] == count
    after = s.activity()["rows"]
    assert all(r["undone"] for r in after if r["batch"] == batch)
    assert s.batch_size(batch)["count"] == 0
    assert s.activity()["conflicts"] == 0 and s.conflicts() == []


def test_the_vault_exports_as_markdown_and_comes_back_in_another(s: Session, tmp_path) -> None:
    from tests.conftest import tiny_png

    picture = tmp_path / "photo.png"
    picture.write_bytes(tiny_png())
    added = s.add_image(str(picture))
    s.create_note("First", "See [[Second]] " + added["markdown"])
    s.create_note("Second", "Q: Why?\nA: Because.")
    gone = s.create_note("Gone", "in the trash")
    s.trash_note(gone["id"])
    out = tmp_path / "cache" / "export.zip"
    out.parent.mkdir()
    counts = s.export_vault("markdown", str(out))
    assert counts == {"notes": 2, "links": 1, "cards": 1, "images": 1}
    staged = tmp_path / "import" / "My notes.zip"  # the app stages it under its own name
    staged.parent.mkdir()
    staged.write_bytes(out.read_bytes())
    other = Session(tmp_path / "other")
    try:
        result = other.import_file(str(staged))
        assert result["notes"] == 2 and result["images"] == 1 and result["opened"] is None
        titles = {row["title"] for row in other.list_notes()}
        assert titles == {"First", "Second"}
        linked = other.list_notes(query="First")[0]
        assert other.note_details(linked["id"])["links"]  # the link came back from the text
        imports = other.vault.changes(actor="import", limit=10)
        assert imports and {c.via for c in imports} == {"My notes.zip"}
    finally:
        other.close()


def test_a_markdown_file_opened_from_another_app_becomes_a_note(s: Session, tmp_path) -> None:
    staged = tmp_path / "Shopping list.md"
    staged.write_text("# Shopping list\n\n- bread\n- #errands", encoding="utf-8")
    result = s.import_file(str(staged))
    assert result["notes"] == 1
    note = s.read_note(result["opened"])
    assert note["title"] == "Shopping list" and "errands" in note["tags"]


def test_import_and_export_outlive_an_emptied_cache(s: Session, tmp_path, monkeypatch) -> None:
    import tempfile

    gone = tmp_path / "cache" / "chaquopy" / "tmp"  # where Chaquopy points TMPDIR
    monkeypatch.setenv("TMPDIR", str(gone))
    monkeypatch.setattr(tempfile, "tempdir", None)
    s.create_note("Cards", "Q: One?\nA: Uno.")
    zipped = tmp_path / "notes.zip"
    s.export_vault("markdown", str(zipped))
    s.export_vault("anki", str(tmp_path / "cards.apkg"))
    assert s.import_file(str(zipped))["notes"] == 1  # unpacked under TMPDIR, made again
    assert gone.is_dir()


def test_a_note_has_a_source_link_and_hand_made_flashcards(s: Session) -> None:
    note = s.create_note("Bees", "Q: Who pollinates?\nA: Bees")
    saved = s.save_note(note["id"], "Bees", note["body"], url=" https://example.org/bees ")
    assert saved["url"] == "https://example.org/bees"
    with pytest.raises(mobile.VaultError):
        s.save_note(note["id"], "Bees", note["body"], url="javascript:alert(1)")
    assert s.save_note(note["id"], "Bees", note["body"], url="")["url"] == ""
    assert s.check_source_url("example.org/bees")["url"] == "https://example.org/bees"
    assert s.check_source_url("javascript:alert(1)")["error"]
    # a card by hand: added, edited (to a cloze), deleted
    card = s.save_card(note["id"], "Honey is made by?", "Bees")
    assert card["text_front"] == "Honey is made by?" and not card["from_text"]
    cloze = s.save_card(note["id"], "{{c1::Bees}} make honey", "", card["id"], kind="cloze")
    assert cloze["id"] == card["id"] and cloze["kind"] == "cloze"
    assert cloze["text_front"] == "{{c1::Bees}} make honey" and "Bees" not in cloze["front"]
    with pytest.raises(mobile.VaultError):
        s.save_card(note["id"], "   ")
    # the card from the text's Q: and A: lines is edited in the text, not here
    inline = next(c for c in s.note_details(note["id"])["cards"] if c["from_text"])
    with pytest.raises(mobile.VaultError):
        s.save_card(note["id"], "Changed", "", inline["id"])
    with pytest.raises(mobile.VaultError):
        s.delete_card(inline["id"])
    s.delete_card(card["id"])
    assert [c["id"] for c in s.note_details(note["id"])["cards"]] == [inline["id"]]


def test_flashcards_export_as_an_anki_package(s: Session, tmp_path) -> None:
    import zipfile

    s.create_note("Cards", "Q: One?\nA: Uno.\n\nThe {{c1::cloze}} too.")
    out = tmp_path / "cards.apkg"
    counts = s.export_vault("anki", str(out))
    assert counts["cards"] == 2
    with zipfile.ZipFile(out) as package:
        assert any(name.startswith("collection.anki2") for name in package.namelist())


def test_every_desktop_format_exports_a_scope(s: Session, tmp_path) -> None:
    a = s.create_note("A", "Links to [[B]].", tags=["keep"])
    b = s.create_note("B", "Links to [[C]].")
    s.create_note("C", "The end of the chain.", tags=["keep"])
    s.create_note("Far", "Nobody links here.")
    formats = s.export_formats()
    keys = [f["key"] for f in formats]
    assert keys == ["archive", "markdown", "html", "json", "graphml", "dot", "anki"]
    assert all(f["label"] and f["extension"].startswith(".") for f in formats)
    for key, ext in zip(keys, (f["extension"] for f in formats), strict=True):
        out = tmp_path / f"all{ext}"
        assert s.export_vault(key, str(out))["notes"] == 4 and out.stat().st_size > 0
    near = s.export_vault("json", str(tmp_path / "near.json"), around=a["id"], depth=1)
    assert (near["notes"], near["links"]) == (2, 1)
    titles = {n["title"] for n in json.loads((tmp_path / "near.json").read_text("utf-8"))["notes"]}
    assert titles == {"A", "B"}
    assert s.export_vault("json", str(tmp_path / "tag.json"), tag="keep")["notes"] == 2
    assert b["id"]


def test_the_vault_is_backed_up_once_a_day_and_its_history_can_be_cleared(s: Session) -> None:
    note = s.create_note("Kept", "first")
    s.save_note(note["id"], "Kept", "second")
    s.start()  # the app's first call makes the day's copy
    info = s.backup_info()
    assert info["copies"] == 1 and info["last"] == date.today().isoformat()
    s.start()
    assert s.backup_info()["copies"] == 1  # once a day
    settings.put(settings.BACKUP_KEEP, 2)
    for _ in range(3):
        now = s.backup_now()
    assert now["copies"] <= 2 and now["name"].startswith("zettel-")
    assert s.vault.changes(limit=10)
    s.clear_history()
    assert not s.vault.changes(limit=10)
    settings.put(settings.BACKUP_ENABLED, False)
    assert s.backup_info()["enabled"] is False


SEP = chr(0x1F)  # how Anki joins a note's fields


class FakeAnkiDroid:
    """What core/AnkiDroid.kt offers, over a dict of notes, as AnkiDroid's provider keeps them."""

    def __init__(self) -> None:
        self.notes: dict[int, dict] = {}
        self.models: dict[str, tuple[int, str, bool]] = {}
        self.media_names: dict[str, str] = {}

    def deck(self, name: str) -> int:
        return 7

    def model(self, name, fields, css, card, qfmt, afmt, cloze) -> int:
        made = self.models.setdefault(name, (100 + len(self.models), fields, cloze))
        return made[0]

    def find(self, query: str) -> int:
        key = query.strip('"').removeprefix("CardKey:")
        return next((i for i, n in self.notes.items() if n["flds"].split(SEP)[4] == key), -1)

    def exists(self, note_id: int) -> bool:
        return note_id in self.notes

    def add(self, model: int, deck: int, flds: str, tags: str) -> int:
        note_id = max(self.notes, default=1000) + 1
        self.notes[note_id] = {"mid": model, "deck": deck, "flds": flds, "tags": tags}
        return note_id

    def update(self, note_id: int, flds: str, tags: str) -> bool:
        if note_id not in self.notes:
            return False
        self.notes[note_id].update(flds=flds, tags=tags)
        return True

    def media(self, path: str, name: str) -> str:
        assert Path(path).is_file()
        return self.media_names.setdefault(name, "zettel_" + name)


def test_flashcards_go_to_ankidroid_and_update_there(s: Session, tmp_path, monkeypatch) -> None:
    import base64
    import sys
    import types

    fake = FakeAnkiDroid()
    bridge = types.ModuleType("java")
    bridge.jclass = lambda name: fake if name.endswith(".core.AnkiDroid") else None
    monkeypatch.setitem(sys.modules, "java", bridge)
    with pytest.raises(mobile.VaultError):
        s.send_to_ankidroid()  # nothing to send yet

    png = tmp_path / "dot.png"
    png.write_bytes(
        base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR4nGNgYAAAAAMAAWgmWQ0AAAAASUVORK5CYII="
        )
    )
    picture = s.add_image(str(png))["markdown"]
    note = s.create_note("Cards", f"Q: One?\nA: Uno. {picture}\n\nThe {{{{c1::cloze}}}} too.")
    s.save_note(note["id"], "Cards", s.read_note(note["id"])["body"], ["languages"], "")
    assert s.send_to_ankidroid() == {"added": 2, "updated": 0, "failed": 0, "errors": []}
    basic, cloze = sorted(fake.notes.values(), key=lambda n: n["mid"])
    assert fake.models["ZettelApp Cloze"][2] and not fake.models["ZettelApp Basic"][2]
    front, back, source, zettel_id, _key = basic["flds"].split(SEP)
    assert "One?" in front and zettel_id == note["id"] and "zettelapp://note/" in source
    assert 'src="zettel_' in back  # the picture under the name AnkiDroid gave it
    assert basic["tags"] == "zettelapp languages" and "{{c1::cloze}}" in cloze["flds"]

    fake.notes.pop(min(fake.notes))  # deleted in AnkiDroid: found again by its key, or added
    assert s.send_to_ankidroid() == {"added": 1, "updated": 1, "failed": 0, "errors": []}
    assert len(fake.notes) == 2


def test_import_and_export_failures_come_back_as_messages(
    s: Session, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(mobile, "_session", s)
    broken = tmp_path / "broken.zip"
    broken.write_bytes(b"not a zip at all")
    answer = json.loads(mobile.call("import_file", json.dumps({"path": str(broken)})))
    assert "error" in answer and not answer.get("bug")
    odd = tmp_path / "notes.docx"
    odd.write_bytes(b"x")
    answer = json.loads(mobile.call("import_file", json.dumps({"path": str(odd)})))
    assert "error" in answer and not answer.get("bug")
    answer = json.loads(mobile.call("export_vault", json.dumps({"fmt": "docx", "path": "x"})))
    assert answer.get("bug")  # the app only asks for the formats export_formats lists


def _answered(s: Session, job: str) -> dict:
    import time

    for _ in range(200):
        state = s.ask_poll(job)
        if state["state"] != "running":
            return state
        time.sleep(0.01)
    raise AssertionError("the answer never finished")


def test_ask_sends_the_chosen_notes_and_streams_the_answer(s: Session, monkeypatch) -> None:
    import io

    from zettelapp.core import llm

    sent = []

    def fake_urlopen(request, timeout):
        sent.append(json.loads(request.data))
        return io.BytesIO(
            b'data: {"choices":[{"delta":{"content":"Bayes "}}]}\n\n'
            b'data: {"choices":[{"delta":{"content":"updates beliefs."}}]}\n\ndata: [DONE]\n'
        )

    monkeypatch.setattr(llm, "_urlopen", fake_urlopen)
    bayes = s.create_note("Bayes", "Bayes updates beliefs with evidence.")
    s.create_note("Tides", "The moon pulls the sea.")
    setup = s.set_ask_provider("openai", "gpt-6-luna")
    assert setup["provider"] == "openai" and setup["model"] == "gpt-6-luna"
    setup = s.set_api_key("openai", "sk-test")
    assert next(p for p in setup["providers"] if p["id"] == "openai")["has_key"]

    context = s.ask_context("How do beliefs change with evidence?")
    assert context[0]["id"] == bayes["id"]
    started = s.ask_start("How do beliefs change?", [bayes["id"]])
    assert started["sent"] == 1 and started["provider"] == "OpenAI"
    done = _answered(s, started["job"])
    assert done == {"text": "Bayes updates beliefs.", "state": "done", "error": ""}
    user = sent[0]["messages"][-1]["content"]
    assert "Bayes updates beliefs with evidence." in user and "moon" not in user
    saved = s.read_note(s.ask_save(started["job"])["id"])
    assert saved["tags"] == ["ai-answer"] and f"cites:: [[{bayes['id']}|Bayes]]" in saved["body"]


def test_ask_reaches_a_local_model_on_the_network(s: Session, monkeypatch) -> None:
    """Ollama on a computer at home: plain http to a private address, and no key."""
    import io

    from zettelapp.core import llm

    asked = []

    def fake_urlopen(request, timeout):
        asked.append((request.full_url, request.get_header("Authorization")))
        return io.BytesIO(b'data: {"choices":[{"delta":{"content":"Hi."}}]}\n\ndata: [DONE]\n')

    monkeypatch.setattr(llm, "_urlopen", fake_urlopen)
    setup = s.set_ask_provider("ollama", "qwen3", "http://192.168.1.20:11434/v1")
    ollama = next(p for p in setup["providers"] if p["id"] == "ollama")
    assert not ollama["requires_key"] and setup["base_url"] == "http://192.168.1.20:11434/v1"
    done = _answered(s, s.ask_start("Hello?", [])["job"])
    assert done["state"] == "done" and done["text"] == "Hi."
    assert asked == [("http://192.168.1.20:11434/v1/chat/completions", "Bearer zettelapp-local")]
    for outside in ("http://ollama.example.com/v1", "http://8.8.8.8:11434/v1"):
        with pytest.raises(llm.LLMError):  # the question would cross the internet unencrypted
            s.set_ask_provider("ollama", "", outside)
    assert s.set_ask_provider("anthropic")["base_url"] == ""  # the address went with Ollama


def test_ask_keeps_named_keys_an_effort_and_tests_the_connection(s: Session, monkeypatch) -> None:
    import io

    from zettelapp.core import llm

    used = []

    def fake_urlopen(request, timeout):
        used.append(request.get_header("Authorization"))
        return io.BytesIO(b'{"data": [{"id": "gpt-6-luna"}]}')

    monkeypatch.setattr(llm, "_urlopen", fake_urlopen)

    def keys(setup: dict) -> list[dict]:
        return next(p for p in setup["providers"] if p["id"] == "openai")["keys"]

    s.add_api_key("openai", "Work", "sk-work")
    home = keys(s.add_api_key("openai", "Home", "sk-home"))
    assert [(k["label"], k["active"]) for k in home] == [("Work", False), ("Home", True)]
    work = home[0]["id"]
    assert keys(s.use_api_key("openai", work))[0]["active"]
    assert keys(s.rename_api_key("openai", work, "Office"))[0]["label"] == "Office"
    said = s.ask_test("openai", "gpt-6-luna")["text"]
    assert said.startswith("Connected to OpenAI") and used == ["Bearer sk-work"]
    assert "not in the provider's model list" in s.ask_test("openai", "gpt-0")["text"]
    left = keys(s.delete_api_key("openai", work))
    assert [(k["label"], k["active"]) for k in left] == [("Home", True)]
    with pytest.raises(UnsafeInputError):
        s.add_api_key("nobody", "", "sk")

    setup = s.ask_setup()
    assert [e["id"] for e in setup["efforts"]] == list(llm.EFFORTS)
    assert s.set_ask_options(effort="high")["effort"] == "high"
    assert s.set_ask_options(effort="enormous")["effort"] == "high"  # not one: kept as it was
    assert s.set_ask_options(limit=12)["limit"] == 12


def test_ask_failures_come_back_in_the_poll(s: Session, monkeypatch) -> None:
    import urllib.error

    from zettelapp.core import llm

    def offline(request, timeout):
        raise urllib.error.URLError("no network")

    monkeypatch.setattr(llm, "_urlopen", offline)
    s.set_ask_provider("openai")
    s.set_api_key("openai", "sk-test")
    failed = _answered(s, s.ask_start("Anything?", [])["job"])
    assert failed["state"] == "failed" and "Could not reach OpenAI" in failed["error"]
    s.set_api_key("openai", "")
    missing = _answered(s, s.ask_start("Anything?", [])["job"])
    assert missing["state"] == "failed" and "API key" in missing["error"]
    assert s.ask_poll("gone")["state"] == "stopped"
    with pytest.raises(UnsafeInputError):
        s.set_ask_provider("nobody")
    options = s.set_ask_options(review=True, limit=99, privacy_acknowledged=True)
    assert options["review"] and options["limit"] == 50 and options["privacy_acknowledged"]


def test_a_phone_joins_the_desktop_s_vault_through_staged_logs(s: Session, tmp_path) -> None:
    from zettelapp.core.sync import sync_folder

    desktop = Vault.open(tmp_path / "desktop")
    desktop.create_note("From the desk", "written at the desk")
    staging = tmp_path / "staging"
    sync_folder(desktop, staging, device="desk0001")

    s.create_note("From the phone", "written on the bus")
    check = s.sync_check(str(staging))
    assert check == {
        "joined": False,
        "others": [{"id": desktop.vault_id, "devices": 1, "notes": 1}],
        "own_notes": 1,
    }
    with pytest.raises(UnsafeInputError):
        s.sync_join(str(staging), "../elsewhere")
    joined = s.sync_join(str(staging), desktop.vault_id, replace=True)
    assert joined["removed"] == 1 and Path(joined["backup"]).is_file()

    done = s.sync_round(str(staging))
    assert done["imported"] == 1 and done["own_log"].startswith(desktop.vault_id)
    own_log = staging / ".zettelapp-sync" / done["own_log"]
    assert not own_log.exists()  # nothing of the phone's own to send yet
    assert [n["title"] for n in s.list_notes()] == ["From the desk"]
    assert s.sync_check(str(staging))["joined"] is True
    s.create_note("Back on the phone", "")
    assert s.sync_round(str(staging))["exported"] == 1 and own_log.is_file()

    from tests.conftest import tiny_png

    real = desktop.add_image(tiny_png((9, 9, 9)))
    s.create_note("With a picture", f"![](asset:{real})")
    assert s.sync_round(str(staging))["need"] == [real]
    pictures = staging / ".zettelapp-sync" / "assets"
    pictures.mkdir()
    (pictures / real).write_bytes(b"not the picture")
    assert s.sync_pictures(str(staging), [real, "../../elsewhere.png"]) == {"received": 0}
    pictures.mkdir()
    (pictures / real).write_bytes((desktop.assets_dir / real).read_bytes())
    assert s.sync_pictures(str(staging), [real]) == {"received": 1} and not pictures.exists()
    assert s.sync_round(str(staging))["need"] == []
    desktop.close()


def _psk() -> bool:
    from zettelapp.core.wifi_sync import PSK_AVAILABLE

    return PSK_AVAILABLE


needs_psk = pytest.mark.skipif(not _psk(), reason="TLS-PSK needs Python 3.13+")


@needs_psk
def test_wifi_pairs_joins_the_computers_vault_and_syncs(s, tmp_path) -> None:
    """A phone with a vault of its own pairs with a computer over Wi-Fi (on loopback here),
    is offered its vault, joins it keeping its own note, and syncs again from the list."""
    from zettelapp.core.pairing import PairingCode
    from zettelapp.core.sync import sync_folder
    from zettelapp.core.wifi_sync import SyncServer, forget_peer

    desk = Vault.open(tmp_path / "desk")
    desk.create_note("Desk note", "written on the computer")
    sync_folder(desk, desk.folder, device="deskdev1", state="sync-wifi")
    s.create_note("Phone note", "written on the phone")
    code, keys, heard = PairingCode(), {}, []

    def paired(done, host: str, served: int) -> None:
        heard.append((done.name, done.vault_id, done.kind, host, served))
        keys[done.peer] = done.key

    here = (desk.folder, desk.vault_id, "deskdev1", keys.get, paired)
    server = SyncServer(*here, name="Desk", code=code)
    port = server.start()
    try:
        phone_port = s.wifi_start("Phone")["port"]
        shown = code.show()
        typed = f"{shown[:3]} {shown[3:6]} {shown[6:]}"
        assert s.wifi_pair("127.0.0.1", port, typed) == {
            "device": "deskdev1",
            "name": "Desk",
            "other_vault": True,
        }
        assert heard == [("Phone", s.vault.vault_id, "phone", "127.0.0.1", phone_port)]
        assert s.wifi_offer("deskdev1", "127.0.0.1", port) == {"notes": 1, "own_notes": 1}
        joined = s.wifi_join("deskdev1", "127.0.0.1", port)
        assert s.vault.vault_id == desk.vault_id and joined["imported"] == 1
        assert {n.title for n in s.vault.all_notes()} == {"Desk note", "Phone note"}
        sync_folder(desk, desk.folder, device="deskdev1", state="sync-wifi")  # the desk merges
        assert {n.title for n in desk.all_notes()} == {"Desk note", "Phone note"}
        assert s.wifi_round("deskdev1", "127.0.0.1", port)["name"] == "Desk"  # tapped in the list
        peer = s.wifi_status()["peers"][0]
        assert (peer["name"], peer["address"], peer["port"]) == ("Desk", "127.0.0.1", port)
    finally:
        s.wifi_stop()
        server.stop()
        desk.close()
        forget_peer("deskdev1")


@needs_psk
def test_wifi_a_device_that_types_the_phones_code_is_reported(s) -> None:
    from zettelapp.core.wifi_sync import WifiSyncError, forget_peer, pair_with

    port = s.wifi_start("Phone")["port"]
    try:
        code = s.wifi_pairing(True)["code"]
        assert len(code) == 9 and s.wifi_status()["code"] == code
        pair_with("127.0.0.1", port, code, "deskdev1", "Desk", "abc123", serves_on=4567)
        status = s.wifi_status()  # recorded before the computer heard that it worked
        told = {"device": "deskdev1", "name": "Desk", "other_vault": True, "offer": True}
        assert status["paired"] == [told]
        peer = status["peers"][0]  # known by name, and where it serves
        assert (peer["name"], peer["address"], peer["port"]) == ("Desk", "127.0.0.1", 4567)
        assert s.wifi_status()["paired"] == []  # told once
        s.wifi_pairing(False)
        with pytest.raises(WifiSyncError):
            pair_with("127.0.0.1", port, code, "otherdev")  # the code is no longer answered
        with pytest.raises(UnsafeInputError):
            s.wifi_pair("127.0.0.1", port, "12345")
    finally:
        s.wifi_stop()
        forget_peer("deskdev1")


@needs_psk
def test_wifi_of_two_phones_only_the_one_that_typed_is_asked_to_join(s) -> None:
    from zettelapp.core.wifi_sync import forget_peer, pair_with

    port = s.wifi_start("Phone")["port"]
    try:
        code = s.wifi_pairing(True)["code"]
        done = pair_with("127.0.0.1", port, code, "phonedv2", "Other", "abc123", kind="phone")
        assert done.kind == "phone"
        assert s.wifi_status()["paired"][0]["offer"] is False
    finally:
        s.wifi_stop()
        forget_peer("phonedv2")


@needs_psk
def test_wifi_a_reported_pairing_is_also_listed(s, monkeypatch: pytest.MonkeyPatch) -> None:
    """The server thread can record a pairing while the status is being gathered."""
    from zettelapp.core import wifi_sync

    s.wifi_start("Phone")
    try:
        s.wifi_pairing(True)
        read = wifi_sync.paired_peers

        def pair_just_after_reading():
            peers = read()
            monkeypatch.setattr(wifi_sync, "paired_peers", read)  # once
            done = wifi_sync.PairResult("deskdev1", b"k" * 32, "Desk", "abc123")
            s._wifi._paired_here(done, "127.0.0.1", 4567)
            return peers

        monkeypatch.setattr(wifi_sync, "paired_peers", pair_just_after_reading)
        reported = []
        for status in (s.wifi_status(), s.wifi_status()):
            listed = {peer["device"] for peer in status["peers"]}
            assert all(new["device"] in listed for new in status["paired"])
            reported += [new["device"] for new in status["paired"]]
        assert reported == ["deskdev1"]
    finally:
        s.wifi_stop()
        wifi_sync.forget_peer("deskdev1")


@needs_psk
def test_wifi_a_computer_paired_from_the_phone_is_answered(s, tmp_path: Path) -> None:
    """The phone typed the computer's code; the computer then connects to the phone."""
    from zettelapp.core import wifi_sync
    from zettelapp.core.pairing import PairingCode

    code = PairingCode()
    desk = wifi_sync.SyncServer(tmp_path, "deskvault", "deskdev1", {}.get, code=code)
    desk_port = desk.start()
    port = s.wifi_start("Phone")["port"]
    try:
        s.wifi_pair("127.0.0.1", desk_port, code.show())
        key = wifi_sync.paired_peers()["deskdev1"].key
        there = (tmp_path, s.vault.vault_id, "deskdev1", s._wifi.device, key)
        assert wifi_sync.round_with("127.0.0.1", port, *there)["received"] == 0
        assert s.wifi_status()["peers"][0]["guessable"] is False
    finally:
        s.wifi_stop()
        desk.stop()
        wifi_sync.forget_peer("deskdev1")


@needs_psk
def test_wifi_a_round_the_computer_starts_reaches_the_phones_vault(
    s: Session, tmp_path: Path
) -> None:
    """The computer connects to the phone: the phone's latest notes are in the round, and what
    the computer brings is merged, with no round started on the phone."""
    from zettelapp.core import wifi_sync
    from zettelapp.core.sync import sync_folder

    s.create_note("Phone note", "never synced")
    desk = Vault.open(tmp_path / "desk")
    with desk.transaction():
        desk._set_meta("vault_id", s.vault.vault_id)
    desk.create_note("Desk note", "from the computer", note_id="20200101000000")  # own id
    sync_folder(desk, desk.folder, device="deskdev1", state="sync-wifi")
    key = b"k" * 32
    wifi_sync.remember_peer("deskdev1", key, name="Desk")
    asked: queue.Queue = queue.Queue()

    class Ask:  # the app's Runnable: the core is called back on its own thread (this one)
        def run(self) -> None:
            asked.put(None)

    mobile.wifi_listener(Ask())
    port = s.wifi_start("Phone")["port"]
    there = ("127.0.0.1", port, desk.folder, s.vault.vault_id, "deskdev1", s._wifi.device, key)
    done: list = []
    computer = threading.Thread(target=lambda: done.append(wifi_sync.round_with(*there)))
    try:
        computer.start()
        for _ in ("before the computer reads", "after it left its note"):
            asked.get(timeout=10)
            s.wifi_merge_logs()
        computer.join(10)
        assert done and "Desk note" in {n.title for n in s.vault.all_notes()}
        sync_folder(desk, desk.folder, device="deskdev1", state="sync-wifi")
        assert "Phone note" in {n.title for n in desk.all_notes()}
    finally:
        mobile.wifi_listener(None)
        s.wifi_stop()
        desk.close()
        wifi_sync.forget_peer("deskdev1")


def test_several_vaults_are_listed_made_and_opened(
    s: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / "docs"
    home.mkdir()
    monkeypatch.setattr(mobile, "documents_dir", lambda: home)
    first = s.create_note("In the first vault", "")
    assert [(v["name"], v["current"]) for v in s.list_vaults()] == [("vault", True)]
    made = s.new_vault("Work")
    assert made["vault_name"] == "Work" and s.vault.folder == home / "Work"
    assert all(n["id"] != first["id"] for n in s.list_notes())
    assert [(v["name"], v["current"]) for v in s.list_vaults()] == [("Work", True)]
    with pytest.raises(mobile.VaultError):
        s.new_vault("Work")
    with pytest.raises(UnsafeInputError):
        s.new_vault(" ... ")
    with pytest.raises(ValueError):
        s.open_vault(str(tmp_path / "vault"))  # no longer open, and not in the app's Documents
    s.new_vault("Home")
    assert [v["name"] for v in s.list_vaults()] == ["Home", "Work"]
    s.open_vault(str(home / "Work"))
    assert s.vault.name == "Work"


def test_the_adventure_has_phone_texts_and_notices_what_was_done(s: Session) -> None:
    told = s.quest()
    keys = [c["key"] for c in told["chapters"]]
    assert keys[0] == "journal" and len(keys) == 10 and told["prologue"]
    journal = told["chapters"][0]
    assert "Ctrl" not in journal["hint"] and "+" in journal["hint"]  # the phone's hint
    assert [c["page"] for c in told["chapters"] if c["page"]] == ["graph", "insights"]
    assert s.quest_check("journal") == {"solved": False}  # begun now
    s.create_note("The missing prince", "")
    assert s.quest_check("journal") == {"solved": True}
    s.quest_begin("thread")
    assert s.quest_check("thread") == {"solved": False}
    with pytest.raises(ValueError):
        s.quest_begin("nowhere")


def test_a_title_still_being_typed_is_followed_when_done(s) -> None:
    note = s.create_note("Subject")
    other = s.create_note("Other", "see [[Subject]]")
    s.save_note(note["id"], "Mat", "", follow_rename=False)
    s.save_note(note["id"], "Matter", "", follow_rename=False)
    assert s.read_note(other["id"])["body"] == "see [[Subject]]"
    assert s.follow_rename(note["id"], "Subject") == {"changed": True}
    assert s.read_note(other["id"])["body"] == "see [[Matter]]"


def test_cards_of_notes_in_the_trash_are_not_counted(s: Session) -> None:
    note = s.create_note("Cards", "Q: Capital of France?\nA: Paris")
    s.trash_note(note["id"])
    assert s.review_home()["total"] == 0
    assert s.insights()["cards"] == 0


def test_title_matches_say_what_to_write_in_a_link(s: Session) -> None:
    sharp = s.create_note("C# tips")
    plain = s.create_note("Plain")
    untitled = s.create_note("")
    links = {match["id"]: match["link"] for match in s.titles()}
    assert links == {
        sharp["id"]: f"{sharp['id']}|C# tips",
        plain["id"]: "Plain",
        untitled["id"]: untitled["id"],
    }


def test_notes_of_one_title_are_told_apart_wherever_they_are_picked(s: Session) -> None:
    s.create_note("Imperativo", tags=["italiano"])
    latin = s.create_note("Imperativo", tags=["latim"])
    for typed in ("imperativo lat", "imperativo (lat"):
        [match] = s.titles(typed)
        assert match["title"] == "Imperativo (latim)" and match["id"] == latin["id"]
    reader = s.create_note("Reader", f"[[{match['link']}]]")
    [link] = s.note_details(reader["id"])["links"]
    assert link["id"] == latin["id"] and link["title"] == "Imperativo (latim)"


def test_a_tag_typed_otherwise_than_stored_is_no_change(s: Session) -> None:
    note = s.create_note("Tagged")
    assert s.save_note(note["id"], "Tagged", "", tags=["C++"])["manual_tags"] == ["c"]
    long_ago = "2000-01-01T00:00:00+00:00"
    s.vault.conn.execute("UPDATE notes SET modified = ?", (long_ago,))
    assert s.save_note(note["id"], "Tagged", "", tags=["C++"])["modified"] == long_ago
    assert s.normalize_tag(" #Data Science ") == {"tag": "data-science"}


def test_an_anki_package_is_summed_up_previewed_and_imported_as_chosen(
    s: Session, tmp_path
) -> None:
    from tests.anki_fixtures import Card, Note, basic_and_reversed, build

    model = basic_and_reversed()
    notes = [Note(1_650_000_000_000, model.id, ["Hund", "dog"], cards=[Card(0), Card(1)])]
    path = str(build(tmp_path / "German.apkg", [model], notes))
    summary = s.anki_summary(path)
    (kind,) = summary["types"]
    assert summary["notes"] == 1 and kind["fields"] == ["Front", "Back"]
    options = {"types": {str(kind["id"]): {"title": 1, "body": [0], "cards": [1]}}}
    shown = s.anki_preview(path, options, kind["id"])
    assert shown["title"] == "dog" and len(shown["cards"]) == 1
    assert "<p>dog</p>" in shown["cards"][0]["front"] and "Hund" in shown["cards"][0]["back"]
    result = s.import_file(path, options)
    assert (result["notes"], result["cards"]) == (1, 1)
    assert s._anki is None  # closed by the import
    assert [row["title"] for row in s.list_notes()] == ["dog"]


def test_zettelapps_own_anki_export_comes_back(s: Session, tmp_path) -> None:
    s.create_note("Capitals", "Q: Capital of Peru?\nA: Lima")
    package = tmp_path / "cards.apkg"
    s.export_vault("anki", str(package))
    other = Session(tmp_path / "other")
    try:
        summary = other.anki_summary(str(package))
        assert summary["cards"] == 1
        assert other.import_file(str(package))["cards"] == 1
        (card,) = other.vault.cards_for_notes()
        assert "Capital of Peru?" in card.front and "Lima" in card.back
    finally:
        other.close()
