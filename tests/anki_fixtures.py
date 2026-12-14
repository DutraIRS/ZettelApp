"""Anki packages built by hand for the tests, in both versions Anki writes: collection.anki2
(the note types and decks as JSON in the col table, the media map as JSON) and
collection.anki21b (their own tables, protobuf configs, everything Zstandard-compressed)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

CREATED = 1_700_000_000  # the collection's creation (2023-11-14), which review days count from

_LEGACY_SCHEMA = """
CREATE TABLE col (id integer primary key, crt integer not null, mod integer not null,
    scm integer not null, ver integer not null, dty integer not null, usn integer not null,
    ls integer not null, conf text not null, models text not null, decks text not null,
    dconf text not null, tags text not null);
"""
_NOTES_AND_CARDS = """
CREATE TABLE notes (id integer primary key, guid text not null, mid integer not null,
    mod integer not null, usn integer not null, tags text not null, flds text not null,
    sfld integer not null, csum integer not null, flags integer not null, data text not null);
CREATE TABLE cards (id integer primary key, nid integer not null, did integer not null,
    ord integer not null, mod integer not null, usn integer not null, type integer not null,
    queue integer not null, due integer not null, ivl integer not null, factor integer not null,
    reps integer not null, lapses integer not null, left integer not null, odue integer not null,
    odid integer not null, flags integer not null, data text not null);
"""
_LATEST_TABLES = """
CREATE TABLE notetypes (id integer not null primary key, name text not null COLLATE unicase,
    mtime_secs integer not null, usn integer not null, config blob not null);
CREATE UNIQUE INDEX idx_notetypes_name ON notetypes (name);
CREATE TABLE fields (ntid integer not null, ord integer not null,
    name text not null COLLATE unicase, config blob not null, PRIMARY KEY (ntid, ord))
    without rowid;
CREATE TABLE templates (ntid integer not null, ord integer not null,
    name text not null COLLATE unicase, mtime_secs integer not null, usn integer not null,
    config blob not null, PRIMARY KEY (ntid, ord)) without rowid;
CREATE TABLE decks (id integer primary key not null, name text not null COLLATE unicase,
    mtime_secs integer not null, usn integer not null, common blob not null,
    kind blob not null);
