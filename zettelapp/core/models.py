"""Plain data objects shared between storage, the engine and the UI."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from zettelapp.core.textutil import fold, slugify_type
from zettelapp.i18n import N_, _


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def local_time(iso: object) -> datetime | None:
    """A stored ISO time in this computer's time zone (one without a zone is taken as local),
    or None when it isn't a time this computer can show: a note that was synced or imported
    may say anything, and Windows can't show the year 9999."""
    try:
        return datetime.fromisoformat(iso).astimezone() if isinstance(iso, str) else None
    except (OSError, OverflowError, ValueError):
        return None


@dataclass
class Note:
    id: str
    title: str = ""
    body: str = ""
    url: str = ""
    image: str = ""  # asset file name shown as the note's picture (optional)
    tags: list[str] = field(default_factory=list)
    mindmap: dict[str, Any] | None = None
    created: str = ""
    modified: str = ""
    deleted: bool = False
    alarm: str = ""  # UTC ISO time at which to remind the user, or empty

    @property
    def display_title(self) -> str:
        return self.title.strip() or "Untitled"


# Links written as [[links]] in a note's text. "inline" is written in the text of its
# source note; "inline-reverse" in the text of its target, with the type's reverse name
# (discussed_by::[[A]] in B is the link A -> B of type "discusses").
TEXT_ORIGINS = ("inline", "inline-reverse")
IMPLIED_ORIGIN = "implied"  # of a link that is only worked out from others (core/implied.py)


@dataclass(frozen=True)
class Link:
    src: str
    dst: str
    type: str = "related"
    origin: str = "manual"  # manual | inline | inline-reverse | suggestion

    @property
    def from_text(self) -> bool:
        """Written in a note's text: it changes by editing the text, not by hand."""
        return self.origin in TEXT_ORIGINS

    @property
    def implied(self) -> bool:
        return self.origin == IMPLIED_ORIGIN


TAG_RELATION_TYPES = ("parent", "related", "synonym")


@dataclass(frozen=True)
class Change:
    """One row of the vault's change journal (see docs/change-journal.md). *before* is the
    note or link as it was (None for a creation); *after* is stored for links and for
    proposals only — a note's state after a change is the next row's *before*, or the note
    as it is now."""

    id: int
    at: str
    updated: str  # the last save folded into this row (an editing session)
    actor: str  # user | mcp | sync | import
    via: str  # the MCP client, the device, the file imported
    batch: str
    action: str  # note.create | note.edit | note.trash | note.restore | note.purge
    #              link.add | link.remove | link.retype | link.reverse
    target: str  # a note id, or src>dst:type for a link
    status: str  # applied | reverted (undone) | pending | approved | rejected (proposals)
    before: dict | None
    after: dict | None
    reason: str = ""
    flag: str = ""  # conflict: a synced state replaced an edit made here | resolved


@dataclass(frozen=True)
class TagRelationship:
    source: str
    target: str
    relation_type: str


class TagGraph:
    """The tag ontology in memory, so many tags can be expanded after a single read."""

    def __init__(self, relationships: Iterable[TagRelationship]):
        self._edges: dict[str, dict[str, set[str]]] = {
            kind: defaultdict(set) for kind in TAG_RELATION_TYPES
        }
        for r in relationships:
            edges = self._edges[r.relation_type]
            edges[r.source].add(r.target)
            if r.relation_type != "parent":  # synonyms and related tags go both ways
                edges[r.target].add(r.source)

    def _reach(self, start: set[str], *kinds: str) -> set[str]:
        seen, pending = set(start), list(start)
        while pending:
            tag = pending.pop()
            for kind in kinds:
                for other in self._edges[kind].get(tag, ()):
                    if other not in seen:
                        seen.add(other)
                        pending.append(other)
        return seen

    def descendants(self, tag: str) -> set[str]:
        return self._reach({tag}, "parent") - {tag}

    def expand(self, tag: str, include_related: bool = False) -> set[str]:
        """*tag* and what a filter on it also finds: its children and synonyms. Related tags
        are opt-in, one step away, so that an ordinary filter stays precise."""
        found = self._reach({tag}, "parent", "synonym")
        if include_related:
            related = {other for t in found for other in self._edges["related"].get(t, ())}
            found = self._reach(found | related, "parent", "synonym")
        return found

    def _parents(self, tags: set[str]) -> set[str]:
        return {p for p, children in self._edges["parent"].items() if children & tags}

    def canonical(self, tag: str, skip: Collection[str] = ()) -> str:
        """The tag that stands for *tag* when things are grouped: the synonym set's first
        name (alphabetically, so every member agrees), then up the parent chain, so notes
        tagged with a child or a synonym sit in the root tag's group. The tags in *skip*, and
        their synonyms, stand for no other: the chain goes on past them."""
        skip = set(skip)
        seen = {tag}
        names = self._reach({tag}, "synonym")
        found = min(names - skip or {tag}, key=fold)
        while parents := self._parents(names) - seen:
            standing = [p for p in parents if not self._reach({p}, "synonym") & skip]
            if standing:
                parents = {min(standing, key=fold)}
            seen |= parents
            names = self._reach(parents, "synonym")
            if standing:
                found = min(names, key=fold)
        return found


