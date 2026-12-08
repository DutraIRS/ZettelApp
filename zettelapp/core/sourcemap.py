"""Where a spot in a note's text shows in its preview, and back (the split view).

The preview's HTML carries an invisible anchor, ``<a name="zl-N">``, where each source line N
starts to show (see NoteRenderer.render(..., source_lines=True)). A source line and what it
shows as differ by their markup (``**``, ``[[…]]``, ``#``), so a spot is matched by its word:
the same word, picked among equal words by its place in the line.
"""

from __future__ import annotations

import re

ANCHOR_PREFIX = "zl-"
_WORD = re.compile(r"\w+")


def anchor_name(line: int) -> str:
    return f"{ANCHOR_PREFIX}{line}"


def anchor_line(name: str) -> int | None:
    """The source line an anchor name stands for; None for any other anchor."""
    if name.startswith(ANCHOR_PREFIX) and name[len(ANCHOR_PREFIX) :].isdigit():
        return int(name[len(ANCHOR_PREFIX) :])
    return None


def word_span(text: str, offset: int) -> tuple[int, int]:
    """The word touching *offset* in *text*, as (start, end); (offset, offset) if none."""
    for m in _WORD.finditer(text):
        if m.start() <= offset <= m.end():
            return m.start(), m.end()
        if m.start() > offset:
            break
    return offset, offset


def matching_offset(text: str, offset: int, other: str) -> int:
    """The offset in *other* of what sits at *offset* in *text*, one being a source line and
    the other what it shows as: the same word (the one at the offset, else the next one),
    picked among equal words by its place in the line, at the same distance into it.
    Without a matching word, the same share of the line."""
    offset = max(0, min(offset, len(text)))

    def share() -> int:
        return round(offset / len(text) * len(other)) if text else 0

    words = list(_WORD.finditer(text))
    if not words or not other:
        return min(share(), len(other))
    word = next((m for m in words if m.start() <= offset <= m.end()), None)
    if word is None:
        word = next((m for m in words if m.start() > offset), words[-1])
    key = word.group().casefold()
    rank = words.index(word) / max(len(words) - 1, 1)  # 0 the first word, 1 the last
    others = list(_WORD.finditer(other))
    same = [i for i, m in enumerate(others) if m.group().casefold() == key]
    if not same:
        return min(share(), len(other))
    pick = others[min(same, key=lambda i: abs(i / max(len(others) - 1, 1) - rank))]
    return pick.start() + min(max(offset - word.start(), 0), len(pick.group()))
