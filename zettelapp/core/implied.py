"""Links that follow from others: with a transitive type, A to B and B to C also mean A to C.

They are worked out when they are shown and never stored or written into a note, so taking a
link away also takes away all that followed from it."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Collection, Iterable, Iterator
from itertools import islice
from typing import NamedTuple

from zettelapp.core.models import IMPLIED_ORIGIN, Link, LinkType

NEAREST = 100  # listed for a note, by type and direction: a large hierarchy implies thousands
DRAWN = 2000  # in the graph: n notes that all mean the same imply almost n²/2 links


class Implied(NamedTuple):
    link: Link
    through: list[str]  # the notes in between, from the link's source to its target


class Implications:
    """What the *links* of the transitive ones among *types* imply."""

    def __init__(self, links: Iterable[Link], types: Iterable[LinkType]):
        self._types = [lt for lt in types if lt.transitive]
        self._ahead: dict[str, dict[str, list[str]]] = {}
        self._behind: dict[str, dict[str, list[str]]] = {}
        for lt in self._types:
            self._ahead[lt.id] = defaultdict(list)
            # An undirected type reads the same both ways: one map serves for both
            self._behind[lt.id] = defaultdict(list) if lt.directed else self._ahead[lt.id]
        for link in links:
            if link.type in self._ahead:
                self._ahead[link.type][link.src].append(link.dst)
                self._behind[link.type][link.dst].append(link.src)

    def of(self, note_id: str, nearest: int = NEAREST) -> tuple[list[Implied], bool]:
        """The links implied from and to a note, the *nearest* of each type and direction,
        and whether there are more."""
        found, more = [], False
        for lt in self._types:
            ahead = _paths(note_id, self._ahead[lt.id], nearest + 1)
            behind = _paths(note_id, self._behind[lt.id], nearest + 1) if lt.directed else []
            more = more or max(len(ahead), len(behind)) > nearest
            for other, path in ahead[:nearest]:
                found.append(Implied(Link(note_id, other, lt.id, IMPLIED_ORIGIN), path))
            for other, path in behind[:nearest]:
                found.append(Implied(Link(other, note_id, lt.id, IMPLIED_ORIGIN), path[::-1]))
        return found, more

    def between(self, ids: Collection[str], most: int = DRAWN) -> list[Link]:
        """The links implied between any two of these notes, *most* of them at the most."""
        return list(islice(self._between(set(ids)), most))

    def _between(self, ids: set[str]) -> Iterator[Link]:
        for lt in self._types:
            for note_id in sorted(ids & self._ahead[lt.id].keys()):
                for other in _beyond(note_id, self._ahead[lt.id], {note_id: ""}):
                    if other in ids and (lt.directed or note_id < other):  # once, not twice
                        yield Link(note_id, other, lt.id, IMPLIED_ORIGIN)


def _beyond(start: str, step: dict[str, list[str]], before: dict[str, str]) -> Iterator[str]:
    """The notes two or more links away from *start*, nearest first; *before* comes to hold
    the note each was reached from."""
    queue = deque([start])
    while queue:
        note_id = queue.popleft()
        for other in step.get(note_id, ()):
            if other in before:
                continue
            before[other] = note_id
            queue.append(other)
            if note_id != start:
                yield other


def _paths(start: str, step: dict[str, list[str]], nearest: int) -> list[tuple[str, list[str]]]:
    """The *nearest* notes beyond *start*, each with the notes on the way to it."""
    before = {start: ""}
    found = []
    for other in islice(_beyond(start, step, before), nearest):
        way = []
        at = before[other]
        while at != start:
            way.append(at)
            at = before[at]
        found.append((other, way[::-1]))
    return found