# How a link type is drawn. Dashes are a second cue besides colour (for colour-blind
# readers and print), so the built-in types don't share one style.
LINE_STYLES = ("solid", "dashed", "dotted", "dash_dot", "dash_dot_dot", "long_dash")
# What each style looks like: dash and gap lengths in line widths, measured with round
# caps (so 0 is a round dot). Every renderer draws the same pattern.
DASH_PATTERNS: dict[str, tuple[float, ...]] = {
    "solid": (),
    "dashed": (4, 2.5),
    "dotted": (0, 2.5),
    "dash_dot": (4, 2.5, 0, 2.5),
    "dash_dot_dot": (4, 2.5, 0, 2.5, 0, 2.5),
    "long_dash": (9, 3),
}
# A tip drawn at one end of a link.
ARROW_TIPS = ("triangle", "triangle_hollow", "diamond", "diamond_hollow", "open", "circle", "bar")
# The tip at the target end of a directed link: a tip or "none" for a bare end. Undirected
# links have no target tip; their start tip draws at both ends.
TARGET_TIPS = ("none", *ARROW_TIPS)
# The tip at the start of a link: none, or one of the tips. An undirected link draws it at
# both ends, so it looks the same from either note.
START_TIPS = ("none", *ARROW_TIPS)
# Before schema 3 a type's dash followed its place in the list, cycling through these,
# and every arrow was open.
LEGACY_LINE_STYLES = ("solid", "dashed", "dotted", "dash_dot", "dash_dot_dot")
LEGACY_ARROW = "open"


@dataclass
class LinkType:
    id: str
    label: str
    inverse_label: str
    color: str
    directed: bool = True
    builtin: bool = False
    line_style: str = "solid"
    arrow: str = "triangle"
    start_arrow: str = "none"
    transitive: bool = False  # A to B and B to C also mean A to C (core/implied.py)

    def label_for(self, outgoing: bool) -> str:
        return self.label if outgoing or not self.directed else self.inverse_label

    @property
    def tip(self) -> str | None:
        """The arrow tip drawn at the target: *arrow* for a directed type (None for a bare
        end); for an undirected one, its start tip (the same at both ends), or None."""
        value = self.arrow if self.directed else self.start_arrow
        return value if value in ARROW_TIPS else None

    @property
    def start_tip(self) -> str | None:
        """The tip drawn where the link starts, or None."""
        return self.start_arrow if self.start_arrow in ARROW_TIPS else None


def stroke_dashes(line_style: str, scale: float = 1.0) -> list[float]:
    """The style's pattern as a pen with round caps takes it, in line widths: each cap
    adds half a width to both ends of a dash, so dashes are drawn shorter and gaps longer.
    *scale* shortens the pattern for small pictures. Empty for a solid line."""
    pattern = [v * scale for v in DASH_PATTERNS.get(line_style, ())]
    return [max(v - 1, 0.01) if i % 2 == 0 else v + 1 for i, v in enumerate(pattern)]


def least_used_line_style(types: list[LinkType]) -> str:
    """A line style for a new link type: the one the fewest existing types use."""
    used = [t.line_style for t in types]
    return min(LINE_STYLES, key=used.count)


# Names are stored in the vault when it is created, in the interface language.
DEFAULT_LINK_TYPES = [
    LinkType(
        "related", N_("Related to"), N_("Related to"), "#898781", directed=False, builtin=True
    ),
    LinkType(
        "supports",
        N_("Supports"),
        N_("Supported by"),
        "#008300",
        builtin=True,
        line_style="dashed",
    ),
    LinkType(
        "contradicts",
        N_("Contradicts"),
        N_("Contradicts"),
        "#E34948",
        directed=False,
        builtin=True,
        line_style="dotted",
    ),
    LinkType(
        "extends",
        N_("Extends"),
        N_("Extended by"),
        "#2A78D6",
        builtin=True,
        line_style="dash_dot",
    ),
    LinkType(
        "example",
        N_("Example of"),
        N_("Has example"),
        "#EDA100",
        builtin=True,
        line_style="dash_dot_dot",
        arrow="circle",
    ),
    LinkType(
        "part_of",
        N_("Part of"),
        N_("Contains"),
        "#6250D6",
        builtin=True,
        line_style="long_dash",
        arrow="diamond",
    ),
    LinkType("cites", N_("Cites"), N_("Cited by"), "#1BAF7A", builtin=True, arrow="open"),
]


def default_reverse_name(name: str) -> str:
    """The reverse name a directed type gets until it is given one: "Reverse Nameon"."""
    return _("Reverse {name}").format(name=name)


def reverse_unnamed(lt: LinkType) -> bool:
    """Whether *lt*'s reverse name was never chosen: empty, the name itself, or the default."""
    reverse = lt.inverse_label.strip()
    return reverse in ("", lt.label.strip(), default_reverse_name(lt.label.strip()))


