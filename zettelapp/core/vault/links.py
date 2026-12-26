"""Links and link types: the typed links between notes, made by hand or written in a note's
text ([[Title]], supports::[[Title]]), and mirrored into the linked note's text on request."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable

from zettelapp import settings
from zettelapp.core.implied import Implications, Implied
from zettelapp.core.models import (
    LINE_STYLES,
    START_TIPS,
    TARGET_TIPS,
    TEXT_ORIGINS,
    Link,
    LinkType,
    Note,
    default_reverse_name,
    link_type_tokens,
    reverse_token,
    utc_now,
)
from zettelapp.core.security import UnsafeInputError, is_valid_note_id
from zettelapp.core.textutil import (
    WIKILINK_RE,
    find_wikilinks,
    link_names,
    slugify_type,
)
from zettelapp.core.type_names import unknown_types
from zettelapp.core.vault.base import VaultBase, VaultError
from zettelapp.i18n import _


def _links_only(line: str) -> bool:
    """A line holding nothing but [[links]] (a "see also" line)."""
    rest = WIKILINK_RE.sub("", line).strip(" \t,;·")
    return bool(line.strip()) and not rest


def _add_line(body: str, line: str, where: str) -> str:
    """*body* with *line* on its own line at its top or bottom; a blank line separates it
    from ordinary text, so it never joins the paragraph next to it."""
    body = body or ""
    if not body.strip():
        return line
    if where == "top":
        lines = body.lstrip("\n").split("\n")
        joint = "\n" if _links_only(lines[0]) else "\n\n"
        return line + joint + body.lstrip("\n")
    lines = body.rstrip().split("\n")
    joint = "\n" if _links_only(lines[-1]) else "\n\n"
    return body.rstrip() + joint + line


def _remove_line(body: str, line: str) -> str:
    """*body* without the lines that are exactly *line*, and without the blank lines that
    leaves at either end."""
    kept = [l for l in (body or "").split("\n") if l.strip() != line]
    if len(kept) == len((body or "").split("\n")):
        return body
    return "\n".join(kept).strip("\n")


class LinksMixin(VaultBase):
    """The link types, and the links between notes."""

    # --- link types -------------------------------------------------------

    def _insert_link_type(self, lt: LinkType, position: int) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO link_types (id, label, inverse_label, color, "
            "directed, builtin, "
            "position, line_style, arrow, start_arrow, transitive) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                lt.id,
                lt.label,
                lt.inverse_label,
                lt.color,
                int(lt.directed),
                int(lt.builtin),
                position,
                lt.line_style,
                lt.arrow,
                lt.start_arrow,
                int(lt.transitive),
            ),
        )

    def link_types(self) -> list[LinkType]:
        return [
            LinkType(
                r["id"],
                r["label"],
                r["inverse_label"],
                r["color"],
                bool(r["directed"]),
                bool(r["builtin"]),
                r["line_style"] if r["line_style"] in LINE_STYLES else "solid",
                r["arrow"] if r["arrow"] in TARGET_TIPS else "triangle",
                r["start_arrow"] if r["start_arrow"] in START_TIPS else "none",
                # An older vault opened only to be read has no such column.
                bool(r["transitive"]) if "transitive" in r.keys() else False,  # noqa: SIM118
            )
            for r in self.conn.execute("SELECT * FROM link_types ORDER BY position, label")
        ]

    def link_type_map(self) -> dict[str, LinkType]:
        return {lt.id: lt for lt in self.link_types()}

    def save_link_type(self, lt: LinkType) -> LinkType:
        lt.id = slugify_type(lt.id or lt.label)
        if not lt.id:
            raise UnsafeInputError(_("A link type needs a name."))
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", lt.color or ""):
            lt.color = "#8A8A8A"
        if lt.line_style not in LINE_STYLES:
            lt.line_style = "solid"
        if lt.arrow not in TARGET_TIPS:
            lt.arrow = "triangle"
        if lt.start_arrow not in START_TIPS:
            lt.start_arrow = "none"
        lt.label = lt.label.strip()[:60] or lt.id
        if lt.directed:
            lt.inverse_label = lt.inverse_label.strip()[:60] or default_reverse_name(lt.label)[:60]
        else:
            lt.inverse_label = lt.label  # an undirected type reads the same from both notes
        existing = self.conn.execute(
            "SELECT builtin, position FROM link_types WHERE id = ?", (lt.id,)
        ).fetchone()
        position = (
            existing["position"]
            if existing
            else self.conn.execute(
                "SELECT COALESCE(MAX(position), 0) + 1 FROM link_types"
            ).fetchone()[0]
        )
        lt.builtin = bool(existing["builtin"]) if existing else False
        with self.transaction():
            before = link_type_tokens(self.link_types())
            self._insert_link_type(lt, position)
            self._reread_written_links(before)
        self._changed("types")
        return lt

    def _reread_written_links(self, before: dict[str, tuple[str, bool]]) -> None:
        """After a change to the link types, whose names meant *before* (link_type_tokens): the
        links written in the notes' text with a name that now means another type, or none, or
        one at last, are read again. One written before its type existed was a "related" link
        until now."""
        after = link_type_tokens(self.link_types())
        names = {n for n in before.keys() | after.keys() if before.get(n) != after.get(n)}
        if not names:
            return
        rows = self.conn.execute(
            "SELECT id, body FROM notes WHERE deleted = 0 AND body LIKE '%::%[[%'"
        ).fetchall()
        notes = [r for r in rows if any(w.link_type in names for w in find_wikilinks(r["body"]))]
        for r in notes:
            self._sync_inline_links(Note(id=r["id"], body=r["body"]))
        if notes:
            self._changed("links")

    def delete_link_type(self, type_id: str) -> None:
        """Remove one of your own link types; its links become "related" links."""
        if type_id == "related":
            raise VaultError(_("The default link type cannot be removed."))
        row = self.conn.execute(
            "SELECT builtin FROM link_types WHERE id = ?", (type_id,)
        ).fetchone()
        if row is not None and row["builtin"]:
            raise VaultError(_("Built-in link types can be renamed and restyled but not removed."))
        with self.transaction():
            before = link_type_tokens(self.link_types())
            for r in self.conn.execute(
                "SELECT src, dst, origin, EXISTS (SELECT 1 FROM links r WHERE r.src = l.src"
                " AND r.dst = l.dst AND r.type = 'related') AS covered FROM links l WHERE type = ?",
                (type_id,),
            ).fetchall():
                old = Link(r["src"], r["dst"], type_id, r["origin"])
                if r["covered"]:
                    self._journal_link("link.remove", old, None)
                else:
                    new = Link(r["src"], r["dst"], "related", r["origin"])
                    self._journal_link("link.retype", old, new)
            # Re-type existing links, except where an equivalent "related" link is already
            # there (the links table has no PRIMARY KEY since schema 7).
            self.conn.execute(
                "INSERT INTO links (src, dst, type, origin, created) "
                "SELECT src, dst, 'related', origin, created FROM links l "
                "WHERE l.type = ? AND NOT EXISTS ("
                "  SELECT 1 FROM links r WHERE r.src = l.src AND r.dst = l.dst AND "
                "r.type = 'related'"
                ")",
                (type_id,),
            )
            self.conn.execute("DELETE FROM links WHERE type = ?", (type_id,))
            self.conn.execute("DELETE FROM link_types WHERE id = ?", (type_id,))
            self._reread_written_links(before)  # a name it hid may now mean another type
        self._changed("types")

    def _valid_type(self, type_id: str | None) -> str:
        type_id = slugify_type(type_id or "related")
        row = self.conn.execute("SELECT 1 FROM link_types WHERE id = ?", (type_id,)).fetchone()
        return type_id if row else "related"

    # --- links ------------------------------------------------------------

    def add_link(
        self, src: str, dst: str, link_type: str = "related", origin: str = "manual"
    ) -> bool:
        if src == dst or not self.note_exists(src, True) or not self.note_exists(dst, True):
            return False
        link_type = self._valid_type(link_type)
        with self.transaction():
            if not settings.get(settings.LINKS_ALLOW_DUPLICATE, False):
                # The same link again achieves nothing — between the same notes, same type,
                # same direction; for an undirected type, either end may write it.
                reverse = " OR (src = ? AND dst = ?)" if not self._type_directed(link_type) else ""
                row = self.conn.execute(
                    "SELECT 1 FROM links WHERE ((src = ? AND dst = ?)" + reverse + ") AND type = ?",
                    (src, dst, dst, src, link_type) if reverse else (src, dst, link_type),
                ).fetchone()
                if row is not None:
                    return False
            cur = self.conn.execute(
                "INSERT INTO links (src, dst, type, origin, created) VALUES (?, ?, ?, ?, ?)",
                (src, dst, link_type, origin, utc_now()),
            )
            if cur.rowcount > 0:
                self._journal_link("link.add", None, Link(src, dst, link_type, origin))
        self._changed("links")
        return cur.rowcount > 0

    def _type_directed(self, type_id: str) -> bool:
        lt = next((t for t in self.link_types() if t.id == type_id), None)
        return lt.directed if lt else True

    def remove_link(self, src: str, dst: str, link_type: str | None = None) -> None:
        with self.transaction():
            for r in self.conn.execute(
                "SELECT type, origin FROM links WHERE src = ? AND dst = ?"
                + ("" if link_type is None else " AND type = ?"),
                (src, dst) if link_type is None else (src, dst, link_type),
            ).fetchall():
                self._journal_link("link.remove", Link(src, dst, r["type"], r["origin"]), None)
            if link_type is None:
                self.conn.execute("DELETE FROM links WHERE src = ? AND dst = ?", (src, dst))
            else:
                self.conn.execute(
                    "DELETE FROM links WHERE src = ? AND dst = ? AND type = ?",
                    (src, dst, link_type),
                )
        self._changed("links")

    def change_link_type(self, src: str, dst: str, old_type: str, new_type: str) -> None:
        new_type = self._valid_type(new_type)
        if old_type == new_type:
            return
        with self.transaction():
            old = self.conn.execute(
                "SELECT origin FROM links WHERE src = ? AND dst = ? AND type = ?",
                (src, dst, old_type),
            ).fetchone()
            if old is None:
                return
            exists = self.conn.execute(
                "SELECT 1 FROM links WHERE src = ? AND dst = ? AND type = ?",
                (src, dst, new_type),
            ).fetchone()
            self._journal_link(
                "link.retype",
                Link(src, dst, old_type, old["origin"]),
                Link(src, dst, new_type, "manual"),
            )
            if exists is not None:
                self.conn.execute(
                    "DELETE FROM links WHERE src = ? AND dst = ? AND type = ?",
                    (src, dst, old_type),
                )
            else:
                self.conn.execute(
                    "UPDATE links SET type = ?, origin = 'manual' WHERE src = ? AND dst "
                    "= ? AND type = ?",
                    (new_type, src, dst, old_type),
                )
        self._changed("links")

    def reverse_link(self, src: str, dst: str, link_type: str) -> None:
        """Flip a link's direction (dst -> src), keeping its type."""
        with self.transaction():
            row = self.conn.execute(
                "SELECT origin FROM links WHERE src = ? AND dst = ? AND type = ?",
                (src, dst, link_type),
            ).fetchone()
            if row is None or row["origin"] in TEXT_ORIGINS:
                return  # links written in the text are reversed by editing the text
            self._journal_link(
                "link.reverse",
                Link(src, dst, link_type, row["origin"]),
                Link(dst, src, link_type, "manual"),
            )
            self.conn.execute(
                "DELETE FROM links WHERE src = ? AND dst = ? AND type = ?", (src, dst, link_type)
            )
            exists = self.conn.execute(
                "SELECT 1 FROM links WHERE src = ? AND dst = ? AND type = ?",
                (dst, src, link_type),
            ).fetchone()
            if exists is None:
                self.conn.execute(
                    "INSERT INTO links (src, dst, type, origin, created) VALUES (?, ?, "
                    "?, 'manual', ?)",
                    (dst, src, link_type, utc_now()),
                )
        self._changed("links")

    def _links(self, where: str, params: tuple) -> list[Link]:
        return [
            Link(r["src"], r["dst"], r["type"], r["origin"])
            for r in self.conn.execute(
                "SELECT l.* FROM links l JOIN notes a ON a.id = l.src JOIN notes b ON b.id = l.dst "
                "WHERE a.deleted = 0 AND b.deleted = 0" + where + " ORDER BY l.created",
                params,
            )
        ]

    def links_from(self, note_id: str) -> list[Link]:
        return self._links(" AND l.src = ?", (note_id,))

    def links_to(self, note_id: str) -> list[Link]:
        return self._links(" AND l.dst = ?", (note_id,))

    def all_links(self) -> list[Link]:
        return self._links("", ())

    def relations(self) -> list[Link]:
        """all_links(), a two-way link of an undirected type once (both notes naming each
        other are one relation): the graph's lines, and what Insights counts."""
        from zettelapp.core.graph import merge_reciprocal

        undirected = {t for t, lt in self.link_type_map().items() if not lt.directed}
        return merge_reciprocal(self.all_links(), undirected)

    def implied_links(self, note_id: str) -> tuple[list[Implied], bool]:
        """What the links of transitive types imply from and to a note, and whether there is
        more than these (see core/implied.py)."""
        return self._implications().of(note_id)

    def implied_between(self, ids: Collection[str], hidden: Collection[str] = ()) -> list[Link]:
        """What they imply between any two of these notes, for the graph: none of the types
        *hidden* there."""
        return self._implications(hidden).between(ids)

    def _implications(self, hidden: Collection[str] = ()) -> Implications:
        types = [lt for lt in self.link_types() if lt.transitive and lt.id not in hidden]
        marks = ", ".join("?" * len(types))
        links = (
            self._links(f" AND l.type IN ({marks})", tuple(t.id for t in types)) if types else ()
        )
        return Implications(links, types)

    def count_links(self) -> int:
        """How many links all_links() lists: those between notes not in the Trash."""
        return self.conn.execute(
            "SELECT COUNT(*) FROM links l JOIN notes a ON a.id = l.src JOIN notes b ON "
            "b.id = l.dst "
            "WHERE a.deleted = 0 AND b.deleted = 0"
        ).fetchone()[0]

    def neighbors(self, note_id: str) -> set[str]:
        return {l.dst for l in self.links_from(note_id)} | {l.src for l in self.links_to(note_id)}

    def _text_links(self, note: Note) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]:
        """The links *note*'s text declares: ({(target, type)}, {(source, type)}), the
        second for reverse names (discussed_by::[[A]] declares A -> this note)."""
        outgoing: set[tuple[str, str]] = set()
        incoming: set[tuple[str, str]] = set()
        wikilinks = find_wikilinks(note.body)
        if not wikilinks:
            return outgoing, incoming
        tokens = link_type_tokens(self.link_types())
        owner = self._link_owners(wl.target for wl in wikilinks)
        for wl in wikilinks:
            other = owner[wl.target]
            if not other or other == note.id:
                continue
            type_id, reverse = tokens.get(wl.link_type or "", ("related", False))
            (incoming if reverse else outgoing).add((other, type_id))
        return outgoing, incoming

    def _link_owners(self, targets: Iterable[str]) -> dict[str, str | None]:
        """The note each [[target]] leads to. The titles are read once for them all: a note may
        write thousands of links, and asking for each one cost a question to the database."""
        owners = self._title_owners()
        found: dict[str, str | None] = {}
        for target in set(targets):
            if is_valid_note_id(target) and self.note_exists(target, True):
                found[target] = target
            else:
                found[target] = next(iter(self._same_title(target, owners)), None)
        return found

    def unknown_link_types(self, note_id: str) -> dict[tuple[str, str], str]:
        """The links from and to a note written with a name no type has, which are kept as
        "related" ones: (source, target) -> the name."""
        rows = self.conn.execute(
            "SELECT id, body FROM notes WHERE deleted = 0 AND body LIKE '%::%[[%' AND id IN ("
            "SELECT src FROM links WHERE (src = ? OR dst = ?) AND origin = 'inline' "
            "AND type = 'related')",
            (note_id, note_id),
        ).fetchall()
        known = link_type_tokens(self.link_types()) if rows else {}
        found: dict[tuple[str, str], str] = {}
        for r in rows:
            unknown = unknown_types(r["body"], known)
            owner = self._link_owners(u.target for u in unknown)
            for u in unknown:
                other = owner[u.target]
                if other and note_id in (r["id"], other):
                    found.setdefault((r["id"], other), u.name)
        return found

    def _sync_inline_links(self, note: Note, follow: bool = True, mirror: str = "") -> None:
        """Make the links written in *note*'s text match the text (see save_note for
        *mirror*)."""
        want_out, want_in = self._text_links(note)
        have_out = {
            (r["dst"], r["type"])
            for r in self.conn.execute(
                "SELECT dst, type FROM links WHERE src = ? AND origin = 'inline'", (note.id,)
            )
        }
        have_in = {
            (r["src"], r["type"])
            for r in self.conn.execute(
                "SELECT src, type FROM links WHERE dst = ? AND origin = 'inline-reverse'",
                (note.id,),
            )
        }
        dropped: set[str] = set()
        for dst, link_type in have_out - want_out:
            self.conn.execute(
                "DELETE FROM links WHERE src = ? AND dst = ? AND type = ? AND origin = 'inline'",
                (note.id, dst, link_type),
            )
            dropped.add(dst)
        for src, link_type in have_in - want_in:
            self.conn.execute(
                "DELETE FROM links WHERE src = ? AND dst = ? AND type = ? "
                "AND origin = 'inline-reverse'",
                (src, note.id, link_type),
            )
            dropped.add(src)
        now = utc_now()
        for dst, link_type in want_out - have_out:
            # The links table has no PRIMARY KEY since schema 7 (Options may allow the same
            # link twice), so existence must be checked: the same link stored under the other
            # inline origin must not be duplicated.
            row = self.conn.execute(
                "SELECT 1 FROM links WHERE src = ? AND dst = ? AND type = ?",
                (note.id, dst, link_type),
            ).fetchone()
            if row is None:
                self.conn.execute(
                    "INSERT INTO links (src, dst, type, origin, created) VALUES (?, ?, "
                    "?, 'inline', ?)",
                    (note.id, dst, link_type, now),
                )
        for src, link_type in want_in - have_in:
            row = self.conn.execute(
                "SELECT 1 FROM links WHERE src = ? AND dst = ? AND type = ?",
                (src, note.id, link_type),
            ).fetchone()
            if row is None:
                self.conn.execute(
                    "INSERT INTO links (src, dst, type, origin, created) "
                    "VALUES (?, ?, ?, 'inline-reverse', ?)",
                    (src, note.id, link_type, now),
                )
        if mirror in ("top", "bottom"):
            self._mirror_links(
                note,
                added=[(o, t, False) for o, t in want_out - have_out]
                + [(o, t, True) for o, t in want_in - have_in],
                removed=[(o, t, False) for o, t in have_out - want_out]
                + [(o, t, True) for o, t in have_in - want_in],
                where=mirror,
            )
        # Both notes may write the same link (A: discusses::[[B]], B: discussed_by::[[A]]),
        # which is stored once, under whichever text came first. When one text drops it, the
        # other note's text may still declare it: let that note put it back.
        if follow:
            self._resync_dropped(dropped)

    def _resync_dropped(self, dropped: set[str]) -> None:
        """Let each note at the other end of a dropped link put it back if its text writes it."""
        for other in dropped:
            row = self.conn.execute(
                "SELECT body FROM notes WHERE id = ? AND deleted = 0", (other,)
            ).fetchone()
            if row is not None:
                self._sync_inline_links(Note(id=other, body=row["body"]), follow=False)

    def _mirror_line(self, note: Note, other: str, type_id: str, reverse: bool) -> str | None:
        """The line *other* would write for the link *note* writes to it (reverse: written
        with the type's reverse name), or None if it can't be written unambiguously."""
        types = self.link_types()
        lt = next((t for t in types if t.id == type_id), None)
        if lt is None:
            return None
        # Seen from the other end, a forward link reads backwards and a reverse one forwards.
        token = lt.id if reverse else reverse_token(lt, types)
        if token is None:
            return None
        title = (note.title or "").strip()
        # The id alone, not link_text(): the line is found by its text to be taken out again,
        # and what tells two notes of a title apart may have changed by then.
        plain = len(self._same_title(title)) == 1 and link_names(title)
        return f"{token}::[[{title if plain else note.id}]]"

    def _mirror_links(
        self,
        note: Note,
        added: list[tuple[str, str, bool]],
        removed: list[tuple[str, str, bool]],
        where: str,
    ) -> None:
        """Write links added to *note*'s text into the linked notes' texts, and take out
        the lines written that way for links that left it."""
        undirected = {t.id for t in self.link_types() if not t.directed}
        changed: dict[str, Note] = {}
        for other, type_id, reverse, adding in [(*a, True) for a in added] + [
            (*r, False) for r in removed
        ]:
            target = changed.get(other) or self.get_note(other)
            if target is None or target.deleted:
                continue
            line = self._mirror_line(note, other, type_id, reverse)
            if line is None:
                continue
            if adding:
                # Already said there, in either direction for an undirected type?
                out, inc = self._text_links(target)
                said = inc if not reverse else out
                if (note.id, type_id) in said or (
                    type_id in undirected and (note.id, type_id) in out | inc
                ):
                    continue
                target.body = _add_line(target.body, line, where)
            else:
                body = _remove_line(target.body, line)
                if body == target.body:
                    continue
                target.body = body
            changed[other] = target
        for target in changed.values():
            self._write_note(target, touch=True)
        if changed:
            self._changed("notes")
