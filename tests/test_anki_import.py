"""Importing Anki packages: notes from any fields, cards as Anki renders them, schedules."""

from __future__ import annotations

import builtins
import sqlite3
import zipfile
from datetime import date, datetime, timedelta

import pytest

from tests.anki_fixtures import (
    CREATED,
    Card,
    Model,
    Note,
    basic_and_reversed,
    build,
    cloze_model,
)
from tests.conftest import tiny_png
from zettelapp.core.anki_import import (
    FIRST_QUESTION,
    AnkiOptions,
    TypeOptions,
    options_from_dict,
    options_to_dict,
    preview,
    review_state,
    summarize,
    to_markdown,
)
from zettelapp.core.anki_package import (
    AnkiCard,
    NoteType,
    Template,
    open_package,
    proto_fields,
)
from zettelapp.core.anki_template import render_card
from zettelapp.core.importer import import_path
from zettelapp.core.security import UnsafeInputError

DAY0 = datetime.fromtimestamp(CREATED).date()


def _basic_package(tmp_path, latest=False, **notes_kw):
    model = basic_and_reversed()
    notes = [
        Note(
            1_650_000_000_000,
            model.id,
            ["Capital of <b>France</b>?", "Paris"],
            tags=["geo::europe", "capitals"],
            cards=[Card(0), Card(1)],
        )
    ]
    return build(
        tmp_path / ("deck.colpkg" if latest else "deck.apkg"), [model], notes, latest=latest
    )


@pytest.mark.parametrize("latest", [False, True])
def test_a_reversed_note_becomes_a_note_with_both_cards(vault, tmp_path, latest):
    result = import_path(vault, _basic_package(tmp_path, latest))
    assert (result.notes, result.cards) == (1, 2)
    (note,) = vault.all_notes()
    assert note.title == "Capital of France?"
    assert note.body.strip() == "Paris"
    assert sorted(note.tags) == ["capitals", "geo/europe"]
    assert note.created.startswith("2022-04-15")  # from the Anki note's id
    cards = {(c.front, c.back) for c in vault.cards_for(note.id)}
    assert cards == {("Capital of **France**?", "Paris"), ("Paris", "Capital of **France**?")}


def test_any_field_can_be_the_title_and_the_text(vault, tmp_path):
    path = _basic_package(tmp_path)
    options = AnkiOptions(types={1001: TypeOptions(title=1, body=[0, 1], labels=True, cards=[0])})
    import_path(vault, path, options)
    (note,) = vault.all_notes()
    assert note.title == "Paris"
    assert note.body.strip() == "### Front\n\nCapital of **France**?\n\n### Back\n\nParis"
    assert [c.front for c in vault.cards_for(note.id)] == ["Capital of **France**?"]


def test_the_title_can_be_the_first_cards_question(vault, tmp_path):
    model = Model(7, "Vocab", ["Word", "Meaning"], [("Card", "Define: {{Word}}", "{{Meaning}}")])
    path = build(tmp_path / "v.apkg", [model], [Note(1_650_000_000_000, 7, ["gato", "cat"])])
    import_path(vault, path, AnkiOptions(types={7: TypeOptions(title=FIRST_QUESTION, body=[1])}))
    assert vault.all_notes()[0].title == "Define: gato"


def test_notes_only_brings_no_cards(vault, tmp_path):
    result = import_path(vault, _basic_package(tmp_path), AnkiOptions(cards=False))
    assert (result.notes, result.cards) == (1, 0)
    assert vault.cards_for_notes() == []


def test_the_schedule_comes_along_or_starts_fresh(vault, tmp_path):
    model = basic_and_reversed()
    review = Card(0, type=2, queue=2, due=400, interval=30, factor=2300, reps=9, lapses=2)
    path = build(
        tmp_path / "s.apkg",
        [model],
        [Note(1_650_000_000_000, model.id, ["Q", "A"], cards=[review])],
    )
    import_path(vault, path)
    (card,) = vault.cards_for_notes()
    state = vault.review_state(card.id)
    assert (state.ease, state.interval, state.reps, state.lapses) == (2.3, 30, 2, 2)
    assert state.due == (DAY0 + timedelta(days=400)).isoformat()

    other = vault.__class__.open(tmp_path / "fresh")
    try:
        import_path(other, path, AnkiOptions(keep_schedule=False))
        (card,) = other.cards_for_notes()
        assert other.review_state(card.id).due == ""  # new
    finally:
        other.close()


