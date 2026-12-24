"""Import ZettelApp archives/JSON, Markdown folders (Obsidian, Notion, Joplin, Logseq and other
apps export Markdown), Evernote exports and Anki packages (anki_import).

Imported files are untrusted: archive paths are validated (no zip-slip),
sizes are bounded, every field is type-checked, and images are re-verified
by content before they are stored. Each import runs in one vault transaction,
so an import that fails leaves the vault unchanged.
"""

from __future__ import annotations

import codecs
import json
import locale
import re
import tempfile
import zipfile
import zlib
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

import yaml

from zettelapp.core.enex import enml_to_markdown, read_enex
from zettelapp.core.models import (
    LINE_STYLES,
    START_TIPS,
    TARGET_TIPS,
    TEXT_ORIGINS,
    Flashcard,
    LinkType,
    Note,
    least_used_line_style,
    sanitize_mindmap,
    utc_now,
)
from zettelapp.core.security import (
    MAX_ARCHIVE_MANIFEST_BYTES,
    MAX_IMAGE_BYTES,
    UnsafeInputError,
    check_zip,
    is_openable_url,
    is_valid_asset_name,
    is_valid_note_id,
    resolve_inside,
    safe_filename,
    safe_member_path,
)
from zettelapp.core.storage import MAX_BODY, MAX_TITLE, Vault, VaultError
from zettelapp.core.textutil import (
    WIKILINK_RE,
    fold,
    link_alias,
    link_names,
    normalize_tag,
)
from zettelapp.i18n import _, n_

MAX_JSON_BYTES = MAX_ARCHIVE_MANIFEST_BYTES
MAX_MARKDOWN_FILES = 20_000
MAX_MARKDOWN_BYTES = 5 * 1024 * 1024

_FRONT_MATTER_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
_HEADING_RE = re.compile(r"^#\s+(.+)$", re.M)
_MD_IMAGE_RE = re.compile(r"!\[([^\[\]]*)\]\(<?((?:[^)>\s\]]|\](?!\())++)>?(?:\s+\"[^\"]*\")?\)")
_EMBED_RE = re.compile(r"!\[\[([^\[\]|]+?\.(?:png|jpe?g|gif|webp|bmp))(?:\|[^\[\]]*)?\]\]", re.I)
# An embedded note (![[Other note]]): ZettelApp links to it instead.
_NOTE_EMBED_RE = re.compile(r"!(?=\[\[(?![^\[\]|]+?\.(?:png|jpe?g|gif|webp|bmp)[\]|]))", re.I)
# A relative link to another Markdown file, as Notion writes them and Obsidian can.
_MD_LINK_RE = re.compile(
    r"(?<!!)\[([^\[\]\n]*)\]\(<?((?:[^)<>\s:\]]|\](?!\())+(?<=\.md))>?\)", re.I
)
# Notion adds a 32-digit ID to every file name: "Reading list 0a1b….md".
_NOTION_ID_RE = re.compile(r"\s+[0-9a-f]{32}$")
# A file name Windows can't create: such a character, a trailing dot or space, a device name.
_UNWRITABLE_RE = re.compile(
    r'[<>:"|?*\x00-\x1f]|[. ]$|^(?:con|prn|aux|nul|com\d|lpt\d)(?:\.|$)', re.I
)
_ASSET_REF_RE = re.compile(r"asset:([0-9a-f]{20}\.(?:png|jpg|gif|webp|bmp))")


@dataclass
class ImportResult:
    notes: int = 0
    links: int = 0
    cards: int = 0
    images: int = 0
    skipped: int = 0
    warnings: list[str] = field(default_factory=list)

    def warn(self, message: str) -> None:
        if len(self.warnings) < 50:
            self.warnings.append(message)


def import_path(vault: Vault, path: str | Path, anki=None) -> ImportResult:
    """Import a file or folder; the journal records it as one import, named after it. *anki*
    is what an Anki package's notes and cards become (anki_import.AnkiOptions)."""
    path = Path(path)
    with vault.acting("import", via=path.name):
        try:
            with vault.bulk_writes():
                return _import_path(vault, path, anki)
        except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, LookupError) as exc:
            # damaged, compressed in a way Python can't read, or in an unknown encoding
            raise UnsafeInputError(str(exc)) from exc
        except RecursionError as exc:  # lists inside lists without end, made to break the app
            raise UnsafeInputError(_("The file is too large to import.")) from exc


