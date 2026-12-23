"""Markdown rendering shared by the preview, the HTML export and Anki cards.

Safety model: raw HTML in notes is never rendered (it is shown as text), link
targets are limited to notes, http(s)/mailto URLs, Zotero items and (in the app
only) files on a local drive, and images may only come from the vault's own
assets folder, so viewing a note never loads anything from the network or from
elsewhere on disk.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable
from urllib.parse import quote, unquote
from xml.etree import ElementTree as ET

from markdown_it import MarkdownIt
from markdown_it.token import Token

from zettelapp.core.models import LinkType, link_type_tokens, mindmap_nodes
from zettelapp.core.security import (
    file_url,
    is_safe_web_url,
    is_valid_asset_name,
    is_valid_note_id,
    is_zotero_url,
    local_file_path,
)
from zettelapp.core.sourcemap import anchor_name
from zettelapp.core.textutil import (
    MATH_RE,
    WIKILINK_RE,
    find_tasks,
    replace_clozes,
    slugify_type,
)

NOTE_SCHEME = "zettel:"
NEW_NOTE_SCHEME = "zettel-new:"
ASSET_SCHEME = "asset:"
TASK_SCHEME = "zettel-task:"
MATH_SCHEME = "math:"
MATH_DISPLAY_SCHEME = "math-display:"
CHECKED_BOX, UNCHECKED_BOX = "\u2611", "\u2610"

_CODE_SPLIT = re.compile(r"(```[\s\S]*?(?:```|$)|`[^`\n]*`)")
_MD_ESCAPE = re.compile(r"([\\`*_\[\]<>()#!|])")
_QA_PREFIX = re.compile(r"^([^\S\n]*)(Q|A|Question|Answer)\s*:", re.I | re.M)
# The source-line anchors (render(..., source_lines=True)) may sit around a picture alone.
_ANCHORS = r'((?:\s*<a name="zl-\d+"></a>)*)'
_DISPLAY_ALONE = re.compile(
    rf'<p>{_ANCHORS}\s*<span class="math-display">(<img [^>]*>)</span>{_ANCHORS}\s*</p>'
)
_DISPLAY_SPAN = re.compile(r'<span class="math-display">(<img [^>]*>)</span>')
_PICTURE_ALONE = re.compile(rf"<p>{_ANCHORS}\s*(<img [^>]*>){_ANCHORS}\s*</p>")


def _escape_md(text: str) -> str:
    return _MD_ESCAPE.sub(r"\\\1", text)


class NoteRenderer:
    """Render note Markdown to an HTML fragment.

    *resolve* maps a wiki-link target (title or id) to a note id. *note_href*
    and *asset_href* produce the final URLs, which lets the same renderer serve
    the in-app preview (zettel:/asset: URLs) and exported web pages. Links to local
    files are only made clickable with *allow_file_links* (the app's own preview);
    exports and Anki cards show them as plain text. Checklist boxes only become clickable
    (*task_links*) in the app's preview, and LaTeX formulas become pictures only where
    *math_href* turns a formula into an image address, or *math_markup* writes it as markup
    (MathML) for a page that lays it out itself; elsewhere the formula stays as text.
    """

    def __init__(
        self,
        resolve: Callable[[str], str | None],
        title_of: Callable[[str], str] = lambda note_id: note_id,
        note_href: Callable[[str], str | None] = lambda note_id: NOTE_SCHEME + note_id,
        asset_href: Callable[[str], str | None] = lambda name: ASSET_SCHEME + name,
        link_types: dict[str, LinkType] | None = None,
        allow_new_note_links: bool = True,
        keep_cloze: bool = False,
        allow_file_links: bool = False,
        task_links: bool = False,
        math_href: Callable[[str, bool], str | None] | None = None,
        math_markup: Callable[[str, bool], str | None] | None = None,
    ):
        self.resolve = resolve
        self.keep_cloze = keep_cloze
        self.title_of = title_of
        self.note_href = note_href
        self.asset_href = asset_href
        self.link_types = link_types or {}
        self._tokens = link_type_tokens(self.link_types.values())
        self.allow_new_note_links = allow_new_note_links
        self.allow_file_links = allow_file_links
        self.task_links = task_links
        self.math_href = math_href
        self.math_markup = math_markup
        self.md = MarkdownIt("commonmark", {"html": False, "breaks": True, "typographer": False})
        self.md.enable(["table", "strikethrough"])
        # Read the text the way the editor shows it: a line of --- is always a rule (not an
        # underline turning the line above into a heading), and indented lines are ordinary
        # text (code is fenced with ```). Otherwise the same --- did different things.
        self.md.disable(["lheading", "code"])
        # markdown-it drops file: links outright; let them through to _target_href,
        # which decides what every link may point to.
        validate = self.md.validateLink
        self.md.validateLink = lambda url: url[:5].lower() == "file:" or validate(url)
        # markdown-it binds rule functions to its renderer, so pass plain functions.
        self.md.add_render_rule("link_open", lambda r, *args: self._render_link_open(r, *args))
        self.md.add_render_rule("image", lambda r, *args: self._render_image(r, *args))
        self._fence = self.md.renderer.rules["fence"]
        self.md.add_render_rule("fence", lambda r, *args: self._render_fence(r, *args))

    # --- pre-processing -----------------------------------------------------

    def _wikilink(self, m: re.Match) -> str:
        target = m.group("target").strip()
        note_id = self.resolve(target)
        text = m.group("alias") or (self.title_of(note_id) if note_id else target) or target
        prefix = ""
        if m.group("type"):
            type_id, reverse = self._tokens.get(slugify_type(m.group("type")), ("", False))
            lt = self.link_types.get(type_id)
            name = (lt.inverse_label if reverse else lt.label) if lt else m.group("type")
            prefix = f"*{_escape_md(name)}:* "
        if note_id:
            return f"{prefix}[{_escape_md(text)}]({NOTE_SCHEME}{note_id})"
        if self.allow_new_note_links:
            return f"{prefix}[{_escape_md(text)}]({NEW_NOTE_SCHEME}{quote(target, safe='')})"
        return prefix + _escape_md(text)

    def _tasks(self, text: str) -> str:
        """Turn "- [ ] item" boxes into ballot boxes, clickable in the app's preview."""
        tasks = find_tasks(text)
        if not tasks:
            return text
        out, last = [], 0
        for index, (start, end, checked) in enumerate(tasks):
            box = CHECKED_BOX if checked else UNCHECKED_BOX
            out += [text[last:start], f"[{box}]({TASK_SCHEME}{index})" if self.task_links else box]
            last = end
        return "".join(out) + text[last:]

    def _math(self, m: re.Match) -> str:
        display = m.group("display") is not None
        latex = (m.group("display") if display else m.group("inline")).strip()
        if not latex:
            return m.group(0)
        if self.math_href is None and self.math_markup is None:
            # shown as the source, which MathJax or LaTeX readers know
            return "`" + m.group(0).replace("`", "'") + "`"
        scheme = MATH_DISPLAY_SCHEME if display else MATH_SCHEME
        # The alt text is never shown: it keeps the formula's line breaks, so every later
        # line keeps its number (the preview maps lines between the text and itself).
        alt = "math" + "\nmath" * m.group(0).count("\n")
        return f"![{alt}]({scheme}{quote(latex, safe='')})"

    def _prepare(self, text: str) -> str:
        parts = _CODE_SPLIT.split(self._tasks(text or ""))
        for i in range(0, len(parts), 2):  # even indexes are outside code
            segment = MATH_RE.sub(self._math, parts[i])
            segment = WIKILINK_RE.sub(self._wikilink, segment)
            if not self.keep_cloze:
                segment = replace_clozes(segment, lambda cloze: f"**{cloze.text}**")
            parts[i] = _QA_PREFIX.sub(lambda m: f"{m.group(1)}**{m.group(2)}:**", segment)
        return "".join(parts)

    # --- render rules ---------------------------------------------------------

    def _target_href(self, href: str) -> str | None:
        if href.startswith(TASK_SCHEME):
            return href if self.task_links and href[len(TASK_SCHEME) :].isdigit() else None
        if href.startswith(NOTE_SCHEME):
            note_id = href[len(NOTE_SCHEME) :]
            return self.note_href(note_id) if is_valid_note_id(note_id) else None
        if href.startswith(NEW_NOTE_SCHEME):
            return href if self.allow_new_note_links else None
        if is_safe_web_url(href) or is_zotero_url(href):
            return href
        # markdown-it percent-encodes link destinations, so decode first: a literal
        # "%20" in a file name arrives as "%2520" and stays correct either way.
        path = local_file_path(unquote(href)) or local_file_path(
            href
        )  # file:/// or C:\… or /home/…
        return file_url(path) if path and self.allow_file_links else None

    def _render_link_open(self, renderer, tokens, idx, options, env):
        token = tokens[idx]
        href = self._target_href(token.attrGet("href") or "")
        token.attrs = {}
        if href is None:
            token.attrSet("href", "#")
            token.attrSet("class", "broken")
        else:
            token.attrSet("href", href)
            if is_safe_web_url(href):
                token.attrSet("class", "external")
                token.attrSet("rel", "noopener noreferrer")
            elif is_zotero_url(href):
                token.attrSet("class", "zotero")
            elif href.startswith("file:"):
                token.attrSet("class", "file")
            elif href.startswith(NEW_NOTE_SCHEME):
                token.attrSet("class", "new-note")
            elif href.startswith(TASK_SCHEME):
                token.attrSet("class", "task")
            else:
                token.attrSet("class", "internal")
        return renderer.renderToken(tokens, idx, options, env)

    def _render_image(self, renderer, tokens, idx, options, env):
        token = tokens[idx]
        alt = renderer.renderInlineAsText(token.children or [], options, env)
        src = token.attrGet("src") or ""
        if src.startswith((MATH_SCHEME, MATH_DISPLAY_SCHEME)):
            return self._render_math(src)
        name = src[len(ASSET_SCHEME) :] if src.startswith(ASSET_SCHEME) else ""
        url = self.asset_href(name) if is_valid_asset_name(name) else None
        if url is None:
            return f'<span class="missing-image">[{html.escape(alt or "image")}]</span>'
        return f'<img src="{html.escape(url, quote=True)}" alt="{html.escape(alt, quote=True)}">'

    def _render_fence(self, renderer, tokens, idx, options, env):
        out = self._fence(tokens, idx, options, env)
        first = (tokens[idx].meta or {}).get("source_line")
        if first is None:
            return out
        start = out.index(">", out.index("<code")) + 1
        end = out.rindex("</code>")
        lines = out[start:end].split("\n")
        marked = [
            f'<a name="{anchor_name(first + i)}"></a>{line}' if line else line
            for i, line in enumerate(lines)
        ]
        return out[:start] + "\n".join(marked) + out[end:]

    def _render_math(self, src: str) -> str:
        display = src.startswith(MATH_DISPLAY_SCHEME)
        latex = unquote(src[len(MATH_DISPLAY_SCHEME if display else MATH_SCHEME) :])
        markup = self.math_markup(latex, display) if self.math_markup else None
        if markup is not None:
            return markup
        url = self.math_href(latex, display) if self.math_href else None
        if url is None:
            return f"<code>{html.escape(latex)}</code>"
        image = (
            f'<img src="{html.escape(url, quote=True)}" alt="{html.escape(latex, quote=True)}" '
            'style="vertical-align: middle;">'
        )
        return f'<span class="math-display">{image}</span>' if display else image

    def set_line_breaks(self, on: bool) -> None:
        """Whether a single line break starts a new line (ZettelApp's way, as the editor shows
        it) or lines join into one paragraph until a blank line (standard Markdown)."""
        self.md.options["breaks"] = on

    def render(self, text: str, source_lines: bool = False) -> str:
        """The note as HTML. With *source_lines*, an invisible anchor (``<a name="zl-N">``)
        marks where each source line N starts to show (core.sourcemap), for the preview."""
        tokens = self.md.parse(self._prepare(text))
        if source_lines:
            _mark_source_lines(tokens)
        out = self.md.renderer.render(tokens, self.md.options, {})
        # A formula alone in its paragraph is centred; one inside a sentence stays inline.
        out = _DISPLAY_ALONE.sub(r'<p align="center" class="picture">\1\2\3</p>', out)
        # A picture alone in its paragraph is not a line of text: no line spacing under it.
        out = _PICTURE_ALONE.sub(r'<p class="picture">\1\2\3</p>', out)
        return _DISPLAY_SPAN.sub(r"\1", out)


def _line_anchor(line: int) -> Token:
    token = Token("html_inline", "", 0)
    token.content = f'<a name="{anchor_name(line)}"></a>'
    return token


def _mark_source_lines(tokens: list[Token]) -> None:
    """Put a source-line anchor before each line of text (and each line of fenced code)."""
    for token in tokens:
        if token.type == "fence" and token.map:
            token.meta = {**(token.meta or {}), "source_line": token.map[0] + 1}
        if token.type != "inline" or not token.map:
            continue
        line = token.map[0]
        children = [_line_anchor(line)]
        for child in token.children or []:
            children.append(child)
            if child.type in ("softbreak", "hardbreak"):
                line += 1
                children.append(_line_anchor(line))
            elif child.type == "image" and "\n" in child.content:  # a formula over lines
                line += child.content.count("\n")
                children.append(_line_anchor(line))
        token.children = children


def new_note_title(href: str) -> str | None:
    if not href.startswith(NEW_NOTE_SCHEME):
        return None
    return unquote(href[len(NEW_NOTE_SCHEME) :])[:200] or None


# --- mind maps ------------------------------------------------------------


def mindmap_to_markdown(root: dict) -> str:
    lines = []
    for node, depth in mindmap_nodes(root):
        text = node.get("text") or "…"
        if node.get("note"):
            text = f"[[{node['note']}|{text}]]"
        lines.append("  " * depth + "- " + text)
    return "\n".join(lines)


def mindmap_to_html(root: dict, note_href: Callable[[str], str | None] = lambda _: None) -> str:
    def render(node: dict) -> str:
        text = html.escape(node.get("text") or "…")
        href = note_href(node["note"]) if node.get("note") else None
        label = f'<a href="{html.escape(href, quote=True)}">{text}</a>' if href else text
        children = "".join(render(c) for c in node.get("children", []))
        return f"<li>{label}" + (f"<ul>{children}</ul>" if children else "") + "</li>"

    return f'<ul class="mindmap">{render(root)}</ul>'


def mindmap_to_freemind(root: dict) -> str:
    """FreeMind 1.0 (.mm) XML, readable by FreeMind, Freeplane, XMind and others."""

    def build(parent: ET.Element, node: dict) -> None:
        el = ET.SubElement(
            parent, "node", TEXT=node.get("text") or "", ID="ID_" + node.get("id", "x")
        )
        for child in node.get("children", []):
            build(el, child)

    doc = ET.Element("map", version="1.0.1")
    build(doc, root)
    return ET.tostring(doc, encoding="unicode")