def test_review_states_follow_the_card_kind():
    def card(**kw):
        base = dict(
            id=1,
            note_id=1,
            deck_id=1,
            ord=0,
            type=0,
            queue=0,
            due=0,
            interval=0,
            factor=0,
            reps=0,
            lapses=0,
        )
        return AnkiCard(**{**base, **kw})

    assert review_state(card(), CREATED) is None  # new
    learning = review_state(card(type=1, queue=1, due=CREATED + 3600, reps=1), CREATED)
    assert (learning.reps, learning.ease, learning.due) == (0, 2.5, DAY0.isoformat())
    filtered = review_state(
        card(type=2, queue=2, due=-5, interval=3, home_deck=9, home_due=10), CREATED
    )
    assert filtered.due == (DAY0 + timedelta(days=10)).isoformat() and filtered.reps == 1
    wild = review_state(card(type=2, due=10**12 * 7, interval=10**9, factor=99_000), CREATED)
    assert wild.interval <= 36500 and wild.ease == 5.0


def test_suspended_cards_stay_out_unless_wanted(vault, tmp_path):
    model = basic_and_reversed()
    notes = [Note(1_650_000_000_000, model.id, ["Q", "A"], cards=[Card(0), Card(1, queue=-1)])]
    path = build(tmp_path / "s.apkg", [model], notes)
    assert import_path(vault, path).cards == 1
    other = vault.__class__.open(tmp_path / "all")
    try:
        assert import_path(other, path, AnkiOptions(skip_suspended=False)).cards == 2
    finally:
        other.close()


def test_a_cloze_note_gives_a_card_per_deletion(vault, tmp_path):
    model = cloze_model()
    text = "{{c1::Ottawa}} is the capital of {{c2::Canada::country}}."
    notes = [Note(1_650_000_000_000, model.id, [text, "Since 1857"], cards=[Card(0), Card(1)])]
    import_path(vault, build(tmp_path / "c.apkg", [model], notes))
    (note,) = vault.all_notes()
    assert note.title == "Ottawa is the capital of Canada."
    assert "{{c" not in note.body and "Since 1857" in note.body
    cards = sorted((c.front, c.back) for c in vault.cards_for(note.id))
    assert cards == [
        ("**[…]** is the capital of Canada.", "**Ottawa** is the capital of Canada.\nSince 1857"),
        (
            "Ottawa is the capital of **[country]**.",
            "Ottawa is the capital of **Canada**.\nSince 1857",
        ),
    ]
    assert all(c.source == "manual" for c in vault.cards_for(note.id))  # none from the text


@pytest.mark.parametrize("latest", [False, True])
def test_pictures_come_in_and_sounds_are_left_out(vault, tmp_path, latest):
    model = basic_and_reversed()
    fields = ['Bird <img src="bird%201.png">', 'Tweet [sound:tweet.mp3] <img src="gone.png">']
    path = build(
        tmp_path / "m.apkg",
        [model],
        [Note(1_650_000_000_000, model.id, fields, cards=[Card(0)])],
        media={"bird 1.png": tiny_png(), "tweet.mp3": b"ID3"},
        latest=latest,
    )
    result = import_path(vault, path)
    (note,) = vault.all_notes()
    assert result.images == 1
    assert "sound" not in note.body and "tweet.mp3" not in note.body
    (card,) = vault.cards_for(note.id)
    assert card.front.startswith("Bird ![bird 1](asset:")
    assert any("sound" in w for w in result.warnings)
    assert any("missing" in w for w in result.warnings)


