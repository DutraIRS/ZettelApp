"""Notes and the trash: creating, saving and reading notes, renaming one through the texts
that link to it, and the trash."""

from __future__ import annotations

import contextlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import datetime, timedelta

from zettelapp.core import models
from zettelapp.core.models import (
    Flashcard,
    Note,
    local_time,
    mindmap_nodes,
    new_mindmap_node,
    sanitize_mindmap,
    utc_now,
)
from zettelapp.core.security import (
    UnsafeInputError,
    is_valid_asset_name,
    is_valid_note_id,
    normalize_source_url,
)
from zettelapp.core.textutil import (
    UNTYPED_WIKILINK_RE,
    extract_hashtags,
    fold,
    link_alias,
    link_names,
    link_target,
    normalize_tag,
)
from zettelapp.core.vault.alarms import _clean_alarm
from zettelapp.core.vault.base import VaultBase, VaultError
from zettelapp.i18n import _

MAX_TITLE = 500
MAX_BODY = 5_000_000

_ID_FORMAT = "%Y%m%d%H%M%S"

# Temporary, so they live with the connection and not in the vault's file.
_TITLE_TRIGGERS = """
CREATE TEMP TRIGGER titles_note_added AFTER INSERT ON notes
BEGIN SELECT forget_titles(); END;
CREATE TEMP TRIGGER titles_note_gone AFTER DELETE ON notes
BEGIN SELECT forget_titles(); END;
CREATE TEMP TRIGGER titles_note_changed AFTER UPDATE OF id, title, deleted ON notes
WHEN old.id IS NOT new.id OR old.title IS NOT new.title OR old.deleted IS NOT new.deleted
BEGIN SELECT forget_titles(); END;
"""


def _second_level(linked: list[tuple[dict, list[str]]], titles: dict[str, str], room: int) -> int:
    """Hang each linked note's own links under it while there is room; how many didn't fit."""
    left_out = 0
    for child, second_level in linked:
        fit = second_level[:room]
        for second in fit:
            child["children"].append(new_mindmap_node(titles.get(second) or _("Untitled"), second))
        room -= len(fit)
        left_out += len(second_level) - len(fit)
    return left_out


def _clean_fields(note: Note) -> None:
    """Hold *note*'s fields to what the vault keeps: capped texts, a source link it can
    open, a picture of its own, a well-formed mind map and alarm. A save made here and a
    state from another device both pass through it."""
    note.title = (note.title or "")[:MAX_TITLE]
    note.body = (note.body or "")[:MAX_BODY]
    note.url = (normalize_source_url(note.url) or "") if note.url else ""
    note.image = note.image if is_valid_asset_name(note.image) else ""
    note.mindmap = sanitize_mindmap(note.mindmap, strict=True) if note.mindmap else None
    note.alarm = _clean_alarm(note.alarm)