"""

BASIC_FRONT = "{{Front}}"
BASIC_BACK = "{{FrontSide}}<hr id=answer>{{Back}}"


@dataclass
class Model:
    id: int
    name: str
    fields: list[str]
    templates: list[tuple[str, str, str]]  # name, question, answer
    cloze: bool = False
    sort_field: int = 0


def basic_and_reversed(model_id: int = 1001) -> Model:
    return Model(
        model_id,
        "Basic (and reversed card)",
        ["Front", "Back"],
        [
            ("Card 1", BASIC_FRONT, BASIC_BACK),
            ("Card 2", "{{Back}}", "{{FrontSide}}<hr id=answer>{{Front}}"),
        ],
    )


def cloze_model(model_id: int = 1002) -> Model:
    return Model(
        model_id,
        "Cloze",
        ["Text", "Back Extra"],
        [("Cloze", "{{cloze:Text}}", "{{cloze:Text}}<br>{{Back Extra}}")],
        cloze=True,
    )


@dataclass
class Card:
    ord: int = 0
    deck: int = 1
    type: int = 0
    queue: int = 0
    due: int = 0
    interval: int = 0
    factor: int = 0
    reps: int = 0
    lapses: int = 0
    home_deck: int = 0
    home_due: int = 0


@dataclass
class Note:
    id: int
    model: int
    fields: list[str]
    tags: list[str] = field(default_factory=list)
    cards: list[Card] = field(default_factory=lambda: [Card()])
    modified: int = CREATED + 86400


def build(
    path: Path,
    models: list[Model],
    notes: list[Note],
    decks: dict[int, str] | None = None,
    media: dict[str, bytes] | None = None,
    latest: bool = False,
) -> Path:
    """Write an .apkg (or .colpkg) at *path*."""
    decks = decks or {1: "Default"}
    media = media or {}
    db = path.with_suffix(".db")
    _write_collection(db, models, notes, decks, latest)
    names = list(media)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        if latest:
            zf.writestr("collection.anki2", _dummy_collection(path))
            zf.writestr("collection.anki21b", compress(db.read_bytes()))
            zf.writestr("meta", _field(1, 3))
            entries = b"".join(
                _field(
                    1, _field(1, name) + _field(2, len(media[name])) + _field(3, _sha1(media[name]))
                )
                for name in names
            )
            zf.writestr("media", compress(entries))
            for index, name in enumerate(names):
                zf.writestr(str(index), compress(media[name]))
        else:
            zf.writestr("collection.anki2", db.read_bytes())
            zf.writestr("media", json.dumps({str(i): name for i, name in enumerate(names)}))
            for index, name in enumerate(names):
                zf.writestr(str(index), media[name])
    db.unlink()
    return path


def compress(data: bytes) -> bytes:
    try:
        from compression import zstd
    except ImportError:
        import zstandard

        return zstandard.ZstdCompressor().compress(data)
    return zstd.compress(data)


def _sha1(data: bytes) -> bytes:
    return hashlib.sha1(data).digest()


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.create_collation("unicase", lambda a, b: (a.lower() > b.lower()) - (a.lower() < b.lower()))
    return conn


def _write_collection(
    path: Path, models: list[Model], notes: list[Note], decks: dict[int, str], latest: bool
) -> None:
    conn = _connect(path)
    conn.executescript(_LEGACY_SCHEMA + _NOTES_AND_CARDS + (_LATEST_TABLES if latest else ""))
    if latest:
        _latest_types(conn, models, decks)
        legacy_models, legacy_decks = "", ""
    else:
        legacy_models = json.dumps({str(m.id): _legacy_model(m) for m in models})
        legacy_decks = json.dumps({str(i): {"id": i, "name": n} for i, n in decks.items()})
    conn.execute(
        "INSERT INTO col VALUES (1, ?, 0, 0, ?, 0, 0, 0, '{}', ?, ?, '{}', '{}')",
        (CREATED, 18 if latest else 11, legacy_models, legacy_decks),
    )
    _notes(conn, notes)
    conn.commit()
    conn.close()


def _legacy_model(model: Model) -> dict:
    return {
        "id": model.id,
        "name": model.name,
        "type": 1 if model.cloze else 0,
        "sortf": model.sort_field,
        "flds": [{"name": name, "ord": i} for i, name in enumerate(model.fields)],
        "tmpls": [
            {"name": name, "ord": i, "qfmt": q, "afmt": a}
            for i, (name, q, a) in enumerate(model.templates)
        ],
    }


def _latest_types(conn: sqlite3.Connection, models: list[Model], decks: dict[int, str]) -> None:
    for model in models:
        config = (_field(1, 1) if model.cloze else b"") + _field(2, model.sort_field)
        conn.execute("INSERT INTO notetypes VALUES (?, ?, 0, 0, ?)", (model.id, model.name, config))
        for i, name in enumerate(model.fields):
            conn.execute("INSERT INTO fields VALUES (?, ?, ?, ?)", (model.id, i, name, b""))
        for i, (name, q, a) in enumerate(model.templates):
            conn.execute(
                "INSERT INTO templates VALUES (?, ?, ?, 0, 0, ?)",
                (model.id, i, name, _field(1, q) + _field(2, a)),
            )
    for deck_id, name in decks.items():
        conn.execute(
            "INSERT INTO decks VALUES (?, ?, 0, 0, ?, ?)",
            (deck_id, name.replace("::", "\x1f"), b"", b""),
        )


def _notes(conn: sqlite3.Connection, notes: list[Note]) -> None:
    card_id = 1
    for note in notes:
        conn.execute(
            "INSERT INTO notes VALUES (?, ?, ?, ?, 0, ?, ?, 0, 0, 0, '')",
            (
                note.id,
                f"guid{note.id}",
                note.model,
                note.modified,
                " " + " ".join(note.tags) + " " if note.tags else "",
                "\x1f".join(note.fields),
            ),
        )
        for c in note.cards:
            conn.execute(
                "INSERT INTO cards VALUES (?, ?, ?, ?, 0, 0, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 0, '')",
                (
                    card_id,
                    note.id,
                    c.deck,
                    c.ord,
                    c.type,
                    c.queue,
                    c.due,
                    c.interval,
                    c.factor,
                    c.reps,
                    c.lapses,
                    c.home_due,
                    c.home_deck,
                ),
            )
            card_id += 1


def _dummy_collection(path: Path) -> bytes:
    """What a newer package holds for older Ankis: one note asking to update."""
    dummy = path.with_suffix(".dummy.db")
    old = Model(1, "Basic", ["Front", "Back"], [("Card 1", BASIC_FRONT, BASIC_BACK)])
    _write_collection(
        dummy,
        [old],
        [Note(1, 1, ["Please update to the latest Anki version", ""])],
        {1: "Default"},
        False,
    )
    data = dummy.read_bytes()
    dummy.unlink()
    return data


def _varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte, value = value & 0x7F, value >> 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def _field(number: int, value: int | str | bytes) -> bytes:
    if isinstance(value, int):
        return _varint(number << 3) + _varint(value)
    data = value.encode() if isinstance(value, str) else value
    return _varint(number << 3 | 2) + _varint(len(data)) + data