def _import_path(vault: Vault, path: Path, anki=None) -> ImportResult:
    if path.is_dir():
        return import_markdown_folder(vault, path)
    suffix = path.suffix.lower()
    if suffix in (".apkg", ".colpkg"):
        from zettelapp.core.anki_import import import_anki  # it builds on this module

        return import_anki(vault, path, anki)
    if suffix == ".json":
        if path.stat().st_size > MAX_JSON_BYTES:
            raise UnsafeInputError(_("The file is too large to import."))
        return import_data(vault, json.loads(path.read_text(encoding="utf-8-sig")))
    if suffix == ".enex":
        return import_enex(vault, path)
    if suffix == ".md":
        result = ImportResult()
        with vault.transaction():
            _import_markdown_files(vault, path.parent.resolve(), [path.resolve()], result)
        return result
    if suffix == ".zip":
        return _import_zip(vault, path)
    raise UnsafeInputError(_("Unsupported file type: {name}").format(name=suffix or path.name))


def _import_zip(vault: Vault, path: Path) -> ImportResult:
    """A ZettelApp archive, or a zip of Markdown files."""
    with zipfile.ZipFile(path) as zf:
        check_zip(zf)
        names = zf.namelist()
        if "manifest.json" in names:
            return _import_archive(vault, zf)
        if any(n.lower().endswith(".md") for n in names):
            with tempfile.TemporaryDirectory(prefix="zettelapp-import-") as tmp:
                renamed = _extract(zf, Path(tmp))
                return import_markdown_folder(vault, Path(tmp), renamed)
    raise UnsafeInputError(
        _("This archive contains neither a ZettelApp export nor Markdown files.")
    )


def _writable_name(name: str) -> str:
    """*name*, or where this or another system couldn't create a file of that name, one it can."""
    if not _UNWRITABLE_RE.search(name) and len(name.encode("utf-8", "replace")) <= 240:
        return name
    path = PurePosixPath(name)
    suffix = safe_filename(path.suffix[1:], "")
    return safe_filename(path.stem) + (f".{suffix}" if suffix else "")


def _extract(zf: zipfile.ZipFile, dest: Path) -> dict[Path, str]:
    """Unpack *zf* into *dest*. Files whose names had to change (see _writable_name, and two
    that differ only in case) are returned: where each went, and the name it had."""
    renamed: dict[Path, str] = {}
    taken: set[str] = set()
    for info in zf.infolist():
        if info.is_dir():
            continue
        member = safe_member_path(info.filename)
        target = resolve_inside(dest, "/".join(_writable_name(p) for p in member.parts))
        stem, copy = target.stem, 1
        while str(target).casefold() in taken:
            copy += 1
            target = target.with_name(f"{stem} ({copy}){target.suffix}")
        taken.add(str(target).casefold())
        if target.name != member.name:
            renamed[target] = member.name
        target.parent.mkdir(parents=True, exist_ok=True)
        with zf.open(info) as src, open(target, "wb") as out:
            remaining = info.file_size
            while remaining:
                chunk = src.read(min(1024 * 1024, remaining))
                if not chunk:
                    raise UnsafeInputError(_("A file in the archive ended unexpectedly."))
                out.write(chunk)
                remaining -= len(chunk)
    return renamed


# --- ZettelApp archive / JSON -----------------------------------------------


def _import_archive(vault: Vault, zf: zipfile.ZipFile) -> ImportResult:
    info = zf.getinfo("manifest.json")
    if info.file_size > MAX_JSON_BYTES:
        raise UnsafeInputError(_("The archive manifest is too large."))
    data = json.loads(zf.read(info).decode("utf-8"))
    _validate_import_data(data)
    asset_map: dict[str, str] = {}
    result = ImportResult()
    with vault.transaction():
        for name in data.get("assets", []):
            if not is_valid_asset_name(name):
                continue
            try:
                member = zf.getinfo(f"assets/{name}")
            except KeyError:
                result.warn(_("Missing image {name}").format(name=name))
                continue
            if member.file_size > MAX_IMAGE_BYTES:
                result.warn(_("Skipped oversized image {name}").format(name=name))
                continue
            try:
                asset_map[name] = vault.add_image(zf.read(member), name)
                result.images += 1
            except UnsafeInputError as exc:
                result.warn(_("Skipped image {name}: {error}").format(name=name, error=exc))
        return _import_data(vault, data, asset_map, result)