def test_the_newer_format_names_decks_and_tags_them(vault, tmp_path):
    model = basic_and_reversed()
    notes = [
        Note(1_650_000_000_000, model.id, ["Hola", "Hello"], cards=[Card(0, deck=5)]),
        Note(1_650_000_001_000, model.id, ["Bonjour", "Hello"], cards=[Card(0, deck=6)]),
    ]
    decks = {1: "Default", 5: "Languages::Spanish", 6: "Languages::French"}
    path = build(tmp_path / "d.colpkg", [model], notes, decks=decks, latest=True)
    with open_package(path) as package:
        assert package.latest and package.decks[5] == "Languages::Spanish"
        summary = summarize(package)
    assert [d["name"] for d in summary["decks"]] == ["Languages::French", "Languages::Spanish"]
    import_path(vault, path, AnkiOptions(decks=[5], deck_tags=True))
    (note,) = vault.all_notes()
    assert note.title == "Hola" and "languages/spanish" in note.tags


def test_importing_again_skips_what_is_already_there(vault, tmp_path):
    path = _basic_package(tmp_path)
    import_path(vault, path)
    again = import_path(vault, path)
    assert (again.notes, again.skipped) == (0, 1)
    assert len(vault.all_notes()) == 1


def test_a_newer_package_without_zstandard_says_how_to_export_it(vault, tmp_path, monkeypatch):
    path = _basic_package(tmp_path, latest=True)
    real_import = builtins.__import__

    def without_zstd(name, *args, **kwargs):
        if name in ("compression", "zstandard"):
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_zstd)
    with pytest.raises(UnsafeInputError, match="Support older Anki versions"):
        import_path(vault, path)


def test_the_zstandard_package_reads_newer_packages_too(vault, tmp_path, monkeypatch):
    pytest.importorskip("zstandard")
    path = _basic_package(tmp_path, latest=True)
    real_import = builtins.__import__

    def without_stdlib_zstd(name, *args, **kwargs):
        if name == "compression":
            raise ImportError(name)
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_stdlib_zstd)
    assert import_path(vault, path).notes == 1


def test_what_isnt_an_anki_package_is_refused(vault, tmp_path):
    not_zip = tmp_path / "x.apkg"
    not_zip.write_bytes(b"hello")
    with pytest.raises(UnsafeInputError):
        import_path(vault, not_zip)
    other_zip = tmp_path / "y.apkg"
    with zipfile.ZipFile(other_zip, "w") as zf:
        zf.writestr("readme.txt", "hi")
    with pytest.raises(UnsafeInputError):
        import_path(vault, other_zip)
    damaged = tmp_path / "z.apkg"
    with zipfile.ZipFile(damaged, "w") as zf:
        zf.writestr("collection.anki2", b"not a database" * 100)
    with pytest.raises(UnsafeInputError):
        import_path(vault, damaged)
    assert vault.all_notes() == []


def _tampered(tmp_path, *statements):
    """A good package whose database then had *statements* run on it."""
    package, db = _basic_package(tmp_path), tmp_path / "collection.db"
    with zipfile.ZipFile(package) as zf:
        db.write_bytes(zf.read("collection.anki2"))
    conn = sqlite3.connect(db)
    for statement in statements:
        conn.execute(statement)
    conn.commit()
    conn.close()
    with zipfile.ZipFile(package, "w") as zf:
        zf.writestr("collection.anki2", db.read_bytes())
    return package


ENDLESS = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT"


@pytest.mark.parametrize(
    "statements",
    [
        [  # rows without end
            "ALTER TABLE notes RENAME TO old",
            f"CREATE VIEW notes AS {ENDLESS} i AS id, 1001 AS mid, 0 AS mod, '' AS tags, "
            "'a' AS flds FROM n",
        ],
        ["DROP TABLE notes", "CREATE VIRTUAL TABLE notes USING fts5(id, mid, mod, tags, flds)"],
        ["UPDATE col SET models = '" + "[" * 100_000 + "'"],  # nested deeper than Python follows
        ["UPDATE notes SET mod = 9e999"],
        ["UPDATE cards SET due = 9e999"],
        ["UPDATE cards SET type = 2, ivl = 'soon'"],
    ],
    ids=["view", "virtual", "nested", "endless-date", "endless-due", "text-for-a-number"],
)
def test_a_package_made_to_break_the_app_is_refused(vault, tmp_path, statements):
    with pytest.raises(UnsafeInputError):
        import_path(vault, _tampered(tmp_path, *statements))
    assert vault.all_notes() == []


