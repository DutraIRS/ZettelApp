"""Reading a note's history: what changed between two versions (docs/change-journal.md).

Qt-free, so Android can show the same history. The versions themselves come from
Vault.note_versions; this module only compares them.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from zettelapp.i18n import _

# Words, runs of white space, and single other characters: a diff at this grain reads like
# track changes ("fox" became "dog"), not like a line diff.
_TOKEN_RE = re.compile(r"\w+|\s+|[^\w\s]")
MAX_WORD_TOKENS = 20_000  # past this, compare whole lines: word diffs grow quadratically


def word_diff(old: str, new: str) -> list[tuple[str, str]]:
    """The text from *old* to *new* as runs of ("=", kept), ("-", removed) and ("+", added).
    Joining the "=" and "-" runs gives *old* back; the "=" and "+" runs give *new*."""
    a, b = _TOKEN_RE.findall(old or ""), _TOKEN_RE.findall(new or "")
    if len(a) > MAX_WORD_TOKENS or len(b) > MAX_WORD_TOKENS:
        a, b = (old or "").splitlines(keepends=True), (new or "").splitlines(keepends=True)
    runs: list[tuple[str, str]] = []

    def put(op: str, tokens: list[str]) -> None:
        if not tokens:
            return
        text = "".join(tokens)
        if runs and runs[-1][0] == op:
            runs[-1] = (op, runs[-1][1] + text)
        else:
            runs.append((op, text))

    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            put("=", a[i1:i2])
        else:
            put("-", a[i1:i2])
            put("+", b[j1:j2])
    return runs


@dataclass
class FieldChanges:
    """What changed besides the text, between two note states."""

    title: tuple[str, str] | None = None  # (before, after) when the title changed
    tags_added: list[str] = field(default_factory=list)
    tags_removed: list[str] = field(default_factory=list)
    other: bool = False  # the source link, the picture or the mind map

    @property
    def any(self) -> bool:
        return bool(self.title or self.tags_added or self.tags_removed or self.other)


def field_changes(before: dict | None, after: dict | None) -> FieldChanges:
    """Compare two snapshots (Vault._note_snapshot); a missing one counts as empty."""
    before, after = before or {}, after or {}
    changes = FieldChanges()
    if before.get("title", "") != after.get("title", ""):
        changes.title = (before.get("title", ""), after.get("title", ""))
    old_tags, new_tags = set(before.get("tags", [])), set(after.get("tags", []))
    changes.tags_added = sorted(new_tags - old_tags)
    changes.tags_removed = sorted(old_tags - new_tags)
    changes.other = any(before.get(k) != after.get(k) for k in ("url", "image", "mindmap"))
    return changes


def field_summary(earlier: dict | None, state: dict) -> list[str]:
    """What changed besides the text, a line each: title, tags and the other fields. Compared
    with nothing (a creation), only the tags it was given are listed."""
    summary = []
    fields = field_changes(earlier, state)
    if fields.title and earlier is not None:
        old, new = fields.title
        summary.append(_("Title: {old} → {new}").format(old=old or "—", new=new or "—"))
    if fields.tags_added:
        summary.append(_("Tags added: {tags}").format(tags=", ".join(fields.tags_added)))
    if fields.tags_removed and earlier is not None:
        summary.append(_("Tags removed: {tags}").format(tags=", ".join(fields.tags_removed)))
    if fields.other and earlier is not None:
        summary.append(_("The source link, picture or mind map changed too."))
    return summary
