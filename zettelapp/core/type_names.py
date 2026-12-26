"""Link types as they are written in a note's text, name::[[Title]]: the menu a \\ opens to
pick one, and the names that no type has. Used by the desktop and the Android editors."""

from __future__ import annotations

import re
from collections.abc import Iterable
from difflib import get_close_matches
from typing import NamedTuple

from zettelapp.core.models import LinkType, reverse_token
from zettelapp.core.textutil import code_spans, find_wikilinks, picker_key, slugify_type

# A \ at the start of a line or after a space: \* and C:\folder are something else.
_MENU_RE = re.compile(r"(?:^|(?<=\s))\\([^\W\d][\w-]*(?: [\w-]*){0,4})?$")
_NAME_RE = re.compile(r"[A-Za-z][\w-]{0,30}")  # what a [[link]] can have before its ::
_FENCE_RE = re.compile(r"^[ \t]*```", re.M)
_LINK_AHEAD_RE = re.compile(r"[ \t]*\[\[")


class TypeChoice(NamedTuple):
    name: str  # what goes before ::
    label: str  # how the link reads
    type: LinkType


class UnknownType(NamedTuple):
    name: str  # as written
    start: int  # where it is in the text
    end: int
    target: str  # what the link leads to


def type_choices(types: Iterable[LinkType]) -> list[TypeChoice]:
    """Every type the text can name, a directed one from both ends (Part of, Contains)."""
    types = list(types)
    choices = []
    for lt in types:
        names = [(lt.id, lt.label)]
        if lt.directed:
            names.append((reverse_token(lt, types), lt.inverse_label))
        choices += [TypeChoice(n, label, lt) for n, label in names if n and _NAME_RE.fullmatch(n)]
    return choices


def menu_text(before: str) -> str | None:
    """What was typed after the \\ that opens the menu, given the text *before* the caret;
    None where there is no menu: anywhere else, in code and in formulas."""
    line = before[before.rfind("\n") + 1 :]
    m = _MENU_RE.search(line)
    if m is None or line.count("`") % 2 or line.count("$") % 2:
        return None
    if in_code_block(before) or before.count("$$") % 2:
        return None
    return m.group(1) or ""


def link_tail(after: str) -> str:
    """What goes after the name chosen in the menu, given the rest of the line *after* the
    caret: the start of a link, unless one is already there to take the type."""
    return "::" if _LINK_AHEAD_RE.match(after) else "::[["


def in_code_block(before: str) -> bool:
    """Whether the text *before* the caret leaves a ``` block open."""
    return len(_FENCE_RE.findall(before)) % 2 == 1


def _key(typed: str) -> str:
    return picker_key(typed.replace("_", " ").replace("-", " "))


def _texts(choice: TypeChoice) -> tuple[str, str]:
    """What a choice is found by: its label and its name, as _key() has what is typed."""
    return picker_key(choice.label), choice.name.replace("_", " ")


def matching_types(choices: Iterable[TypeChoice], typed: str) -> list[TypeChoice]:
    """The choices *typed* may mean: those that start with it first, then those that have it."""
    key = _key(typed)
    starting, having = [], []
    for choice in choices:
        texts = _texts(choice)
        if any(t.startswith(key) for t in texts):
            starting.append(choice)
        elif any(key in t for t in texts):
            having.append(choice)
    return starting + having


def begins(choice: TypeChoice, typed: str) -> bool:
    """Whether something was typed and *choice* starts with it: then Enter may take it."""
    key = _key(typed)
    return bool(key) and any(t.startswith(key) for t in _texts(choice))


def creatable(typed: str) -> bool:
    """Whether *typed*, which no type has, can be the name of a new one: two letters or more
    that make a name a [[link]] can have before its ::."""
    return len(typed.strip()) > 1 and _NAME_RE.fullmatch(slugify_type(typed)) is not None


def label_of(name: str) -> str:
    """The label a type written as *name* starts with: equivalent_to is "Equivalent to"."""
    words = name.replace("_", " ").replace("-", " ").strip()
    return words[:1].upper() + words[1:]


def unknown_types(text: str, known: Iterable[str]) -> list[UnknownType]:
    """The [[links]] of *text* written with a name that isn't in *known* (link_type_tokens)."""
    if "::" not in text:
        return []
    found = []
    for wl in find_wikilinks(text):
        if wl.link_type is not None and wl.link_type not in known:
            name = text[wl.start : text.index("::", wl.start)]
            found.append(UnknownType(name, wl.start, wl.start + len(name), wl.target))
    return found


def unknown_in_line(line: str, known: Iterable[str]) -> list[UnknownType]:
    """unknown_types() of a line outside a code block, without those in `code`."""
    found = unknown_types(line, known)
    spans = code_spans(line) if found else []
    return [u for u in found if not any(start <= u.start < end for start, end in spans)]


def unknown_at(line: str, col: int, known: Iterable[str]) -> UnknownType | None:
    """The one of unknown_in_line() that column *col* is on."""
    return next((u for u in unknown_in_line(line, known) if u.start <= col <= u.end), None)


def closest_type(name: str, types: Iterable[LinkType]) -> TypeChoice | None:
    """The type that *name* is probably a slip of: suports is Supports."""
    by_name = {}
    for choice in type_choices(types):
        for text in (choice.name, slugify_type(choice.label)):
            by_name.setdefault(text, choice)
    best = get_close_matches(slugify_type(name), by_name, 1, 0.78)
    return by_name[best[0]] if best else None