def _clipped(value, limit: int) -> str:
    """*value* cut to *limit* characters, or "" if it isn't a string: imports are lenient, unlike
    MCP tool input (mcp_server._string_arg), which is refused."""
    return value[:limit] if isinstance(value, str) else ""


def _timestamp(value) -> str | None:
    """*value* as the time a note is stamped with, or None when it isn't one this computer can
    show (Windows has none before 1970)."""
    try:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        elif isinstance(value, date) and not isinstance(value, datetime):  # YAML's bare dates
            value = datetime(value.year, value.month, value.day)
        if not isinstance(value, datetime):
            return None
        local = value.astimezone()
    except (OSError, OverflowError, ValueError):
        return None
    return (value if value.tzinfo else local).isoformat(timespec="seconds")


def _file_time(path: Path) -> datetime:
    """When *path* was last changed; now, where that is no date this computer can show."""
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).astimezone()
    except (OSError, OverflowError, ValueError):
        return datetime.now().astimezone()


def _validate_link_style(raw: dict) -> None:
    """A link type's line style and arrow tip may be missing (older exports) but not
    unknown."""
    name = str(raw.get("id"))[:40]
    for key, allowed, message in (
        ("line_style", LINE_STYLES, _("Link type “{name}” has an unknown line style: {value}")),
        ("arrow", TARGET_TIPS, _("Link type “{name}” has an unknown arrow tip: {value}")),
        ("start_arrow", START_TIPS, _("Link type “{name}” has an unknown arrow tip: {value}")),
    ):
        value = raw.get(key)
        if value is not None and (not isinstance(value, str) or value not in allowed):
            raise UnsafeInputError(message.format(name=name, value=str(value)[:40]))


def _validate_import_data(data) -> None:
    if not isinstance(data, dict) or data.get("format") != "zettelapp":
        raise UnsafeInputError(_("This is not a ZettelApp export."))
    if not isinstance(data.get("version"), int) or data["version"] > 1:
        raise UnsafeInputError(_("This export was made by a newer version of ZettelApp."))
    for field_name in ("link_types", "notes", "links", "flashcards", "assets", "tag_relationships"):
        value = data.get(field_name)
        if value is not None and not isinstance(value, list):
            raise UnsafeInputError(
                _("The export field “{field}” must be a list.").format(field=field_name)
            )
    for raw in data.get("link_types") or []:
        if isinstance(raw, dict):
            _validate_link_style(raw)
    _validate_mindmaps(data.get("notes") or [])


def _validate_mindmaps(notes: list) -> None:
    """Raise if a note's mind map is unusable."""
    for raw in notes:
        if isinstance(raw, dict) and raw.get("mindmap") is not None:
            sanitize_mindmap(raw["mindmap"], strict=True)


def import_data(
    vault: Vault, data, asset_map: dict[str, str] | None = None, result: ImportResult | None = None
) -> ImportResult:
    _validate_import_data(data)
    with vault.transaction():
        return _import_data(vault, data, asset_map, result)


def _import_data(
    vault: Vault, data, asset_map: dict[str, str] | None = None, result: ImportResult | None = None
) -> ImportResult:
    result = result or ImportResult()
    asset_map = asset_map or {}
    _import_link_types(vault, data.get("link_types") or [])
    id_map, pending = _create_imported_notes(vault, data.get("notes") or [], result)
    for note, raw in pending:
        _fill_imported_note(vault, note, raw, id_map, asset_map)
        result.notes += 1
    _import_links(vault, data.get("links") or [], id_map, result)
    _import_cards(vault, data.get("flashcards") or [], id_map, asset_map, result)
    _import_tag_relationships(vault, data.get("tag_relationships") or [], result)
    return result