class NotesMixin(VaultBase):
    """Notes: writing them, reading them, and the trash."""

    def new_note_id(self, when: datetime | None = None) -> str:
        """Timestamp id (YYYYMMDDHHMMSS); on collision the next free second is used."""
        when = (when or datetime.now()).replace(microsecond=0)
        first = when.strftime(_ID_FORMAT)
        # An import asks for the same second thousands of times: start where the last search
        # ended, not at the beginning of the seconds it found taken.
        if self._ids_taken and self._ids_taken[0] <= first:
            asked, reached = self._ids_taken
            if first <= reached.strftime(_ID_FORMAT):
                first, when = asked, reached
        while True:
            candidate = when.strftime(_ID_FORMAT)
            if not self.conn.execute(
                "SELECT 1 FROM notes WHERE id = ?", (candidate,)
            ).fetchone() and not self._reserved(candidate):
                self._ids_taken = (first, when)
                return candidate
            when += timedelta(seconds=1)

    @contextlib.contextmanager
    def bulk_writes(self):
        """One transaction for many new notes, as an import makes them: the search index and
        the [[Title]] links to them are brought up to date once, at the end. Done note by note,
        each of the two reads the whole vault, and a large import takes the square of its
        size. Not to be nested, and a search inside it misses what it wrote."""
        with self.transaction():
            unindexed: set[str] = set()
            unresolved: set[str] = set()
            self._bulk = (unindexed, unresolved)
            try:
                yield
            finally:
                self._bulk = None
            self._index_notes(unindexed)
            self._resync_references(unresolved)

    def _index_notes(self, ids: set[str]) -> None:
        """Write these notes' rows of the full-text index, taking out their old ones in one
        pass over the index: its note_id column can't be looked up."""
        if not (self.has_fts and ids):
            return
        self.conn.execute("CREATE TEMP TABLE IF NOT EXISTS reindexed (id TEXT PRIMARY KEY)")
        self.conn.execute("DELETE FROM temp.reindexed")
        self.conn.executemany("INSERT INTO temp.reindexed VALUES (?)", [(i,) for i in ids])
        self.conn.execute("DELETE FROM notes_fts WHERE note_id IN (SELECT id FROM temp.reindexed)")
        self.conn.execute(
            "INSERT INTO notes_fts (note_id, title, body, tags) "
            "SELECT n.id, n.title, n.body, "
            "COALESCE((SELECT group_concat(tag, ' ') FROM tags WHERE note_id = n.id), '') "
            "FROM notes n WHERE n.id IN (SELECT id FROM temp.reindexed)"
        )

    def create_note(
        self,
        title: str = "",
        body: str = "",
        tags: Iterable[str] = (),
        url: str = "",
        note_id: str | None = None,
        created: str | None = None,
    ) -> Note:
        if note_id is not None and not is_valid_note_id(note_id):
            raise UnsafeInputError(_("Invalid note id: “{id}”").format(id=note_id))
        now = utc_now()
        note = Note(
            id=note_id or self.new_note_id(),
            title=title,
            body=body,
            url=url,
            tags=list(tags),
            created=created or now,
            modified=now,
        )
        with self.transaction():
            self.conn.execute(
                "INSERT INTO notes (id, created, modified) VALUES (?, ?, ?)",
                (note.id, note.created, note.modified),
            )
            self._journal("note.create", note.id)
            self._write_note(note, touch=False)  # journaled as an edit, folded into the creation
        self._changed("notes")
        return note

    def save_note(
        self,
        note: Note,
        touch: bool = True,
        manual_tags: Iterable[str] | None = None,
        mirror: str = "",
        follow_rename: bool = True,
    ) -> Note:
        """Save *note*. #tags in its text become tags; *manual_tags*, when given, are the
        tags added by hand (the editor knows them), otherwise they are inferred.

        *mirror* ("top" or "bottom") also writes each [[link]] added to the text into the
        linked note's text, at that end, as that note would write it (B gets
        discussed_by::[[A]] when A writes discusses::[[B]]), and takes it out again when
        the link leaves the text. Only edits made by hand ask for this.

        A new title is written into other notes' [[old title]] links at once. An editor that
        saves while the title is still being typed passes *follow_rename*=False and calls
        follow_rename() when the title is done."""
        with self.transaction():
            self._write_note(note, touch, manual_tags, mirror, follow_rename)
        self._changed("notes")
        return note

    def follow_rename(self, note_id: str, old_title: str) -> bool:
        """Other notes' [[old_title]] links become the title the note has now. True when a
        text changed."""
        note = self.get_note(note_id)
        if note is None or fold(old_title.strip()) == fold(note.title.strip()):
            return False
        with self.transaction():
            rewritten = self._retarget_wikilinks(old_title, note)
            for other, body in rewritten.items():  # their links were dropped meanwhile
                self._sync_inline_links(Note(id=other, body=body))
        if rewritten:
            self._changed("notes")
            self._changed("links")
        return bool(rewritten)

    def apply_sync_note(
        self, note: Note, tags: list[str], manual: list[str], conflict: bool = False
    ) -> None:
        """Write a synced note state wholesale: insert it when this vault doesn't have it,
        overwrite every field when it does. *tags* are all of the note's tags, *manual*
        the ones added by hand (the rest count as written in the text).

        The links and flashcards written in the text are rebuilt from it, and [[Title]] in
        other notes is resolved again when the title changed. The rename is not written
        through to those notes' texts: the device that renamed it did that, and their new
        texts travel as states of their own."""
        _clean_fields(note)  # a peer's state is held to what a save here keeps
        tags = sorted({t for t in (normalize_tag(x) for x in tags if isinstance(x, str)) if t})
        manual_set = {normalize_tag(x) for x in manual if isinstance(x, str)} & set(tags)
        with self.transaction():
            row = self.conn.execute(
                "SELECT title, deleted FROM notes WHERE id = ?", (note.id,)
            ).fetchone()
            old_title = row["title"] if row else ""
            before = self._note_snapshot(note.id)
            self.conn.execute(
                "INSERT INTO notes (id, title, body, url, image, mindmap, created, modified,"
                " deleted, alarm, alarm_fired) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)"
                " ON CONFLICT(id) DO UPDATE SET title = excluded.title, body = excluded.body,"
                " url = excluded.url, image = excluded.image, mindmap = excluded.mindmap,"
                " created = excluded.created, modified = excluded.modified,"
                " deleted = excluded.deleted, alarm = excluded.alarm",
                (
                    note.id,
                    note.title,
                    note.body,
                    note.url,
                    note.image,
                    json.dumps(note.mindmap, ensure_ascii=False) if note.mindmap else None,
                    note.created,
                    note.modified,
                    int(note.deleted),
                    note.alarm,
                ),
            )
            self.conn.execute("DELETE FROM tags WHERE note_id = ?", (note.id,))
            self.conn.executemany(
                "INSERT INTO tags (note_id, tag, source) VALUES (?, ?, ?)",
                [
                    (note.id, t, "manual" if t in manual_set else "inline")
                    for t in sorted(set(tags))
                ],
            )
            if self.has_fts:
                if row is not None:  # a new note has no row to find, by reading them all
                    self.conn.execute("DELETE FROM notes_fts WHERE note_id = ?", (note.id,))
                self.conn.execute(
                    "INSERT INTO notes_fts (note_id, title, body, tags) VALUES (?, ?, ?, ?)",
                    (note.id, note.title, note.body, " ".join(sorted(set(tags)))),
                )
            self._sync_inline_links(note)
            self._sync_inline_cards(note)
            if row is None or fold(old_title.strip()) != fold(note.title.strip()):
                self._resync_references({old_title.strip(), note.title.strip()} - {""}, note.id)
            elif row["deleted"] and not note.deleted:
                self._relink_returned(note.id)
            self._journal_note(note.id, before, flag="conflict" if conflict else "")
        self._changed("notes")
        self._changed("links")

    def _write_note(
        self,
        note: Note,
        touch: bool,
        manual_tags: Iterable[str] | None = None,
        mirror: str = "",
        follow_rename: bool = True,
    ) -> None:
        before = self._note_snapshot(note.id)
        _clean_fields(note)
        inline = set(extract_hashtags(note.body))
        if manual_tags is not None:
            manual = {t for t in (normalize_tag(x) for x in manual_tags) if t}
        else:
            # note.tags holds every tag when read back. A tag stays manual if it was added
            # by hand; one that came from (or is now in) the text stays derived from it, so
            # deleting #tag from the text removes the tag, like inline links and cards.
            source = {
                r["tag"]: r["source"]
                for r in self.conn.execute(
                    "SELECT tag, source FROM tags WHERE note_id = ?", (note.id,)
                )
            }
            manual = {
                t
                for t in (normalize_tag(x) for x in note.tags)
                if t and (source.get(t) == "manual" or (t not in source and t not in inline))
            }
        note.tags = sorted(manual | inline)
        if touch:
            note.modified = utc_now()
        row = self.conn.execute(
            "SELECT title, alarm, alarm_fired, mindmap FROM notes WHERE id = ?", (note.id,)
        ).fetchone()
        if note.mindmap and row and row["mindmap"]:
            self._keep_hidden_notes(note.mindmap, row["mindmap"])
        old_title = row["title"] if row else ""
        fired = int(row["alarm_fired"]) if row and row["alarm"] == note.alarm else 0
        self.conn.execute(
            "UPDATE notes SET title = ?, body = ?, url = ?, image = ?, mindmap = ?, modified = ?,"
            " alarm = ?, alarm_fired = ? WHERE id = ?",
            (
                note.title,
                note.body,
                note.url,
                note.image,
                json.dumps(note.mindmap, ensure_ascii=False) if note.mindmap else None,
                note.modified,
                note.alarm,
                fired,
                note.id,
            ),
        )
        self.conn.execute("DELETE FROM tags WHERE note_id = ?", (note.id,))
        self.conn.executemany(
            "INSERT INTO tags (note_id, tag, source) VALUES (?, ?, ?)",
            [(note.id, t, "manual" if t in manual else "inline") for t in note.tags],
        )
        if self._bulk:
            self._bulk[0].add(note.id)
        elif self.has_fts:
            self.conn.execute("DELETE FROM notes_fts WHERE note_id = ?", (note.id,))
            self.conn.execute(
                "INSERT INTO notes_fts (note_id, title, body, tags) VALUES (?, ?, ?, ?)",
                (note.id, note.title, note.body, " ".join(note.tags)),
            )
        self._sync_inline_links(note, mirror=mirror)
        self._sync_inline_cards(note)
        if fold(old_title.strip()) != fold(note.title.strip()):
            if follow_rename:
                self._retarget_wikilinks(old_title, note)
            self._resync_references({old_title.strip(), note.title.strip()} - {""}, note.id)
        self._journal_note(note.id, before)

    def _resync_references(self, titles: set[str], skip: str = "") -> None:
        """Re-resolve [[Title]] links in other notes after a note is created or renamed: *skip*,
        or many of them when a bulk write ends, each note's text read one time."""
        if self._bulk:
            self._bulk[1].update(titles)
            return
        wanted = {fold(title) for title in titles}
        if not wanted:
            return
        rows = self.conn.execute(
            "SELECT id, body FROM notes WHERE deleted = 0 AND id != ? AND body LIKE '%[[%'",
            (skip,),
        ).fetchall()
        for r in rows:
            links = UNTYPED_WIKILINK_RE.finditer(r["body"])
            if not wanted.isdisjoint(fold(m["target"].strip()) for m in links):
                self._sync_inline_links(Note(id=r["id"], body=r["body"]))

    def _retarget_wikilinks(self, old_title: str, note: Note) -> dict[str, str]:
        """Write a rename through to the references: [[old]] in other notes' texts becomes
        [[new]], so the links they declare survive the rename. (Tags need none of this:
        they live on each note and nowhere else.) A title that wouldn't sit safely inside
        [[…]] is replaced by the note id, which resolves just as well; so is one that another
        note has, and the link then shows which of them it is. Where an older note has the
        old title too, [[old]] led to that one and stays. Returns the new texts."""
        new_title = (note.title or "").strip()
        rewritten: dict[str, str] = {}
        if not new_title or not old_title.strip():
            return rewritten
        owner = self._title_owner(old_title)
        if owner and owner < note.id:
            return rewritten  # [[old]] led there, and still does
        wanted = fold(old_title.strip())
        label = link_alias(self._label(note.id, new_title))
        target = note.id if label or not link_names(new_title) else new_title

        def swap(m: re.Match) -> str:
            whole = m.group(0)
            target_text = m.group("target")
            if fold(target_text.strip()) != wanted:
                return whole
            start = m.start("target") - m.start(0)
            rest = whole[start + len(target_text) :]
            if label and not m.group("alias"):
                rest = f"{rest[:-2].rstrip('|')}|{label}]]"
            return whole[:start] + target + rest

        for row in self.conn.execute(
            "SELECT id, body FROM notes WHERE id != ? AND body LIKE '%[[%'",
            (note.id,),  # the Trash's too
        ).fetchall():
            body = UNTYPED_WIKILINK_RE.sub(swap, row["body"])
            if body != row["body"]:
                before = self._note_snapshot(row["id"])
                self.conn.execute(
                    "UPDATE notes SET body = ?, modified = ? WHERE id = ?",
                    (body, utc_now(), row["id"]),
                )
                if self.has_fts:
                    self.conn.execute(
                        "UPDATE notes_fts SET body = ? WHERE note_id = ?",
                        (body, row["id"]),
                    )
                self._journal_note(row["id"], before)
                rewritten[row["id"]] = body
        return rewritten

    def _row_to_note(self, row: sqlite3.Row, tags: list[str]) -> Note:
        mindmap = None
        if row["mindmap"]:
            try:
                mindmap = sanitize_mindmap(json.loads(row["mindmap"]))
            except (ValueError, TypeError):
                mindmap = None
        return Note(
            id=row["id"],
            title=row["title"],
            body=row["body"],
            url=row["url"],
            image=row["image"],
            tags=tags,
            mindmap=mindmap,
            created=row["created"],
            modified=row["modified"],
            deleted=bool(row["deleted"]),
            alarm=row["alarm"],
        )

    def get_note(self, note_id: str) -> Note | None:
        row = self.conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
        if row is None:
            return None
        tags = [
            r["tag"]
            for r in self.conn.execute(
                "SELECT tag FROM tags WHERE note_id = ? ORDER BY tag", (note_id,)
            )
        ]
        return self._row_to_note(row, tags)

    def all_notes(self, include_deleted: bool = False) -> list[Note]:
        tags: dict[str, list[str]] = defaultdict(list)
        for r in self.conn.execute("SELECT note_id, tag FROM tags ORDER BY tag"):
            tags[r["note_id"]].append(r["tag"])
        sql = "SELECT * FROM notes" + ("" if include_deleted else " WHERE deleted = 0")
        return [
            self._row_to_note(r, tags.get(r["id"], []))
            for r in self.conn.execute(sql + " ORDER BY id")
        ]

    def notes_by_ids(self, ids: Iterable[str]) -> list[Note]:
        wanted = set(ids)
        return [n for n in self.all_notes(include_deleted=True) if n.id in wanted]

    def note_exists(self, note_id: str, include_deleted: bool = False) -> bool:
        sql = "SELECT 1 FROM notes WHERE id = ?" + ("" if include_deleted else " AND deleted = 0")
        return self.conn.execute(sql, (note_id,)).fetchone() is not None

    def count_notes(self, deleted: bool = False) -> int:
        return self.conn.execute(
            "SELECT COUNT(*) FROM notes WHERE deleted = ?", (int(deleted),)
        ).fetchone()[0]

    def titles(self, include_trashed: bool = False) -> dict[str, str]:
        where = "" if include_trashed else " WHERE deleted = 0"
        return {
            r["id"]: r["title"] for r in self.conn.execute("SELECT id, title FROM notes" + where)
        }

    def link_text(self, note_id: str, title: str | None = None) -> str:
        """What to write between [[ and ]] to link to a note (*title*: as typed, where it is
        not saved yet)."""
        if title is None:
            row = self.conn.execute("SELECT title FROM notes WHERE id = ?", (note_id,)).fetchone()
            title = row["title"] if row else ""
        return link_target(title, note_id, self._label(note_id, title))

    def labels(self) -> dict[str, str]:
        """titles(), where one that several notes have also says which of them it is:
        "Imperative (latin)" and "Imperative (spanish)"."""
        shared = [ids for title, ids in self._title_owners().items() if title and len(ids) > 1]
        marks = self._tell_apart(shared)
        titles = self.titles()
        return titles | {
            i: f"{titles[i].strip()} ({mark})" for i, mark in marks.items() if i in titles
        }

    def link_choices(self) -> list[tuple[str, str, str]]:
        """The notes as a list to pick a link from offers them: id, label, and what to write
        between [[ and ]]."""
        labels = self.labels()
        return [
            (i, labels[i], link_target(title, i, labels[i] if labels[i] != title else ""))
            for i, title in self.titles().items()
        ]

    def _label(self, note_id: str, title: str) -> str:
        """*title* with what tells this note from the others that have it, or "" if none has."""
        same = {*self._same_title(title), note_id}
        if not title.strip() or len(same) == 1:
            return ""
        return f"{title.strip()} ({self._tell_apart([same])[note_id]})"

    def _tell_apart(self, groups: Iterable[Iterable[str]]) -> dict[str, str]:
        """What tells the notes of each group apart, by note id: a tag that no other note of
        the group has (of several, the one most used in the vault), or else the date the note
        was created."""
        groups = [sorted(group) for group in groups]
        if not groups:
            return {}
        tags: dict[str, list[str]] = {i: [] for group in groups for i in group}
        used: Counter[str] = Counter()
        for note_id, tag in self.conn.execute("SELECT note_id, tag FROM tags"):
            used[tag] += 1
            if note_id in tags:
                tags[note_id].append(tag)
        marks: dict[str, str] = {}
        for group in groups:
            shared = Counter(t for i in group for t in tags[i])
            for i in group:
                if own := [t for t in tags[i] if shared[t] == 1]:
                    marks[i] = min(own, key=lambda t: (-used[t], t))
            marks |= self._dates_apart([i for i in group if i not in marks])
        return marks

    def _dates_apart(self, ids: list[str]) -> dict[str, str]:
        """The day each note was created, with the time where two share the day, and the
        note's id where that is no help."""
        made: dict[str, str] = {}
        for i in ids:
            row = self.conn.execute("SELECT created FROM notes WHERE id = ?", (i,)).fetchone()
            if row and (when := local_time(row["created"])):
                made[i] = when.isoformat(" ")
        marks = {i: i for i in ids}
        for length in (len("2026-12-23 06:18"), len("2026-12-23")):
            seen = Counter(text[:length] for text in made.values())
            marks |= {i: text[:length] for i, text in made.items() if seen[text[:length]] == 1}
        return marks

    def resolve_title(self, target: str) -> str | None:
        """Note id for a wiki-link target given as an id or a title."""
        target = target.strip()
        if is_valid_note_id(target) and self.note_exists(target):
            return target
        return self._title_owner(target)

    def _title_owner(self, title: str) -> str | None:
        """The note a [[title]] leads to: the oldest of that title."""
        return next(iter(self._same_title(title)), None)

    def _same_title(self, title: str, owners: dict[str, list[str]] | None = None) -> list[str]:
        """The notes [[title]] could mean, oldest first (*owners*: _title_owners(), from one
        who asks about many titles)."""
        owners = self._title_owners() if owners is None else owners
        return owners.get(fold(title.strip()), [])

    def _title_owners(self) -> dict[str, list[str]]:
        """Folded title -> the notes that have it, oldest first, none from the Trash. Read
        once and kept until a title changes, for a preview asks once per link and an import
        once per note."""
        # Changes by other programs; this connection's own are caught by _watch_titles().
        version = self.conn.execute("PRAGMA data_version").fetchone()[0]
        if self._owners is None or self._owners[0] != version:
            owners: dict[str, list[str]] = defaultdict(list)
            for r in self.conn.execute("SELECT id, title FROM notes WHERE deleted = 0 ORDER BY id"):
                owners[fold(r["title"].strip())].append(r["id"])
            self._owners = (version, dict(owners))
        return self._owners[1]

    def _watch_titles(self) -> None:
        """Forget what _title_owners() read as soon as this connection changes a title."""
        self.conn.create_function("forget_titles", 0, self._forget_titles)
        self.conn.executescript(_TITLE_TRIGGERS)

    def _forget_titles(self) -> None:
        self._owners = None

    def notes_from_mindmap(self, root: dict, link_type: str = "related") -> tuple[list[Note], dict]:
        """Turn a mind map's ideas into notes in one step: every node without a note gets
        one (the idea's text as the title), linked to its parent's note with *link_type*.
        Nodes already attached to a note keep it, so running it again creates nothing new;
        a node whose note is in the Trash gets a new one. Returns the created notes, in map
        order, and the map with the notes attached."""
        created: list[Note] = []
        made: dict[str, str] = {}  # node id -> note id, for nodes created here

        def resolve(node: dict) -> str | None:
            if node.get("note") and self.note_exists(node["note"]):
                return node["note"]
            known = made.get(node.get("id", ""))
            if known:
                return known
            title = (node.get("text") or "").strip()[:MAX_TITLE] or _("Untitled")
            note = self.create_note(title, "")
            made[node["id"]] = note.id
            node["note"] = note.id
            created.append(note)
            return note.id

        def walk(node: dict) -> None:
            parent = resolve(node)
            for child in node.get("children", ()):
                child_note = resolve(child)
                if parent and child_note and parent != child_note:
                    self.add_link(parent, child_note, link_type)
                walk(child)

        walk(root)
        return created, root

    def live_mindmap(self, root: dict | None) -> dict | None:
        """A copy of the mind map *root* to show: an idea whose note is in the Trash, or gone,
        shows as an idea without a note (its note comes back with the note)."""
        if not root:
            return root
        root = json.loads(json.dumps(root))
        for node, _depth in mindmap_nodes(root):
            if node.get("note") and not self.note_exists(node["note"]):
                del node["note"]
        return root

    def _keep_hidden_notes(self, root: dict, stored: str) -> None:
        """Give back to the ideas of *root* the notes live_mindmap hid from the editor: an
        idea saved without a note whose stored copy has one in the Trash (or gone) keeps it,
        so restoring that note brings the idea's note back."""
        try:
            old = {n.get("id"): n.get("note") for n, _d in mindmap_nodes(json.loads(stored))}
        except (ValueError, TypeError, AttributeError):
            return
        for node, _depth in mindmap_nodes(root):
            hidden = old.get(node.get("id"))
            if hidden and not node.get("note") and not self.note_exists(hidden):
                node["note"] = hidden

    def mindmap_from_links(self, note_id: str, title: str) -> tuple[dict | None, int]:
        """A mind map of a note's links: the note in the middle, a branch for each kind of
        link, the linked notes on it and, past them, up to six notes each links to. None when
        the note has no links. A map holds MAX_MINDMAP_NODES ideas at most, so the link types
        and the linked notes get room first; the count of notes left out comes back too."""
        links = self.links_from(note_id) + self.links_to(note_id)
        if not links:
            return None, 0
        types = self.link_type_map()
        titles = self.titles()
        root = new_mindmap_node(title or _("Untitled"), note_id)
        groups: dict[str, dict] = {}
        seen = {note_id}
        room = models.MAX_MINDMAP_NODES - 1  # read now, as sanitize_mindmap reads it when saving
        left_out = 0
        linked: list[tuple[dict, list[str]]] = []
        for link in links:
            outgoing = link.src == note_id
            other = link.dst if outgoing else link.src
            lt = types.get(link.type)
            verb = lt.label_for(outgoing) if lt else link.type
            second_level = sorted(self.neighbors(other) - seen - {other})[:6]
            seen.add(other)
            cost = 1 if verb in groups else 2  # a new link type needs its branch too
            if cost > room:
                left_out += 1 + len(second_level)
                continue
            room -= cost
            child = new_mindmap_node(titles.get(other) or _("Untitled"), other)
            groups.setdefault(verb, new_mindmap_node(verb))["children"].append(child)
            linked.append((child, second_level))
        left_out += _second_level(linked, titles, room)
        root["children"] = list(groups.values())
        return root, left_out

    def duplicate_note(self, note_id: str, title: str) -> Note:
        """A copy of a note under *title*: its text, source, tags, picture and mind map, the
        links it makes (#tags and [[links]] in the text come back with the text) and the
        flashcards written by hand. Links to it, its alarm and review history are not copied."""
        original = self.get_note(note_id)
        if original is None:
            raise VaultError(_("That note no longer exists."))
        with self.transaction():
            copy = self.create_note(title, original.body, self.manual_tags(note_id), original.url)
            copy.image, copy.mindmap = original.image, original.mindmap
            self.save_note(copy, manual_tags=self.manual_tags(note_id), touch=False)
            for link in self.links_from(note_id):
                if not link.from_text:
                    self.add_link(copy.id, link.dst, link.type, link.origin)
            for card in self.cards_for(note_id):
                if card.source == "manual":
                    self.save_card(Flashcard(None, copy.id, card.front, card.back, card.kind))
        return copy

    def trash_note(self, note_id: str) -> None:
        with self.transaction():
            before = self._note_snapshot(note_id)
            self.conn.execute(
                "UPDATE notes SET deleted = 1, modified = ? WHERE id = ?", (utc_now(), note_id)
            )
            if before is not None:
                self._journal_note(note_id, before)
        self._changed("notes")

    def restore_note(self, note_id: str) -> None:
        with self.transaction():
            before = self._note_snapshot(note_id)
            self.conn.execute(
                "UPDATE notes SET deleted = 0, modified = ? WHERE id = ?", (utc_now(), note_id)
            )
            if before is not None:
                self._journal_note(note_id, before)
                self._relink_returned(note_id)
        self._changed("notes")

    def _relink_returned(self, note_id: str) -> None:
        """A note is back from the Trash: [[links]] to it, dropped from notes saved while it
        was away, are declared again, and so are its own."""
        note = self.get_note(note_id)
        if note is not None:
            self._sync_inline_links(note)
            self._resync_references({note.title.strip(), note_id} - {""}, note_id)

    def purge_note(self, note_id: str) -> None:
        """Delete a note for good, and its history with it: nothing of its text is kept,
        only a journal row saying that it was purged."""
        with self.transaction():
            exists = self.note_exists(note_id, include_deleted=True)
            self.conn.execute(
                "DELETE FROM changes WHERE status != 'pending'"
                " AND (target = ? OR target LIKE ? OR target LIKE ?)",
                (note_id, f"{note_id}>%", f"%>{note_id}:%"),
            )
            self.conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            if exists:
                self._journal("note.purge", note_id)
            self.conn.execute(
                "DELETE FROM suggestion_feedback WHERE a = ? OR b = ?", (note_id, note_id)
            )
            if self.has_fts:
                self.conn.execute("DELETE FROM notes_fts WHERE note_id = ?", (note_id,))
        self._changed("notes")

    def discard_if_empty(self, note_id: str) -> bool:
        """Delete a note left empty (no title, text, tags, links, mind map, source or
        picture) without a trace: a New note closed without writing anything. True if it
        was."""
        with self.transaction():
            row = self.conn.execute(
                "SELECT title, body, url, image, mindmap FROM notes WHERE id = ?", (note_id,)
            ).fetchone()
            if row is None or any((row[k] or "").strip() for k in row.keys()):
                return False
            if self.conn.execute(
                "SELECT 1 FROM tags WHERE note_id = ? UNION ALL"
                " SELECT 1 FROM links WHERE src = ? OR dst = ? LIMIT 1",
                (note_id, note_id, note_id),
            ).fetchone():
                return False
            self.conn.execute(
                "DELETE FROM changes WHERE status != 'pending' AND (target = ? OR target LIKE ?)",
                (note_id, f"{note_id}>%"),
            )
            self.conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            if self.has_fts:
                self.conn.execute("DELETE FROM notes_fts WHERE note_id = ?", (note_id,))
        self._changed("notes")
        return True

    def empty_trash(self) -> int:
        with self.transaction():  # one write to the disk, not one for every note
            ids = [r["id"] for r in self.conn.execute("SELECT id FROM notes WHERE deleted = 1")]
            for note_id in ids:
                self.purge_note(note_id)
        return len(ids)