def link_type_tokens(types: Iterable[LinkType]) -> dict[str, tuple[str, bool]]:
    """What may stand before :: in a [[link]] -> (type id, reversed).

    A type is written by its id or its name ("supports::", "apoia::"); a directed type
    also by its reverse name ("supported_by::"), which makes the link point the other
    way. Built-in types also answer to their English names, whatever language the vault
    was created in. A name never shadows another type's own name or id.
    """
    english = {lt.id: lt for lt in DEFAULT_LINK_TYPES}
    forward: dict[str, tuple[str, bool]] = {}
    reverse: dict[str, tuple[str, bool]] = {}
    types = list(types)
    for lt in types:
        forward.setdefault(lt.id, (lt.id, False))
    for lt in types:
        default = english.get(lt.id) if lt.builtin else None
        labels = [lt.label] + ([default.label] if default else [])
        inverses = [lt.inverse_label] + ([default.inverse_label] if default else [])
        for name in labels:
            forward.setdefault(slugify_type(name), (lt.id, False))
        if lt.directed:
            for name in inverses:
                reverse.setdefault(slugify_type(name), (lt.id, True))
            # Always works, in any language and before the reverse is named: reverse_nameon.
            reverse.setdefault(f"reverse_{lt.id}", (lt.id, True))
    tokens = {**reverse, **forward}  # a forward name wins over a reverse one
    tokens.pop("", None)
    return tokens


def reverse_token(lt: LinkType, types: Iterable[LinkType]) -> str | None:
    """How a note writes *lt* seen from the other end: the reverse name of a directed
    type (None if that name doesn't unambiguously mean it), the id of an undirected one."""
    if not lt.directed:
        return lt.id
    if not lt.id:
        return None
    tokens = link_type_tokens(types)
    names = [] if reverse_unnamed(lt) else [lt.inverse_label]
    names += [t.inverse_label for t in DEFAULT_LINK_TYPES if t.id == lt.id]
    for token in [slugify_type(name) for name in names] + [f"reverse_{lt.id}"]:
        if token and tokens.get(token) == (lt.id, True):
            return token
    return None


@dataclass
class Flashcard:
    id: int | None
    note_id: str
    front: str
    back: str = ""
    kind: str = "basic"  # basic | cloze
    source: str = "manual"  # manual | inline
    anki_note_id: int | None = None


@dataclass
class ReviewState:
    card_id: int
    ease: float = 2.5
    interval: int = 0
    reps: int = 0
    lapses: int = 0
    due: str = ""  # ISO date; empty means new


# --- mind maps --------------------------------------------------------------

MAX_MINDMAP_NODES = 2000
MAX_MINDMAP_DEPTH = 40


def new_mindmap_node(text: str = "", note: str | None = None) -> dict[str, Any]:
    node: dict[str, Any] = {"id": uuid.uuid4().hex[:12], "text": text, "children": []}
    if note:
        node["note"] = note
    return node


def _mindmap_problem(node: Any, depth: int, count: int) -> str | None:
    """Why *node* can't go in a mind map at *depth*, after *count* nodes; None if it can."""
    if not isinstance(node, dict):
        return _("A mind map node must be an object.")
    if depth > MAX_MINDMAP_DEPTH:
        return _("A mind map cannot be deeper than {n} levels.").format(n=MAX_MINDMAP_DEPTH)
    if count >= MAX_MINDMAP_NODES:
        return _("A mind map cannot contain more than {n} nodes.").format(n=MAX_MINDMAP_NODES)
    return None


def _mindmap_node_copy(node: dict, is_valid_note_id) -> dict[str, Any]:
    """A new node with *node*'s text, and its id and linked note where they are valid."""
    out = new_mindmap_node(str(node.get("text", ""))[:500])
    if isinstance(node.get("id"), str) and node["id"].isalnum() and len(node["id"]) <= 32:
        out["id"] = node["id"]
    if is_valid_note_id(node.get("note")):
        out["note"] = node["note"]
    return out


def sanitize_mindmap(data: Any, *, strict: bool = False) -> dict[str, Any] | None:
    """Return a clean copy of a mind map tree, or None if it is unusable."""
    from zettelapp.core.security import UnsafeInputError, is_valid_note_id

    count = 0

    def invalid(message: str) -> None:
        if strict:
            raise UnsafeInputError(message)

    def clean(node: Any, depth: int) -> dict[str, Any] | None:
        nonlocal count
        problem = _mindmap_problem(node, depth, count)
        if problem:
            invalid(problem)
            return None
        count += 1
        out = _mindmap_node_copy(node, is_valid_note_id)
        children = node.get("children") or []
        if not isinstance(children, list):
            invalid(_("A mind map node's children must be a list."))
            return None
        for child in children:
            c = clean(child, depth + 1)
            if c is not None:
                out["children"].append(c)
        return out

    return clean(data, 0)


def mindmap_nodes(root: dict[str, Any]):
    """Depth-first iteration yielding (node, depth)."""
    stack = [(root, 0)]
    while stack:
        node, depth = stack.pop()
        yield node, depth
        for child in reversed(node.get("children", [])):
            stack.append((child, depth + 1))