def _import_link_types(vault: Vault, raw_types: list) -> None:
    existing_types = vault.link_type_map()
    for raw in raw_types:
        if not isinstance(raw, dict) or not isinstance(raw.get("id"), str):
            continue
        existing = existing_types.get(raw["id"])
        # Old exports have no style fields. Preserve an existing type's style; give a
        # genuinely new type the least-used line so adjacent types remain distinct.
        line_style = raw.get("line_style") or (
            existing.line_style if existing else least_used_line_style(vault.link_types())
        )
        imported = vault.save_link_type(
            LinkType(
                raw["id"],
                _clipped(raw.get("label"), 60),
                _clipped(raw.get("inverse_label"), 60),
                _clipped(raw.get("color"), 7),
                bool(raw.get("directed", True)),
                line_style=line_style,
                arrow=raw.get("arrow") or (existing.arrow if existing else "triangle"),
                start_arrow=raw.get("start_arrow")
                or (existing.start_arrow if existing else "none"),
                transitive=bool(raw.get("transitive", existing.transitive if existing else False)),
            )
        )
        existing_types[imported.id] = imported


def _create_imported_notes(
    vault: Vault, raw_notes: list, result: ImportResult
) -> tuple[dict[str, str], list[tuple[Note, dict]]]:
    """Create a note, title only, for each imported one that isn't already here word for word.
    Returns the archive's ids mapped to the vault's, and the new notes with what fills them."""
    id_map: dict[str, str] = {}
    pending: list[tuple[Note, dict]] = []
    for raw in raw_notes:
        if not isinstance(raw, dict):
            continue
        old_id = raw.get("id")
        title, body = _clipped(raw.get("title"), MAX_TITLE), _clipped(raw.get("body"), MAX_BODY)
        if is_valid_note_id(old_id):
            current = vault.get_note(old_id)
            if current is not None and current.title == title and current.body == body:
                id_map[old_id] = old_id
                result.skipped += 1
                continue
            new_id = old_id if current is None else None
        else:
            new_id = None
        note = vault.create_note(
            title=title, note_id=new_id, created=_timestamp(raw.get("created"))
        )
        if is_valid_note_id(old_id):
            id_map[old_id] = note.id
        pending.append((note, raw))
    return id_map, pending


def _remap_body(body: str, id_map: dict[str, str], asset_map: dict[str, str]) -> str:
    """*body* with its pictures and links pointing at the vault's names for them."""
    body = _ASSET_REF_RE.sub(lambda m: "asset:" + asset_map.get(m.group(1), m.group(1)), body)

    def relink(m: re.Match) -> str:
        target = m.group("target").strip()
        if target in id_map and id_map[target] != target:
            return m.group(0).replace(target, id_map[target], 1)
        return m.group(0)

    return WIKILINK_RE.sub(relink, body)


def _fill_imported_note(
    vault: Vault, note: Note, raw: dict, id_map: dict[str, str], asset_map: dict[str, str]
) -> None:
    note.body = _remap_body(_clipped(raw.get("body"), MAX_BODY), id_map, asset_map)
    note.url = _clipped(raw.get("url"), 2048)
    image = raw.get("image")
    note.image = asset_map.get(image, image) if isinstance(image, str) else ""
    raw_tags = raw.get("tags")
    note.tags = (
        [tag for tag in raw_tags if isinstance(tag, str)][:200]
        if isinstance(raw_tags, list)
        else []
    )
    note.mindmap = sanitize_mindmap(raw.get("mindmap")) if raw.get("mindmap") else None
    _save_imported(vault, note, raw.get("modified"), raw.get("alarm"))


def _save_imported(vault: Vault, note: Note, modified, alarm) -> None:
    """Save an imported note, with the edit date and the alarm it came with."""
    note.modified = _timestamp(modified) or note.modified
    note.alarm = _clipped(alarm, 40)
    vault.save_note(note, touch=False)
    if note.alarm and note.alarm <= utc_now():
        # An alarm whose time has passed comes in as already announced: importing someone
        # else's archive shouldn't make a notification pop up straight away.
        vault.mark_alarm_fired(note.id)


