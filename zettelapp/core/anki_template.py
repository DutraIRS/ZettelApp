"""Anki's card templates, rendered the way Anki renders them: each card's question and answer,
as HTML, from its note's fields.

A template is HTML with replacements: {{Field}}, {{FrontSide}} on the answer side, sections
shown only when a field has text ({{#Field}}…{{/Field}}) or only when it hasn't
({{^Field}}…{{/Field}}), and filters before a field's name ({{text:Field}},
{{cloze:Text}}, {{type:Back}}, {{hint:Extra}}, {{furigana:Reading}}…), applied from the one
nearest the name outwards. What only works inside Anki (typing the answer, speech) leaves the
text it would show, or nothing.
"""

from __future__ import annotations

import html
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from zettelapp.core.anki_package import NoteType, Template
from zettelapp.core.textutil import Cloze, find_clozes, replace_clozes

_TAG_RE = re.compile(r"\{\{((?:(?!\{\{).)*?)\}\}", re.S)
# Anki puts the question above the answer, then this rule: the answer proper starts after it.
_ANSWER_RULE_RE = re.compile(r"<hr\b[^<>]*\bid\s*=\s*['\"]?answer\b[^<>]*>", re.I)
# A field Anki counts as empty: nothing but spaces, line breaks and empty <div>s.
_EMPTY_RE = re.compile(r"(?:\s|&nbsp;|</?(?:br|div)\s*/?>)*", re.I)
# Furigana: 漢字[かんじ], from the start of a word.
_RUBY_RE = re.compile(r" ?(?<![^ >\[\]])([^ >\[\]]+)\[([^\[\]]+)\]")
_OCCLUSION = "::image-occlusion:"


@dataclass(frozen=True)
class Card:
    question: str  # HTML
    answer: str  # HTML, without the question Anki repeats above it


@dataclass(frozen=True)
class _Context:
    values: dict[str, str]
    cloze: int | None  # the card's cloze number, in a cloze note type
    answer: bool  # rendering the answer side


def render_card(
    note_type: NoteType, fields: list[str], ord: int, tags: Iterable[str] = (), deck: str = ""
) -> Card | None:
    """The card number *ord* of a note (a template's number, or the cloze number less one),
    or None for one there is no template for, or an image occlusion, which only Anki draws."""
    if note_type.cloze:
        if not note_type.templates or any(_OCCLUSION in f for f in fields):
            return None
        template, cloze = note_type.templates[0], ord + 1
    elif 0 <= ord < len(note_type.templates):
        template, cloze = note_type.templates[ord], None
    else:
        return None
    values = _values(note_type, fields, template, tags, deck)
    question = render(template.front, _Context(values, cloze, False))
    answer = render(template.back, _Context({**values, "FrontSide": question}, cloze, True))
    return Card(question, answer_part(answer, question))


def fields_shown(template: str, fields: list[str]) -> list[str]:
    """The note's fields a template shows ({{Field}}, {{filter:Field}}), in template order:
    to name a card by what it asks (Front → Back)."""
    shown = []
    for tag in _TAG_RE.findall(template):
        name = tag.strip()
        if name[:1] in "#^/!":
            continue
        name = name.rsplit(":", 1)[-1].strip()
        if name in fields and name not in shown:
            shown.append(name)
    return shown


def _values(
    note_type: NoteType, fields: list[str], template: Template, tags: Iterable[str], deck: str
) -> dict[str, str]:
    values = dict(zip(note_type.fields, fields, strict=False))
    for name in note_type.fields[len(fields) :]:
        values[name] = ""
    values.update(
        Tags=" ".join(tags),
        Type=note_type.name,
        Deck=deck,
        Subdeck=deck.rsplit("::", 1)[-1],
        Card=template.name,
        CardFlag="",
    )
    return values