def test_a_package_with_too_many_cards_or_too_long_a_text_is_refused(vault, tmp_path, monkeypatch):
    monkeypatch.setattr("zettelapp.core.anki_package.MAX_CARDS", 1)
    with pytest.raises(UnsafeInputError):
        import_path(vault, _tampered(tmp_path))
    monkeypatch.undo()
    monkeypatch.setattr("zettelapp.core.anki_package.MAX_VALUE_BYTES", 10_000)
    with pytest.raises(UnsafeInputError):
        import_path(vault, _tampered(tmp_path, "UPDATE notes SET flds = hex(zeroblob(10000))"))


def test_the_summary_and_preview_show_the_choices(tmp_path):
    with open_package(_basic_package(tmp_path)) as package:
        summary = summarize(package)
        (kind,) = summary["types"]
        assert (summary["notes"], summary["cards"]) == (1, 2)
        assert kind["fields"] == ["Front", "Back"] and kind["templates"] == ["Card 1", "Card 2"]
        assert kind["defaults"] == {"title": 0, "body": [1], "labels": False, "cards": [0, 1]}
        assert kind["asks"] == [[["Front"], ["Back"]], [["Back"], ["Front"]]]
        shown = preview(package, AnkiOptions(), kind["id"])
    assert shown["title"] == "Capital of France?" and len(shown["cards"]) == 2


def test_options_survive_the_trip_through_json():
    options = AnkiOptions(
        types={5: TypeOptions(FIRST_QUESTION, [2, 0], True, [1])}, decks=[3], deck_tags=True
    )
    assert options_from_dict(options_to_dict(options)) == options
    junk = options_from_dict(
        {"types": {"x": 1, "7": {"title": "no", "body": [True, 2]}}, "decks": "all"}
    )
    assert junk.types == {7: TypeOptions(0, [2], False, [])} and junk.decks is None


def test_templates_render_as_in_anki():
    model = NoteType(
        1,
        "Custom",
        False,
        ["Word", "Reading", "Extra", "Missing"],
        [
            Template(
                "Card 1",
                "{{#Extra}}[{{text:Extra}}]{{/Extra}}{{^Missing}}!{{/Missing}}{{Word}}{{type:Word}}",
                "{{FrontSide}}<hr id=answer>{{furigana:Reading}} {{kana:Reading}} {{type:Word}}"
                "{{tts en_US:Word}}{{Nope}}",
            )
        ],
    )
    card = render_card(model, ["犬", " 犬[いぬ]", "<i>dog</i>", ""], 0)
    assert card.question == "[dog]!犬"
    assert card.answer == "犬(いぬ) いぬ 犬"
    assert render_card(model, ["a"], 5) is None


def test_image_occlusion_cards_are_left_out(vault, tmp_path):
    model = cloze_model()
    occlusion = "{{c1::image-occlusion:rect:left=.1:top=.2:width=.3:height=.4}}"
    path = build(
        tmp_path / "io.apkg", [model], [Note(1_650_000_000_000, model.id, [occlusion, ""])]
    )
    result = import_path(vault, path)
    assert (result.notes, result.cards) == (1, 0)
    assert any("occlusion" in w for w in result.warnings)


def test_formulas_become_zettelapp_formulas():
    text = to_markdown(r"Area \( \pi r^2 \) and \[E = mc^2\] and [$]x[/$]", lambda name: "")
    assert text == r"Area $\pi r^2$ and $$E = mc^2$$ and $x$"


def test_damaged_protobuf_is_refused():
    with pytest.raises(ValueError):
        proto_fields(b"\x0a\x05ab")  # a string longer than the message
    assert proto_fields(b"\x08\x96\x01\x12\x02hi") == {1: [150], 2: [b"hi"]}


def test_learning_cards_due_today_stay_due(vault, tmp_path):
    model = basic_and_reversed()
    soon = int(datetime.now().timestamp()) + 600
    path = build(
        tmp_path / "l.apkg",
        [model],
        [Note(1_650_000_000_000, model.id, ["Q", "A"], cards=[Card(0, type=1, queue=1, due=soon)])],
    )
    import_path(vault, path)
    assert len(vault.due_cards(date.today())) == 1