def _import_links(vault: Vault, raw_links: list, id_map: dict[str, str], result: ImportResult):
    for raw in raw_links:
        if not isinstance(raw, dict) or raw.get("origin") in TEXT_ORIGINS:
            continue  # inline links are re-created from the note text
        raw_src, raw_dst = raw.get("src"), raw.get("dst")
        src = id_map.get(raw_src) if isinstance(raw_src, str) else None
        dst = id_map.get(raw_dst) if isinstance(raw_dst, str) else None
        if (
            src
            and dst
            and vault.add_link(src, dst, _clipped(raw.get("type"), 40) or "related", "manual")
        ):
            result.links += 1


def _import_cards(
    vault: Vault,
    raw_cards: list,
    id_map: dict[str, str],
    asset_map: dict[str, str],
    result: ImportResult,
) -> None:
    for raw in raw_cards:
        if not isinstance(raw, dict) or raw.get("source") == "inline":
            continue
        raw_note_id = raw.get("note_id")
        note_id = id_map.get(raw_note_id) if isinstance(raw_note_id, str) else None
        front = _clipped(raw.get("front"), 20_000)
        if note_id and front:
            card = Flashcard(
                None,
                note_id,
                _remap_body(front, id_map, asset_map),
                _remap_body(_clipped(raw.get("back"), 20_000), id_map, asset_map),
                "cloze" if raw.get("kind") == "cloze" else "basic",
            )
            if not _has_card(vault, card):  # imported again: the note has it already
                vault.save_card(card)
                result.cards += 1


def _has_card(vault: Vault, card: Flashcard) -> bool:
    wanted = (card.front, card.back, card.kind)
    return any((c.front, c.back, c.kind) == wanted for c in vault.cards_for(card.note_id))


def _import_tag_relationships(vault: Vault, raw_relationships: list, result: ImportResult):
    for raw in raw_relationships:
        if not isinstance(raw, dict):
            continue
        source, target = _clipped(raw.get("source"), 60), _clipped(raw.get("target"), 60)
        try:
            vault.add_tag_relationship(source, target, _clipped(raw.get("type"), 20))
        except VaultError as exc:
            result.warn(
                _("Skipped the tag relationship {source} → {target}: {error}").format(
                    source=source, target=target, error=exc
                )
            )


# --- Markdown folders -------------------------------------------------------------


def import_markdown_folder(
    vault: Vault, folder: Path, renamed: dict[Path, str] | None = None
) -> ImportResult:
    """Import the Markdown files of *folder*. *renamed* is what _extract returned."""
    result = ImportResult()
    folder = folder.resolve()  # one spelling of every path, for links between the files
    files = []
    for path in sorted(folder.rglob("*.md")):
        if any(part.startswith(".") for part in path.relative_to(folder).parts):
            continue  # skip .obsidian, .trash and other hidden folders
        if not path.is_file() or not _inside(folder, path):
            continue  # a folder called x.md, or a symbolic link to a file elsewhere on disk
        files.append(path)
        if len(files) > MAX_MARKDOWN_FILES:
            raise UnsafeInputError(_("The folder contains too many Markdown files."))
    with vault.transaction():
        _import_markdown_files(vault, folder, files, result, renamed)
    return result


def _inside(root: Path, path: Path) -> bool:
    """True when *path*, symbolic links followed, is within *root* (already resolved)."""
    try:
        resolved = path.resolve()
    except OSError:
        return False
    return resolved == root or root in resolved.parents