def answer_part(answer: str, question: str) -> str:
    """The answer without the question shown above it."""
    rule = _ANSWER_RULE_RE.search(answer)
    if rule:
        return answer[rule.end() :]
    if question and answer.startswith(question):
        return answer[len(question) :]
    return answer


def is_empty(value: str) -> bool:
    return _EMPTY_RE.fullmatch(value or "") is not None


def plain_text(value: str) -> str:
    """The text of some HTML, on one line."""
    value = re.sub(r"<br\s*/?>|</(?:div|p|li|tr|h\d)>", " ", value or "", flags=re.I)
    value = re.sub(r"<[^<>]*>", "", value)
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


# --- the template language --------------------------------------------------------------


def render(template: str, context: _Context) -> str:
    return _render(_parse(template), context)


def _parse(template: str) -> list:
    """Text, ("field", spec) and ("section", name, inverted, children) nodes."""
    root: list = []
    stack: list[tuple[str, list]] = [("", root)]
    pos = 0
    for m in _TAG_RE.finditer(template):
        stack[-1][1].append(template[pos : m.start()])
        pos = m.end()
        _parse_tag(m.group(1).strip(), stack)
    stack[-1][1].append(template[pos:])
    return root


def _parse_tag(tag: str, stack: list[tuple[str, list]]) -> None:
    if tag[:1] in ("#", "^"):
        name, children = tag[1:].strip(), []
        stack[-1][1].append(("section", name, tag[0] == "^", children))
        stack.append((name, children))
    elif tag[:1] == "/":
        if len(stack) > 1 and stack[-1][0] == tag[1:].strip():
            stack.pop()
    elif tag:
        stack[-1][1].append(("field", tag))


def _render(nodes: list, context: _Context) -> str:
    out = []
    for node in nodes:
        if isinstance(node, str):
            out.append(node)
        elif node[0] == "field":
            out.append(_replacement(node[1], context))
        elif is_empty(context.values.get(node[1], "")) == node[2]:  # shown, or inverted
            out.append(_render(node[3], context))
    return "".join(out)


def _replacement(spec: str, context: _Context) -> str:
    *filters, name = (part.strip() for part in spec.split(":"))
    value = context.values.get(name)
    if value is None:
        return ""  # a field the note type lacks: Anki shows an error there
    if "type" in filters:  # a box to type the answer in; the answer side shows the answer
        if not context.answer:
            return ""
        return _cloze_only(value, context) if "cloze" in filters else plain_text(value)
    for filter_name in reversed(filters):
        value = _filter(filter_name, value, context)
    return value


def _filter(name: str, value: str, context: _Context) -> str:
    if name.startswith("tts"):  # read aloud by Anki, not shown
        return ""
    apply = _FILTERS.get(name)
    return apply(value, context) if apply else value


def _cloze(value: str, context: _Context) -> str:
    """The card's own deletion blanked (with its hint) on the question, in bold on the
    answer; the note's other deletions read as plain text."""
    if context.cloze is None:
        return value

    def deletion(cloze: Cloze) -> str:
        if cloze.number != context.cloze:
            return cloze.text
        if context.answer:
            return f"<b>{cloze.text}</b>"
        return f"<b>[{cloze.hint or '…'}]</b>"

    return replace_clozes(value, deletion)


def _cloze_only(value: str, context: _Context) -> str:
    return ", ".join(
        plain_text(cloze.text)
        for cloze in find_clozes(value)
        if context.cloze is None or cloze.number == context.cloze
    )


_FILTERS: dict[str, Callable[[str, _Context], str]] = {
    "text": lambda value, _context: plain_text(value),
    "cloze": _cloze,
    "cloze-only": _cloze_only,
    "hint": lambda value, _context: value,
    "furigana": lambda value, _context: _RUBY_RE.sub(r"\1(\2)", value),
    "kanji": lambda value, _context: _RUBY_RE.sub(r"\1", value),
    "kana": lambda value, _context: _RUBY_RE.sub(r"\2", value),
}
