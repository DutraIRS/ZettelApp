"""Read Anki's deck packages (.apkg) and collection packages (.colpkg).

A package is a zip holding the collection, an SQLite database, and the media files, named
"0", "1"… with a map from those names to the files' own. Anki has written three versions:
collection.anki2 and collection.anki21 (the media map is JSON), and since Anki 2.1.50
collection.anki21b, where the database, every media file and the map (a protobuf message)
are compressed with Zstandard, and the note types, decks and card templates have tables of
their own instead of JSON in the col table. A package of that version still holds a
collection.anki2, with one note asking to update Anki, for older versions to show.

The package is untrusted: nothing is extracted under a name it gives, every read is
bounded, and the database is opened read-only with SQLite's defensive mode on.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

from zettelapp.core.security import MAX_IMAGE_BYTES, UnsafeInputError
from zettelapp.i18n import _

MAX_COLLECTION_BYTES = 2 * 1024**3
MAX_MEMBERS = 500_000
MAX_NOTES = 200_000
MAX_CARDS = 1_000_000
MAX_VALUE_BYTES = 32 * 1024**2  # of one value: an old package has all its note types in one
MAX_MEDIA_MAP_BYTES = 64 * 1024**2
_CHUNK = 1024 * 1024

# What the package's "meta" file says about the version (anki/proto/anki/import_export.proto).
_LATEST = 3


@dataclass
class Template:
    name: str
    front: str  # the question's template
    back: str  # the answer's


@dataclass
class NoteType:
    id: int
    name: str
    cloze: bool
    fields: list[str]
    templates: list[Template]
    sort_field: int = 0


@dataclass
class AnkiNote:
    id: int  # when it was created, in milliseconds since 1970
    guid: str
    type_id: int
    fields: list[str]  # HTML
    tags: list[str]
    modified: int  # seconds since 1970


@dataclass
class AnkiCard:
    id: int
    note_id: int
    deck_id: int
    ord: int  # the template's number; in a cloze note type, the cloze number less one
    type: int  # 0 new, 1 learning, 2 review, 3 relearning
    queue: int  # -1 suspended, -2 and -3 buried, otherwise as type (and 3: learning, by day)
    due: int
    interval: int  # days; negative in learning (seconds)
    factor: int  # the ease in thousandths: 2500 is 2.5
    reps: int
    lapses: int
    home_deck: int = 0  # set while the card is in a filtered deck, with its due then in odue
    home_due: int = 0

    @property
    def deck(self) -> int:
        return self.home_deck or self.deck_id

    @property
    def suspended(self) -> bool:
        return self.queue == -1


@dataclass
class AnkiPackage:
    """An opened package. Use it in a with statement: its temporary copy of the database is
    deleted at the end."""

    name: str
    created: int  # the collection's creation, in seconds since 1970: review days count from it
    note_types: dict[int, NoteType]
    decks: dict[int, str]  # with "::" between the levels, as Anki shows them
    notes: list[AnkiNote]
    cards: dict[int, list[AnkiCard]]  # by note id, in template order
    latest: bool = False  # collection.anki21b, with compressed media
    _zip: zipfile.ZipFile | None = None
    _media: dict[str, str] = field(default_factory=dict)  # file name -> member
    _tmp: Path | None = None

    def __enter__(self) -> AnkiPackage:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        if self._zip is not None:
            self._zip.close()
            self._zip = None
        if self._tmp is not None:
            shutil.rmtree(self._tmp, ignore_errors=True)
            self._tmp = None

    def media(self, name: str) -> bytes | None:
        """The media file Anki knows as *name* (as the fields' HTML names it), or None when
        the package lacks it or it is larger than any picture a vault takes."""
        member = self._media.get(name)
        if member is None or self._zip is None:
            return None
        try:
            with self._zip.open(member) as raw:
                if self.latest:
                    return _read_bounded(_zstd_reader(raw), MAX_IMAGE_BYTES)
                return _read_bounded(raw, MAX_IMAGE_BYTES)
        except Exception:  # too large, missing or damaged (each decompressor has its error)
            return None


# --- the file ---------------------------------------------------------------------------


def open_package(path: str | Path) -> AnkiPackage:
    """Open an .apkg or .colpkg file. Raises UnsafeInputError for a file that isn't an Anki
    package, or one too large or damaged to read."""
    path = Path(path)
    try:
        zf = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise UnsafeInputError(_("This is not an Anki package.")) from exc
    tmp = Path(tempfile.mkdtemp(prefix="zettelapp-anki-"))
    try:
        package = _read(zf, tmp, path.name)
    except BaseException:
        zf.close()
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return package


def _read(zf: zipfile.ZipFile, tmp: Path, name: str) -> AnkiPackage:
    members = _checked_members(zf)
    latest = "collection.anki21b" in members
    collection = next(
        (
            m
            for m in ("collection.anki21b", "collection.anki21", "collection.anki2")
            if m in members
        ),
        None,
    )
    if collection is None:
        raise UnsafeInputError(_("This is not an Anki package."))
    db_path = tmp / "collection.db"
    with zf.open(collection) as raw, open(db_path, "wb") as out:
        _copy_bounded(_zstd_reader(raw) if latest else raw, out, MAX_COLLECTION_BYTES)
    try:
        package = _read_collection(db_path, name)
    except UnsafeInputError:
        raise
    except (
        sqlite3.Error,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
        RecursionError,
    ) as exc:
        raise _unreadable(exc) from exc
    package.latest = latest
    package._zip, package._tmp = zf, tmp
    package._media = _media_map(zf, members, latest)
    return package


def _checked_members(zf: zipfile.ZipFile) -> set[str]:
    infos = zf.infolist()
    if len(infos) > MAX_MEMBERS:
        raise UnsafeInputError(_("The archive contains too many files."))
    if any(info.flag_bits & 0x1 for info in infos):
        raise UnsafeInputError(_("The archive is password-protected."))
    return {info.filename for info in infos}


def _zstd_reader(raw: IO[bytes]) -> IO[bytes]:
    """A stream of *raw* decompressed: Python 3.14 has Zstandard, older ones the zstandard
    package (on Android too)."""
    try:
        from compression import zstd  # type: ignore[import-not-found]
    except ImportError:
        pass
    else:
        return zstd.ZstdFile(raw)
    try:
        import zstandard
    except ImportError as exc:
        raise UnsafeInputError(
            _(
                "This Anki package is compressed in a way this copy of ZettelApp can't read. "
                "In Anki, export it again with “Support older Anki versions” ticked."
            )
        ) from exc
    return zstandard.ZstdDecompressor().stream_reader(raw, read_across_frames=True)


def _copy_bounded(source: IO[bytes], out: IO[bytes], limit: int) -> None:
    written = 0
    try:
        while chunk := source.read(_CHUNK):
            written += len(chunk)
            if written > limit:
                raise UnsafeInputError(_("The archive is too large to import."))
            out.write(chunk)
    except UnsafeInputError:
        raise
    except Exception as exc:  # damaged, or not Zstandard: each library has its own error
        raise _unreadable(exc) from exc


def _unreadable(exc: Exception) -> UnsafeInputError:
    return UnsafeInputError(_("The Anki collection could not be read: {error}").format(error=exc))


def _read_bounded(source: IO[bytes], limit: int) -> bytes:
    data = source.read(limit + 1)
    if len(data) > limit:
        raise UnsafeInputError(_("A file in the archive is too large to import."))
    return data


def _media_map(zf: zipfile.ZipFile, members: set[str], latest: bool) -> dict[str, str]:
    """Media file names mapped to the members holding them; empty if the map is unreadable."""
    if "media" not in members:
        return {}
    try:
        with zf.open("media") as raw:
            data = _read_bounded(_zstd_reader(raw) if latest else raw, MAX_MEDIA_MAP_BYTES)
        pairs = list(_latest_media(data) if latest else _legacy_media(data))
    except Exception:  # damaged: the notes still come in, without their media
        return {}
    return {name: member for name, member in pairs if member in members and name}


def _legacy_media(data: bytes) -> Iterator[tuple[str, str]]:
    raw = json.loads(data.decode("utf-8") or "{}")
    if not isinstance(raw, dict):
        return
    for member, name in raw.items():
        if isinstance(name, str):
            yield name, str(member)


def _latest_media(data: bytes) -> Iterator[tuple[str, str]]:
    """MediaEntries: each entry's name (field 1) is stored as the entry's index, or as its
    legacy_zip_filename (field 255) when it has one."""
    for index, entry in enumerate(proto_fields(data).get(1, [])):
        fields = proto_fields(entry)
        name = fields.get(1, [b""])[0]
        member = fields.get(255, [index])[0]
        if isinstance(name, bytes) and isinstance(member, int):
            yield name.decode("utf-8", "replace"), str(member)


# --- the database -----------------------------------------------------------------------


def _connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"{path.as_uri()}?mode=ro&immutable=1", uri=True)
    defensive = getattr(sqlite3, "SQLITE_DBCONFIG_DEFENSIVE", None)
    if defensive is not None and hasattr(conn, "setconfig"):
        conn.setconfig(defensive, True)
    conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_VALUE_BYTES)
    conn.execute("PRAGMA trusted_schema = OFF")
    conn.create_collation("unicase", _unicase)  # Anki's own, in its newer tables' indexes
    conn.row_factory = sqlite3.Row
    return conn


def _unicase(a: str, b: str) -> int:
    a, b = a.casefold(), b.casefold()
    return (a > b) - (a < b)


def _tables(conn: sqlite3.Connection) -> set[str]:
    """The database's tables. Anki makes no views and no virtual tables, which a package could
    use to give rows without end. What a row makes is in its SQL: its type can say otherwise."""
    rows = conn.execute("SELECT type, name, sql FROM sqlite_master").fetchall()
    for _kind, name, sql in rows:
        made = str(sql or "CREATE INDEX").upper().split()[:2]  # an automatic index has no SQL
        if made not in (["CREATE", "TABLE"], ["CREATE", "INDEX"], ["CREATE", "UNIQUE"]):
            raise ValueError(f"unexpected in the database: {name}")
    return {name for kind, name, _sql in rows if kind == "table"}


def _read_collection(path: Path, name: str) -> AnkiPackage:
    conn = _connect(path)
    try:
        tables = _tables(conn)
        col = conn.execute("SELECT * FROM col").fetchone()
        if "notetypes" in tables:
            note_types, decks = _latest_note_types(conn), _latest_decks(conn)
        else:
            note_types, decks = _legacy_note_types(col), _legacy_decks(col)
        return AnkiPackage(
            name=name,
            created=int(col["crt"] or 0),
            note_types=note_types,
            decks=decks,
            notes=_notes(conn),
            cards=_cards(conn),
        )
    finally:
        conn.close()


def _legacy_note_types(col: sqlite3.Row) -> dict[int, NoteType]:
    models = json.loads(col["models"] or "{}")
    types = {}
    for key, raw in models.items():
        fields = sorted(raw.get("flds") or [], key=lambda f: f.get("ord", 0))
        templates = sorted(raw.get("tmpls") or [], key=lambda t: t.get("ord", 0))
        types[int(key)] = NoteType(
            id=int(key),
            name=str(raw.get("name") or ""),
            cloze=raw.get("type") == 1,
            fields=[str(f.get("name") or "") for f in fields],
            templates=[_legacy_template(t) for t in templates],
            sort_field=int(raw.get("sortf") or 0),
        )
    return types


def _legacy_template(raw: dict) -> Template:
    return Template(
        str(raw.get("name") or ""), str(raw.get("qfmt") or ""), str(raw.get("afmt") or "")
    )


def _legacy_decks(col: sqlite3.Row) -> dict[int, str]:
    decks = json.loads(col["decks"] or "{}")
    return {int(key): str(raw.get("name") or "") for key, raw in decks.items()}


def _latest_note_types(conn: sqlite3.Connection) -> dict[int, NoteType]:
    types = {}
    for r in conn.execute("SELECT id, name, config FROM notetypes"):
        config = proto_fields(r["config"] or b"")
        types[r["id"]] = NoteType(
            id=r["id"],
            name=r["name"],
            cloze=config.get(1, [0])[0] == 1,
            fields=[],
            templates=[],
            sort_field=int(config.get(2, [0])[0]),
        )
    for r in conn.execute("SELECT ntid, name FROM fields ORDER BY ntid, ord"):
        if r["ntid"] in types:
            types[r["ntid"]].fields.append(r["name"])
    for r in conn.execute("SELECT ntid, name, config FROM templates ORDER BY ntid, ord"):
        if r["ntid"] in types:
            config = proto_fields(r["config"] or b"")
            types[r["ntid"]].templates.append(
                Template(r["name"], _text(config.get(1)), _text(config.get(2)))
            )
    return types


def _text(values: list | None) -> str:
    value = values[0] if values else b""
    return value.decode("utf-8", "replace") if isinstance(value, bytes) else ""


def _latest_decks(conn: sqlite3.Connection) -> dict[int, str]:
    return {
        r["id"]: r["name"].replace("\x1f", "::") for r in conn.execute("SELECT id, name FROM decks")
    }


def _notes(conn: sqlite3.Connection) -> list[AnkiNote]:
    notes = []
    for r in conn.execute("SELECT id, guid, mid, mod, tags, flds FROM notes ORDER BY id"):
        if len(notes) >= MAX_NOTES:
            raise UnsafeInputError(_("The archive contains too many files."))
        notes.append(
            AnkiNote(
                id=r["id"],
                guid=str(r["guid"]),
                type_id=r["mid"],
                fields=str(r["flds"]).split("\x1f"),
                tags=str(r["tags"] or "").split(),
                modified=int(r["mod"] or 0),
            )
        )
    return notes


def _cards(conn: sqlite3.Connection) -> dict[int, list[AnkiCard]]:
    cards: dict[int, list[AnkiCard]] = {}
    if conn.execute("SELECT count(*) FROM cards").fetchone()[0] > MAX_CARDS:
        raise UnsafeInputError(_("The archive is too large to import."))
    query = (  # in the order of AnkiCard's fields
        "SELECT id, nid, did, ord, type, queue, due, ivl, factor, reps, lapses, odid, odue "
        "FROM cards ORDER BY nid, ord"
    )
    for row in conn.execute(query):
        card = AnkiCard(*(int(value or 0) for value in row))  # a column can hold anything
        cards.setdefault(card.note_id, []).append(card)
    return cards


# --- protobuf ---------------------------------------------------------------------------


def proto_fields(data: bytes) -> dict[int, list]:
    """The fields of a protobuf message, by number: varints as ints, everything
    length-delimited (strings, bytes, messages) as bytes. Enough for the few messages a
    package holds; ValueError for one that is damaged."""
    fields: dict[int, list] = {}
    i = 0
    while i < len(data):
        key, i = _varint(data, i)
        value, i = _proto_value(data, i, key & 7)
        fields.setdefault(key >> 3, []).append(value)
    return fields


def _proto_value(data: bytes, i: int, wire: int) -> tuple[int | bytes, int]:
    if wire == 0:
        return _varint(data, i)
    sizes = {1: 8, 5: 4}
    if wire == 2:
        size, i = _varint(data, i)
    elif wire in sizes:
        size = sizes[wire]
    else:
        raise ValueError(f"unsupported protobuf wire type {wire}")
    if i + size > len(data):
        raise ValueError("truncated protobuf message")
    return data[i : i + size], i + size


def _varint(data: bytes, i: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        if i >= len(data) or shift > 63:
            raise ValueError("damaged protobuf varint")
        byte = data[i]
        i += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, i
        shift += 7
