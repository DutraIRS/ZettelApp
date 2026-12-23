"""Read Evernote exports (.enex): each note's title, text, tags, dates, source and pictures.

An .enex file is XML; each note's text is itself a small HTML document (ENML) that refers to its
pictures and attachments by the MD5 of their data. The file is read note by note, so a large
export never has to fit in memory, and it is untrusted like any import: entity declarations are
refused outright, and pictures are verified by content when they are stored.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from zettelapp.core.security import UnsafeInputError, is_openable_url
from zettelapp.i18n import _

MAX_NOTES = 20_000


@dataclass
class Resource:
    data: bytes
    mime: str
    name: str


@dataclass
class EnexNote:
    title: str
    content: str  # ENML
    created: str | None
    updated: str | None
    tags: list[str] = field(default_factory=list)
    url: str = ""
    resources: dict[str, Resource] = field(default_factory=dict)  # MD5 hex -> resource


def _text(element: ET.Element, tag: str) -> str:
    found = element.find(tag)
    return (found.text or "").strip() if found is not None else ""


def _timestamp(value: str) -> str | None:
    """Evernote writes times as 20240131T120000Z."""
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z", value)
    return f"{m[1]}-{m[2]}-{m[3]}T{m[4]}:{m[5]}:{m[6]}+00:00" if m else None


def read_enex(path: Path) -> Iterator[EnexNote]:
    with path.open("rb") as head:
        if b"<!ENTITY" in head.read(64 * 1024):
            raise UnsafeInputError(
                _("This file declares XML entities, which an Evernote export never does.")
            )
    count = 0
    try:
        for _event, element in ET.iterparse(path, events=("end",)):
            if element.tag != "note":
                continue
            count += 1
            if count > MAX_NOTES:
                raise UnsafeInputError(_("The file contains too many notes."))
            resources = {}
            for res in element.findall("resource"):
                data_el = res.find("data")
                try:
                    data = (
                        base64.b64decode(data_el.text or "", validate=False)
                        if data_el is not None
                        else b""
                    )
                except (binascii.Error, ValueError):
                    continue
                attrs = res.find("resource-attributes")
                name = _text(attrs, "file-name") if attrs is not None else ""
                resources[hashlib.md5(data).hexdigest()] = Resource(data, _text(res, "mime"), name)
            attributes = element.find("note-attributes")
            yield EnexNote(
                title=_text(element, "title"),
                content=element.findtext("content") or "",
                created=_timestamp(_text(element, "created")),
                updated=_timestamp(_text(element, "updated")),
                tags=[t.text.strip() for t in element.findall("tag") if t.text and t.text.strip()],
                url=_text(attributes, "source-url") if attributes is not None else "",
                resources=resources,
            )
            element.clear()  # the note is done: free it, pictures included
    except ET.ParseError as exc:
        raise UnsafeInputError(
            _("This is not a readable Evernote export: {error}").format(error=exc)
        ) from exc


# Inline marks, the same Markdown on both sides of the text.
_MARKS = {"b": "**", "strong": "**", "i": "*", "em": "*", "s": "~~", "strike": "~~", "del": "~~"}
_HEADING = re.compile(r"h[1-6]")
MAX_LIST_DEPTH = 30  # deeper lists are indented no further: no one writes them, a trap does


class MarkdownWriter(HTMLParser):
    """Note HTML (Evernote's ENML, Anki's fields) to Markdown: the structure people write in
    notes, not every detail of layout."""

    def __init__(self, media):
        super().__init__(convert_charrefs=True)
        self.media = media  # MD5 hex, MIME type -> Markdown for that picture or attachment
        self.out: list[str] = []
        self.lists: list[list] = []  # [kind, next number]
        self.links: list[tuple[str | None, int]] = []  # safe href, where its text starts
        self.pre = 0
        self.skip = 0  # inside <en-crypt>, <script> or <style>
        self.item = -1  # where the text of the list item just started, until it has some
        self.divs: list[bool] = []  # for each open <div>, whether it is a code block
        self.tables: list[list[list[str]]] = []  # rows of cells, for each open table
        self.cell = -1  # where the open cell's text starts

    def _newline(self, blank: bool = False) -> None:
        wanted = 2 if blank else 1
        tail, empty = 0, True
        for piece in reversed(self.out):  # only as far back as the last text
            rest = piece.rstrip("\n")
            tail += len(piece) - len(rest)
            empty = empty and not piece
            if rest or tail >= wanted:
                break
        if not empty and tail < wanted:
            self.out.append("\n" * (wanted - tail))

    def handle_starttag(self, tag: str, attrs) -> None:
        a = dict(attrs)
        if self._skipping(tag, opening=True):
            return
        # Evernote 10 wraps each list item's text in a <div> (or <p>): it is not a new line.
        item_start = self.item >= 0 and not any(s.strip() for s in self.out[self.item :])
        if not item_start:
            self.item = -1
        if tag == "div" and self._open_div(a):
            return
        self._break_before(tag, item_start)
        if tag in _MARKS:
            self.out.append(_MARKS[tag])
        elif _HEADING.fullmatch(tag):
            self.out.append("#" * int(tag[1]) + " ")
        elif not self._open_code(tag):
            self._open_block(tag, a, item_start)

    def _open_code(self, tag: str) -> bool:
        """Open inline code, a <pre>, a quote or a rule; True if *tag* was one of them."""
        if tag == "code":
            if not self.pre:
                self.out.append("`")
        elif tag == "pre":
            self.pre += 1
            self.out.append("```\n")
        elif tag == "blockquote":
            self.out.append("> ")
        elif tag == "hr":
            self._newline(blank=True)
            self.out.append("---")
            self._newline(blank=True)
        else:
            return False
        return True

    def _skipping(self, tag: str, opening: bool) -> bool:
        """Count <en-crypt>, <script> and <style> in and out; True while inside one (or at it),
        where nothing is written but the placeholder for encrypted text."""
        if tag in ("en-crypt", "script", "style"):
            if not opening:
                self.skip = max(0, self.skip - 1)
                return True
            self.skip += 1
            if tag == "en-crypt":
                self.out.append(_("[encrypted text]"))
            return True
        return bool(self.skip)

    def _open_div(self, a: dict) -> bool:
        """Note an opening <div>; True if it starts a code block, whose fence it writes."""
        code = "--en-codeblock:true" in (a.get("style") or "").replace(" ", "")
        self.divs.append(code)
        if code:
            self._newline(blank=True)
            self.out.append("```\n")
            self.pre += 1
        return code

    def _break_before(self, tag: str, item_start: bool) -> None:
        """The line break, or blank line, that a block element starts with."""
        if item_start and tag in ("div", "p", "br"):
            return
        if tag in ("p", "blockquote", "table", "ul", "ol", "pre") or _HEADING.fullmatch(tag):
            self._newline(blank=not self.lists)
        elif tag in ("div", "br", "tr"):
            self._newline()

    def _open_block(self, tag: str, a: dict, item_start: bool) -> None:
        """What the other opening tags write, or start collecting."""
        if tag in ("ul", "ol"):
            self.lists.append([tag, 1])
        elif tag == "li":
            self._open_item()
        elif tag in ("table", "tr", "td", "th"):
            self._open_table_part(tag)
        elif tag == "a":
            href = a.get("href") or ""
            self.links.append((href if is_openable_url(href) else None, len(self.out)))
            self.out.append("[")
        elif tag == "en-todo":
            self._checkbox(a, item_start)
        elif tag == "en-media":
            self.out.append(self.media(a.get("hash", ""), a.get("type", "")))

    def _open_item(self) -> None:
        """A list item's bullet or number, indented by how deep the list is."""
        self._newline()
        kind = self.lists[-1] if self.lists else ["ul", 1]
        indent = "  " * min(max(0, len(self.lists) - 1), MAX_LIST_DEPTH)
        if kind[0] == "ol":
            self.out.append(f"{indent}{kind[1]}. ")
            kind[1] += 1
        else:
            self.out.append(f"{indent}- ")
        self.item = len(self.out)

    def _open_table_part(self, tag: str) -> None:
        """Start collecting a table, a row or a cell (rows and cells only inside a table)."""
        if tag == "table":
            self.tables.append([])
        elif tag == "tr" and self.tables:
            self.tables[-1].append([])
        elif tag in ("td", "th") and self.tables:
            self.cell = len(self.out)

    def _checkbox(self, a: dict, item_start: bool) -> None:
        box = "- [x] " if a.get("checked") == "true" else "- [ ] "
        if item_start:  # a checklist item: the box takes the bullet's place
            marker = self.out[self.item - 1]
            self.out[self.item - 1] = marker[: len(marker) - len(marker.lstrip())] + box
        else:
            self._newline()
            self.out.append(box)

    def handle_endtag(self, tag: str) -> None:
        if self._skipping(tag, opening=False):
            return
        if tag in _MARKS:
            self.out.append(_MARKS[tag])
        elif tag == "code" and not self.pre:
            self.out.append("`")
        elif tag == "pre":
            self._close_fence()
        elif tag == "a" and self.links:
            self._close_link()
        elif tag in ("p", "blockquote") or _HEADING.fullmatch(tag):
            self._newline(blank=not self.lists)  # inside a list, the next item follows
        else:
            self._close_block(tag)

    def _close_block(self, tag: str) -> None:
        """The end of a list, an item, a <div>, a cell or a table."""
        if tag in ("ul", "ol"):
            if self.lists:
                self.lists.pop()
            self._newline(blank=not self.lists)
            self.item = -1
        elif tag == "li":
            self.item = -1
        elif tag == "div" and self.divs:
            if self.divs.pop():  # the end of a code block
                self._close_fence()
        elif tag in ("td", "th") and self.tables and self.tables[-1] and self.cell >= 0:
            self._close_cell()
        elif tag == "table" and self.tables:
            self._table(self.tables.pop())

    def _close_fence(self) -> None:
        """The end of a <pre> or a code block."""
        self.pre = max(0, self.pre - 1)
        self._newline()
        self.out.append("```")
        self._newline(blank=True)

    def _close_link(self) -> None:
        href, start = self.links.pop()
        text = "".join(self.out[start + 1 :]).strip()
        if href and text:
            self.out.append(f"]({href})")
        elif text:  # an address ZettelApp won't open: keep the text alone
            self.out[start] = ""
        else:  # no text: show the address itself, if it is safe
            self.out[start] = href or ""

    def _close_cell(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self.out[self.cell :])).strip()
        del self.out[self.cell :]
        self.tables[-1][-1].append(text.replace("|", "\\|"))
        self.cell = -1

    def _table(self, rows: list[list[str]]) -> None:
        """A Markdown table: the first row as its header, every row as wide as the widest."""
        rows = [row for row in rows if row]
        if not rows:
            return
        width = max(len(row) for row in rows)
        rows = [row + [""] * (width - len(row)) for row in rows]
        self._newline(blank=True)
        lines = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * width]
        lines += ["| " + " | ".join(row) + " |" for row in rows[1:]]
        self.out.append("\n".join(lines))
        self._newline(blank=True)

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        self.out.append(data if self.pre else re.sub(r"\s+", " ", data))

    def markdown(self) -> str:
        text = "".join(self.out)
        lines = [line.rstrip() for line in text.splitlines()]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def enml_to_markdown(enml: str, media) -> str:
    """Markdown for a note's ENML. *media(hash, mime)* gives the text for each picture or
    attachment it refers to."""
    writer = MarkdownWriter(media)
    writer.feed(re.sub(r"<\?xml[^<>]*\?>|<!DOCTYPE[^<>]*>", "", enml))
    writer.close()
    return writer.markdown()