def _decoded(data: bytes) -> tuple[str, bool]:
    """A text file's content, and whether it was clear how to read it. UTF-8 is, and so is
    UTF-16 with its byte-order mark; anything else is read as this computer's older
    encoding, unless it is mostly UTF-8 with a few damaged bytes."""
    utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    try:
        text, sure = data.decode("utf-16" if utf16 else "utf-8-sig"), True
    except UnicodeDecodeError:
        text, sure = data.decode("utf-8-sig", errors="replace"), False
        damaged = text.count("\ufffd")
        if sum(c > "\x7f" for c in text) - damaged <= damaged:
            own = locale.getencoding()
            if codecs.lookup(own).name == "utf-8":
                own = "cp1252"  # Linux and Android: the likeliest of the older ones
            text = data.decode(own, errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n"), sure


class _FrontMatterLoader(yaml.SafeLoader):
    """Reads YAML without its base-60 numbers: 12:30 is a time or a title, not 750, and a long
    one took minutes to work out (CVE-2026-142207; Android's PyYAML is older than the fix).
    Only a short value can be repeated by an alias, as some programs write two equal dates:
    a list of aliases to lists of aliases grows to gigabytes from a few lines."""

    def compose_node(self, parent, index):
        repeated = self.check_event(yaml.AliasEvent)
        node = super().compose_node(parent, index)
        if repeated and not (isinstance(node, yaml.ScalarNode) and len(node.value) <= 200):
            raise yaml.YAMLError("an alias to a list, a mapping or a long text")
        return node


def _number(loader: yaml.SafeLoader, node: yaml.ScalarNode):
    if ":" in node.value:
        return node.value
    return yaml.SafeLoader.yaml_constructors[node.tag](loader, node)


for _tag in ("tag:yaml.org,2002:int", "tag:yaml.org,2002:float"):
    _FrontMatterLoader.add_constructor(_tag, _number)


def _parse_front_matter(text: str) -> tuple[dict, str]:
    m = _FRONT_MATTER_RE.match(text)
    if not m:
        return {}, text
    try:
        meta = _FrontMatterLoader(m.group(1)).get_single_data()
    except Exception:  # not only YAMLError: "date: 2024-13-45" is a ValueError, and so on
        return {}, text  # kept as text, as any front matter that can't be read
    return (meta if isinstance(meta, dict) else {}), text[m.end() :]


_IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")


def _import_markdown_files(
    vault: Vault,
    root: Path,
    files: list[Path],
    result: ImportResult,
    renamed: dict[Path, str] | None = None,
) -> None:
    _MarkdownImport(vault, root, result, renamed or {}).run(files)


def _listed(value) -> list:
    """A front matter value meant to be a list, which may have been written as one item."""
    if not value:
        return []
    return value if isinstance(value, list) else [value]


class _MarkdownImport:
    """Markdown files from one folder (Obsidian, Notion, Logseq...) into notes, in steps: read
    each file, create its note, learn the names other files may link it by, then rewrite the
    links and images of each body and save it."""

    def __init__(self, vault: Vault, root: Path, result: ImportResult, renamed: dict[Path, str]):
        self.vault = vault
        self.root = root
        self.result = result
        self.renamed = renamed  # files whose names an archive had to change
        self.images_by_name: dict[str, Path] = {}
        self.created: dict[str, Note] = {}  # file path -> its note
        self.stems: dict[str, Note] = {}  # file names and aliases -> note
        self.paths: dict[str, Note] = {}  # paths from the root, without .md -> note
        self.title_count: dict[str, int] = {}

    def run(self, files: list[Path]) -> None:
        self._index_images()
        parsed = self._read(files)
        self._create_notes(parsed)
        self._index_names(parsed)
        self._count_titles()
        for path, meta, body, _title in parsed:
            self._fill(self.created[str(path)], path, meta, body)

    def _name(self, path: Path) -> str:
        return self.renamed.get(path, path.name)

    def _stem(self, path: Path) -> str:
        return PurePosixPath(self._name(path)).stem  # as the archive had it, ":" and all

    def _index_images(self) -> None:
        for p in self.root.rglob("*"):
            if p.suffix.lower() in _IMAGE_SUFFIXES and p.is_file() and _inside(self.root, p):
                self.images_by_name.setdefault(self._name(p).lower(), p)

    def _read(self, files: list[Path]) -> list[tuple[Path, dict, str, str]]:
        parsed = []
        for path in files:
            try:
                if path.stat().st_size > MAX_MARKDOWN_BYTES:
                    self.result.warn(
                        _("Skipped {name}: file too large").format(name=self._name(path))
                    )
                    continue
                text, sure = _decoded(path.read_bytes())
            except OSError as exc:  # locked, or not allowed: the others still come in
                self.result.warn(
                    _("Skipped {name}: {error}").format(name=self._name(path), error=exc.strerror)
                )
                continue
            if not sure:
                self.result.warn(
                    _("{name} is not UTF-8 text, so some of its letters may be wrong.").format(
                        name=self._name(path)
                    )
                )
            meta, body = _parse_front_matter(text)
            title = meta.get("title") if isinstance(meta.get("title"), str) else None
            if not title:
                heading = _HEADING_RE.search(body)
                title = (
                    heading.group(1).strip() if heading else _NOTION_ID_RE.sub("", self._stem(path))
                )
            parsed.append((path, meta, body, title[:MAX_TITLE]))
        return parsed

    def _create_notes(self, parsed) -> None:
        """Map file stems (how Obsidian links) and titles to the new notes."""
        for path, meta, _body, title in parsed:
            wanted = meta.get("id") if isinstance(meta.get("id"), str) else None
            note_id = (
                wanted
                if is_valid_note_id(wanted) and not self.vault.note_exists(wanted, True)
                else None
            )
            when = _file_time(path)
            if note_id is None:
                note_id = self.vault.new_note_id(when)
            self.created[str(path)] = self.vault.create_note(
                title=title,
                note_id=note_id,
                created=_timestamp(meta.get("created")) or when.isoformat(timespec="seconds"),
            )

    def _index_names(self, parsed) -> None:
        """How other files may name each note: its file name (with or without Notion's ID) and
        the aliases in its front matter. Where two files share a name, a bare link goes to the one
        nearest the root, as in Obsidian; a link by path ([[Folder/Note]]) names either exactly."""
        for path, meta, _body, _title in sorted(parsed, key=lambda p: (len(p[0].parts), str(p[0]))):
            note = self.created[str(path)]
            self.paths[fold(path.relative_to(self.root).with_suffix("").as_posix())] = note
            aliases = _listed(meta.get("aliases") or meta.get("alias"))
            stem = self._stem(path)
            for name in (stem, _NOTION_ID_RE.sub("", stem), *aliases):
                if isinstance(name, str) and name.strip():
                    self.stems.setdefault(fold(name.strip()), note)

    def _count_titles(self) -> None:
        """A title two notes share (two imported files, or one already in the vault) would link
        to either: such links name the note by its id, with the title as the text shown."""
        for existing in self.vault.all_notes():
            self.title_count[fold(existing.title)] = (
                self.title_count.get(fold(existing.title), 0) + 1
            )

    def _wikilink(self, linked: Note, alias: str | None) -> str:
        shared = self.title_count.get(fold(linked.title), 0) > 1
        if shared or not link_names(linked.title.strip()):
            return f"[[{linked.id}|{alias or link_alias(linked.title) or linked.id}]]"
        return f"[[{linked.title}{'|' + alias if alias else ''}]]"

    def _image_ref(self, source: Path, target: str) -> str | None:
        target = target.split("#")[0].split("?")[0]
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
            return None  # remote or other-scheme images are not imported
        for c in self._image_candidates(source, target):
            if c.is_file():
                try:
                    name = self.vault.add_image_file(c)
                    self.result.images += 1
                    return name
                except (UnsafeInputError, OSError) as exc:
                    self.result.warn(
                        _("Skipped image {name}: {error}").format(name=c.name, error=exc)
                    )
                    return None
        return None

    def _image_candidates(self, source: Path, target: str) -> list[Path]:
        candidates = []
        try:
            candidates.append(
                resolve_inside(self.root, str((source.parent / target).relative_to(self.root)))
            )
        except (UnsafeInputError, ValueError):
            pass
        found = self.images_by_name.get(Path(target).name.lower())
        if found:
            candidates.append(found)
        return candidates

    def _relink(self, m: re.Match) -> str:
        # [[Note^block]] links to a block of the note: ZettelApp links to the note.
        target = m.group("target").split("^")[0].strip()
        if target.lower().endswith(".md"):
            target = target[:-3]
        name = target.rsplit("/", 1)[-1].strip()
        linked = (self.paths.get(fold(target.strip("/"))) if "/" in target else None) or (
            self.stems.get(fold(name))
        )
        if linked is None:
            return m.group(0)
        prefix = f"{m.group('type')}:: " if m.group("type") else ""
        alias = m.group("alias") or (name if fold(name) != fold(linked.title) else None)
        return prefix + self._wikilink(linked, alias)

    def _embed(self, path: Path, m: re.Match) -> str:
        name = self._image_ref(path, m.group(1))
        return f"![]({'asset:' + name})" if name else m.group(0)

    def _md_image(self, path: Path, m: re.Match) -> str:
        name = self._image_ref(path, m.group(2))
        return f"![{m.group(1)}](asset:{name})" if name else m.group(0)

    def _md_link(self, path: Path, m: re.Match) -> str:
        target = Path(unquote(m.group(2)))
        try:
            linked = self.created.get(str((path.parent / target).resolve()))
        except (OSError, ValueError):
            linked = None
        linked = linked or self.stems.get(fold(target.stem))
        if linked is None:
            return m.group(0)
        text = m.group(1).strip()
        alias = text if text and fold(text) != fold(linked.title) else None
        return self._wikilink(linked, alias)

    def _rewrite(self, path: Path, body: str) -> str:
        body = _EMBED_RE.sub(lambda m: self._embed(path, m), body)
        body = _MD_IMAGE_RE.sub(lambda m: self._md_image(path, m), body)
        body = _NOTE_EMBED_RE.sub("", body)
        body = _MD_LINK_RE.sub(lambda m: self._md_link(path, m), body)
        return WIKILINK_RE.sub(self._relink, body)

    def _fill(self, note: Note, path: Path, meta: dict, body: str) -> None:
        body = self._rewrite(path, body)
        tags = meta.get("tags")
        tags = re.split(r"[,\s]+", tags) if isinstance(tags, str) else _listed(tags)
        tags = [normalize_tag(str(t)) for t in tags if isinstance(t, (str, int))]
        note.body = body.strip() + "\n"  # #tags in the text become tags when the note is saved
        note.tags = [t for t in tags if t][:200]
        url = meta.get("url") or meta.get("source")
        note.url = url if isinstance(url, str) else ""
        image = meta.get("image")
        if isinstance(image, str):
            note.image = self._image_ref(path, image) or ""
        note.mindmap = (
            sanitize_mindmap(meta.get("mindmap")) if isinstance(meta.get("mindmap"), dict) else None
        )
        _save_imported(self.vault, note, meta.get("modified"), meta.get("alarm"))
        self.result.notes += 1
        self.result.links += len(self.vault.links_from(note.id))


# --- Evernote -----------------------------------------------------------------------


def import_enex(vault: Vault, path: Path) -> ImportResult:
    """Import an Evernote export. Pictures come along; other attachments keep their name in
    the text, since a vault stores only pictures."""
    result = ImportResult()
    attachments = 0
    with vault.transaction():
        for raw in read_enex(path):

            def media(md5: str, mime: str, raw=raw) -> str:
                nonlocal attachments
                resource = raw.resources.get(md5)
                if resource is None:
                    return ""
                if mime.startswith("image/"):
                    try:
                        name = vault.add_image(resource.data, resource.name)
                    except UnsafeInputError as exc:
                        result.warn(
                            _("Skipped image {name}: {error}").format(
                                name=resource.name or md5, error=exc
                            )
                        )
                        return ""
                    result.images += 1
                    return f"![](asset:{name})"
                attachments += 1
                return f"*{resource.name or mime}*"

            created = _timestamp(raw.created)
            when = datetime.fromisoformat(created) if created else datetime.now()
            note = vault.create_note(
                title=_clipped(raw.title, MAX_TITLE),
                note_id=vault.new_note_id(when.astimezone()),
                created=created,
            )
            note.body = _clipped(enml_to_markdown(raw.content, media), MAX_BODY) + "\n"
            note.tags = [t for t in (normalize_tag(tag) for tag in raw.tags) if t][:200]
            note.url = raw.url[:2048] if is_openable_url(raw.url) else ""
            vault.save_note(note, touch=False)
            result.notes += 1
    if attachments:
        result.warn(
            n_(
                "{n} attachment that isn't a picture was not imported; its name stays in the text.",
                "{n} attachments that aren't pictures were not imported; their names "
                "stay in the text.",
                attachments,
            ).format(n=attachments)
        )
    return result
