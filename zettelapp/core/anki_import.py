"""Import Anki decks and collections (.apkg, .colpkg) as notes, and their cards as flashcards.

Every choice is the user's, for each note type: which field becomes the note's title (or the
question of its first card), which fields make its text and whether each is headed by its
name, and which of its card templates become flashcards (a reversed card is a template of
its own). Then, for the whole import: which decks come in, whether the cards keep the
schedule Anki gave them or start as new, whether suspended cards come along, and whether
Anki's tags and the deck's name become tags.

A card becomes the flashcard Anki would show: its question and its answer rendered from the
templates (anki_template), in Markdown. A cloze note gives one flashcard per deletion, each
with its own schedule, as in Anki; in a note's text, its deletions read as plain text.
Pictures come into the vault; sounds, which a vault doesn't keep, are left out.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import unquote

from zettelapp.core.anki_package import (
    AnkiCard,
    AnkiNote,
    AnkiPackage,
    NoteType,
    Template,
    open_package,
)
from zettelapp.core.anki_template import fields_shown, is_empty, plain_text, render_card
from zettelapp.core.enex import MarkdownWriter
from zettelapp.core.importer import ImportResult
from zettelapp.core.models import Flashcard, ReviewState
from zettelapp.core.quiz import MAX_INTERVAL
from zettelapp.core.security import UnsafeInputError, is_openable_url
from zettelapp.core.storage import MAX_BODY, MAX_TITLE, Vault
from zettelapp.core.textutil import normalize_tag, replace_clozes
from zettelapp.i18n import _, n_

FIRST_QUESTION = -1  # TypeOptions.title: the question of the note's first card
MAX_CARD_TEXT = 20_000
PREVIEW_IMAGE = "🖼 {name}"

_SOUND_RE = re.compile(r"\[sound:[^\[\]]*\]")


def _between(opening: str, closing: str) -> re.Pattern:
    """What is between two marks, without another *opening* in it (see textutil.ADDRESS)."""
    start, end = re.escape(opening), re.escape(closing)
    return re.compile(rf"{start}((?:(?!{start}).)+?){end}", re.S)


_MATH = (  # MathJax and Anki's older LaTeX markers, as ZettelApp writes formulas
    (_between(r"\(", r"\)"), "${}$"),
    (_between(r"\[", r"\]"), "$${}$$"),
    (_between("[$$]", "[/$$]"), "$${}$$"),
    (_between("[$]", "[/$]"), "${}$"),
)


@dataclass
class TypeOptions:
    """What a note of one note type becomes."""

    title: int = 0  # the field whose text is the title, or FIRST_QUESTION
    body: list[int] = field(default_factory=list)  # the fields making the text, in order
    labels: bool = False  # each field in the text under its name, as a heading
    cards: list[int] = field(default_factory=list)  # templates that become flashcards


@dataclass
class AnkiOptions:
    types: dict[int, TypeOptions] = field(default_factory=dict)  # by note type; or defaults
    decks: list[int] | None = None  # the decks whose notes come in; None for all of them
    cards: bool = True  # flashcards at all: without, notes only
    keep_schedule: bool = True  # the cards' due dates and intervals; or new cards
    skip_suspended: bool = True
    keep_tags: bool = True
    deck_tags: bool = False  # each note tagged with its deck's name


def default_type_options(note_type: NoteType) -> TypeOptions:
    """The sort field (Front, in Anki's Basic) as the title, the other fields as the text,
    and every template as a flashcard."""
    count = len(note_type.fields)
    title = note_type.sort_field if 0 <= note_type.sort_field < count else 0
    cards = [0] if note_type.cloze else list(range(len(note_type.templates)))
    return TypeOptions(title, [i for i in range(count) if i != title], False, cards)


def options_to_dict(options: AnkiOptions) -> dict:
    raw = asdict(options)
    raw["types"] = {str(type_id): asdict(o) for type_id, o in options.types.items()}
    return raw


def options_from_dict(raw: dict) -> AnkiOptions:
    """Options as the Android app sends them (JSON); anything malformed takes its default."""
    raw = raw if isinstance(raw, dict) else {}
    defaults = AnkiOptions()
    types = {}
    for key, value in (raw.get("types") or {}).items():
        if str(key).lstrip("-").isdigit() and isinstance(value, dict):
            types[int(key)] = _type_options_from_dict(value)
    decks = raw.get("decks")
    return AnkiOptions(
        types=types,
        decks=_ints(decks) if isinstance(decks, list) else None,
        **{
            name: bool(raw.get(name, getattr(defaults, name)))
            for name in ("cards", "keep_schedule", "skip_suspended", "keep_tags", "deck_tags")
        },
    )


def _type_options_from_dict(raw: dict) -> TypeOptions:
    title = raw.get("title")
    return TypeOptions(
        title=title if isinstance(title, int) and not isinstance(title, bool) else 0,
        body=_ints(raw.get("body")),
        labels=bool(raw.get("labels")),
        cards=_ints(raw.get("cards")),
    )


def _ints(values) -> list[int]:
    if not isinstance(values, list):
        return []
    return [v for v in values if isinstance(v, int) and not isinstance(v, bool)]


# --- what a package holds, for the import dialog ------------------------------------------


def summarize(package: AnkiPackage) -> dict:
    """The decks and note types a package holds, with their counts and the default options:
    what the import dialog shows (as JSON on Android)."""
    notes_by_type: dict[int, int] = {}
    cards_by_template: dict[int, dict[int, int]] = {}
    notes_by_deck: dict[int, int] = {}
    for note in package.notes:
        notes_by_type[note.type_id] = notes_by_type.get(note.type_id, 0) + 1
        cards = package.cards.get(note.id, [])
        if cards:
            notes_by_deck[cards[0].deck] = notes_by_deck.get(cards[0].deck, 0) + 1
        per_template = cards_by_template.setdefault(note.type_id, {})
        for card in cards:
            ord = 0 if package.note_types.get(note.type_id, _NO_TYPE).cloze else card.ord
            per_template[ord] = per_template.get(ord, 0) + 1
    all_cards = [card for cards in package.cards.values() for card in cards]
    return {
        "name": package.name,
        "notes": len(package.notes),
        "cards": len(all_cards),
        "suspended": sum(card.suspended for card in all_cards),
        "scheduled": sum(card.type != 0 for card in all_cards),
        "decks": _deck_summary(package, notes_by_deck),
        "types": [
            _type_summary(nt, notes_by_type[nt.id], cards_by_template.get(nt.id, {}))
            for nt in sorted(package.note_types.values(), key=lambda t: t.name.casefold())
            if notes_by_type.get(nt.id)
        ],
    }


_NO_TYPE = NoteType(0, "", False, [], [])


def _deck_summary(package: AnkiPackage, notes_by_deck: dict[int, int]) -> list[dict]:
    return [
        {"id": deck_id, "name": name, "notes": notes_by_deck[deck_id]}
        for deck_id, name in sorted(package.decks.items(), key=lambda d: d[1].casefold())
        if notes_by_deck.get(deck_id)
    ]


def _type_summary(note_type: NoteType, notes: int, cards: dict[int, int]) -> dict:
    templates = note_type.templates[:1] if note_type.cloze else note_type.templates
    return {
        "id": note_type.id,
        "name": note_type.name,
        "cloze": note_type.cloze,
        "fields": list(note_type.fields),
        "templates": [t.name for t in templates],
        "asks": [_asks(t, note_type.fields) for t in templates],
        "notes": notes,
        "cards": [cards.get(i, 0) for i in range(len(templates))],
        "defaults": asdict(default_type_options(note_type)),
    }


def _asks(template: Template, fields: list[str]) -> list[list[str]]:
    """The fields a card's question shows, and those its answer adds."""
    question = fields_shown(template.front, fields)
    return [question, [f for f in fields_shown(template.back, fields) if f not in question]]


# --- notes and cards as ZettelApp writes them -------------------------------------------


class _Converter:
    """An Anki note's title, text, tags and flashcards under the options chosen. *image*
    gives the Markdown for a picture Anki names."""

    def __init__(
        self, package: AnkiPackage, options: AnkiOptions, image: Callable[[str], str]
    ) -> None:
        self.package = package
        self.options = options
        self.image = image
        self.decks = None if options.decks is None else set(options.decks)
        self.sounds = 0
        self.occlusions = 0

    def type_options(self, note_type: NoteType) -> TypeOptions:
        return self.options.types.get(note_type.id) or default_type_options(note_type)

    def included(self, note: AnkiNote) -> bool:
        if self.decks is None:
            return True
        return any(card.deck in self.decks for card in self.package.cards.get(note.id, []))

    def deck(self, note: AnkiNote) -> str:
        cards = self.package.cards.get(note.id)
        return self.package.decks.get(cards[0].deck, "") if cards else ""

    def chosen_cards(self, note_type: NoteType, note: AnkiNote) -> list[AnkiCard]:
        if not self.options.cards:
            return []
        templates = self.type_options(note_type).cards
        return [
            card
            for card in self.package.cards.get(note.id, [])
            if (0 if note_type.cloze else card.ord) in templates
            and (self.decks is None or card.deck in self.decks)
            and not (self.options.skip_suspended and card.suspended)
        ]

    def title(self, note_type: NoteType, note: AnkiNote) -> str:
        chosen = self.type_options(note_type).title
        text = ""
        if chosen == FIRST_QUESTION:
            text = self._first_question(note_type, note)
        elif 0 <= chosen < len(note.fields):
            text = _plain(note.fields[chosen])
        if not text:  # that field is empty: the first that isn't
            text = next((t for t in map(_plain, note.fields) if t), "")
        return text[:MAX_TITLE]

    def _first_question(self, note_type: NoteType, note: AnkiNote) -> str:
        for card in self.package.cards.get(note.id, []):
            rendered = render_card(note_type, note.fields, card.ord, note.tags, self.deck(note))
            if rendered is not None and (text := _plain(rendered.question)):
                return text
        return ""

    def body(self, note_type: NoteType, note: AnkiNote) -> str:
        options = self.type_options(note_type)
        parts = []
        for index in options.body:
            if index >= len(note.fields) or index >= len(note_type.fields):
                continue
            text = self.markdown(replace_clozes(note.fields[index], lambda cloze: cloze.text))
            if text:
                parts.append(f"### {note_type.fields[index]}\n\n{text}" if options.labels else text)
        return "\n\n".join(parts)[:MAX_BODY]

    def tags(self, note: AnkiNote) -> list[str]:
        tags = [t.replace("::", "/") for t in note.tags] if self.options.keep_tags else []
        if self.options.deck_tags and (deck := self.deck(note)):
            tags.append(deck.replace("::", "/"))
        return list(dict.fromkeys(t for t in map(normalize_tag, tags) if t.strip("/-")))[:200]

    def flashcards(self, note_type: NoteType, note: AnkiNote) -> list[tuple[AnkiCard, str, str]]:
        """Each chosen card with its question and answer in Markdown; a card whose question
        is empty, as Anki wouldn't show it, is left out, and so is a repeated one."""
        found, seen = [], set()
        deck = self.deck(note)
        for card in self.chosen_cards(note_type, note):
            rendered = render_card(note_type, note.fields, card.ord, note.tags, deck)
            if rendered is None:
                self.occlusions += 1
                continue
            front = self.markdown(rendered.question)[:MAX_CARD_TEXT]
            back = self.markdown(rendered.answer)[:MAX_CARD_TEXT]
            if front and (front, back) not in seen:
                seen.add((front, back))
                found.append((card, front, back))
        return found

    def markdown(self, value: str) -> str:
        self.sounds += len(_SOUND_RE.findall(value))
        return to_markdown(_SOUND_RE.sub("", value), self.image)


def _plain(value: str) -> str:
    return plain_text(_SOUND_RE.sub("", replace_clozes(value, lambda cloze: cloze.text)))


class _AnkiMarkdown(MarkdownWriter):
    """The HTML of Anki's fields to Markdown: pictures by the name Anki keeps them under."""

    def __init__(self, image: Callable[[str], str]) -> None:
        super().__init__(lambda _hash, _mime: "")
        self.image = image

    def _open_block(self, tag: str, a: dict, item_start: bool) -> None:
        if tag == "img":
            self.out.append(self.image(unquote(a.get("src") or "")))
        else:
            super()._open_block(tag, a, item_start)


def to_markdown(value: str, image: Callable[[str], str]) -> str:
    if is_empty(value):
        return ""
    writer = _AnkiMarkdown(image)
    writer.feed(value)
    writer.close()
    text = writer.markdown()
    for pattern, form in _MATH:
        text = pattern.sub(lambda m, form=form: form.format(m.group(1).strip()), text)
    return text


def preview(package: AnkiPackage, options: AnkiOptions, type_id: int, index: int = 0) -> dict:
    """What the note number *index* of a note type becomes: its title, text, tags and
    flashcards, pictures shown by name. Empty for a note type with no notes."""
    notes = [n for n in package.notes if n.type_id == type_id]
    note_type = package.note_types.get(type_id)
    if not notes or note_type is None:
        return {}
    note = notes[index % len(notes)]
    converter = _Converter(package, options, lambda name: PREVIEW_IMAGE.format(name=name))
    return {
        "index": index % len(notes),
        "count": len(notes),
        "title": converter.title(note_type, note),
        "body": converter.body(note_type, note),
        "tags": converter.tags(note),
        "cards": [
            {"front": front, "back": back}
            for _card, front, back in converter.flashcards(note_type, note)
        ],
    }


# --- the schedule -----------------------------------------------------------------------


def review_state(card: AnkiCard, created: int) -> ReviewState | None:
    """The card's schedule as ZettelApp keeps it (SM-2, which Anki's is), or None for a new
    card. ZettelApp's repetitions count the right answers in a row, which decide the next
    interval (1 day, then 6, then the interval times the ease): a card Anki has in review
    counts as past those first steps, one in learning as at the start."""
    if card.type == 0:
        return None
    interval = min(max(card.interval, 0), MAX_INTERVAL)
    if card.type == 2:
        reps = 2 if interval >= 6 else 1
    else:
        reps = 0
    ease = min(max(card.factor / 1000, 1.3), 5.0) if card.factor > 0 else 2.5
    due = _due_day(card.home_due if card.home_deck else card.due, created)
    return ReviewState(0, round(ease, 3), interval, reps, max(card.lapses, 0), due.isoformat())


def _due_day(due: int, created: int) -> date:
    """A card in learning is due at a time (seconds since 1970), one in review on a day,
    counted from the collection's creation."""
    try:
        if due > 1_000_000_000:
            return datetime.fromtimestamp(due).date()
        start = datetime.fromtimestamp(created).date() if created > 0 else date.today()
        return start + timedelta(days=max(-MAX_INTERVAL, min(due, MAX_INTERVAL)))
    except (OverflowError, OSError, ValueError):
        return date.today()


# --- the import -------------------------------------------------------------------------


def import_anki(vault: Vault, path: str | Path, options: AnkiOptions | None = None) -> ImportResult:
    """Import an Anki package under *options* (each note type's defaults when None), in one
    transaction. Call it through importer.import_path, which records it in the history."""
    with open_package(path) as package:
        return _Import(vault, package, options or AnkiOptions()).run()


class _Import(_Converter):
    def __init__(self, vault: Vault, package: AnkiPackage, options: AnkiOptions) -> None:
        super().__init__(package, options, self._image)
        self.vault = vault
        self.result = ImportResult()
        self.assets: dict[str, str] = {}
        self.missing = 0

    def run(self) -> ImportResult:
        known = {(n.title, n.body.strip()) for n in self.vault.all_notes()}
        with self.vault.transaction():
            for note in self.package.notes:
                note_type = self.package.note_types.get(note.type_id)
                if note_type is None or not self.included(note):
                    continue
                title, body = self.title(note_type, note), self.body(note_type, note)
                if (title, body.strip()) in known:  # imported before
                    self.result.skipped += 1
                    continue
                known.add((title, body.strip()))
                self._create(note_type, note, title, body)
        self._warn()
        return self.result

    def _create(self, note_type: NoteType, anki: AnkiNote, title: str, body: str) -> None:
        when = _moment(anki.id / 1000) or datetime.now(UTC)
        note = self.vault.create_note(
            title=title,
            note_id=self.vault.new_note_id(when.astimezone()),
            created=when.isoformat(timespec="seconds"),
        )
        note.body = body + "\n" if body else ""
        note.tags = self.tags(anki)
        edited = _moment(anki.modified)
        note.modified = edited.isoformat(timespec="seconds") if edited else note.modified
        self.vault.save_note(note, touch=False)
        self.result.notes += 1
        for card, front, back in self.flashcards(note_type, anki):
            saved = self.vault.save_card(Flashcard(None, note.id, front, back))
            self.result.cards += 1
            state = review_state(card, self.package.created) if self.options.keep_schedule else None
            if state is not None and saved.id is not None:
                state.card_id = saved.id
                self.vault.save_review(state)

    def _image(self, name: str) -> str:
        if name not in self.assets:
            self.assets[name] = self._store(name)
        return self.assets[name]

    def _store(self, name: str) -> str:
        if is_openable_url(name):  # a picture on the web: its address, as a link
            return f"[{name}]({name})"
        data = self.package.media(name)
        if data is None:
            self.missing += 1
            return ""
        try:
            asset = self.vault.add_image(data, name)
        except UnsafeInputError as exc:
            self.result.warn(_("Skipped image {name}: {error}").format(name=name, error=exc))
            return ""
        self.result.images += 1
        alt = re.sub(r"[\[\]]", "", name.rsplit(".", 1)[0])[:60]
        return f"![{alt}](asset:{asset})"

    def _warn(self) -> None:
        if self.sounds:
            self.result.warn(
                n_(
                    "{n} sound was left out: a vault keeps pictures, not sounds.",
                    "{n} sounds were left out: a vault keeps pictures, not sounds.",
                    self.sounds,
                ).format(n=self.sounds)
            )
        if self.missing:
            self.result.warn(
                n_(
                    "{n} picture is missing from the package.",
                    "{n} pictures are missing from the package.",
                    self.missing,
                ).format(n=self.missing)
            )
        if self.occlusions:
            self.result.warn(
                n_(
                    "{n} image occlusion card was left out: only Anki can show it. Its note "
                    "came in.",
                    "{n} image occlusion cards were left out: only Anki can show them. Their "
                    "notes came in.",
                    self.occlusions,
                ).format(n=self.occlusions)
            )


def _moment(seconds: float) -> datetime | None:
    try:
        when = datetime.fromtimestamp(seconds, UTC)
    except (OverflowError, OSError, ValueError):
        return None
    return when if when.year >= 1990 else None
