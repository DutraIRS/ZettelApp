"""Tags and the tag ontology: the tags on notes, and the optional relationships between tags
(parent, synonym, related) that filters follow."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from zettelapp.core.models import TAG_RELATION_TYPES, TagGraph, TagRelationship
from zettelapp.core.textutil import fold, normalize_tag
from zettelapp.core.vault.base import VaultBase, VaultError
from zettelapp.i18n import _


class TagsMixin(VaultBase):
    """Reading the tags on notes, and keeping the tag ontology."""

    # --- tags -------------------------------------------------------------

    def manual_tags(self, note_id: str) -> list[str]:
        """The note's tags that were added by hand rather than written as #tags in its text."""
        return [
            r["tag"]
            for r in self.conn.execute(
                "SELECT tag FROM tags WHERE note_id = ? AND source = 'manual' ORDER BY tag",
                (note_id,),
            )
        ]

    def all_tags(self) -> list[tuple[str, int]]:
        return [
            (r["tag"], r["n"])
            for r in self.conn.execute(
                # Not a join: the Trash is small, and every tag row would look its note up.
                "SELECT tag, COUNT(*) AS n FROM tags "
                "WHERE note_id NOT IN (SELECT id FROM notes WHERE deleted = 1) "
                "GROUP BY tag ORDER BY tag"
            )
        ]

    def notes_by_tag(self, include_deleted: bool = True) -> dict[str, set[str]]:
        """The notes under each tag; a tag also holds its nested tags' notes, so "math" has
        those of "math/algebra"."""
        sql = "SELECT t.note_id, t.tag FROM tags t"
        if not include_deleted:
            sql += " JOIN notes n ON n.id = t.note_id WHERE n.deleted = 0"
        notes: dict[str, set[str]] = defaultdict(set)
        for r in self.conn.execute(sql):
            parts = r["tag"].split("/")
            for depth in range(1, len(parts) + 1):
                notes["/".join(parts[:depth])].add(r["note_id"])
        return notes

    def notes_with_tags(
        self,
        tags: Iterable[str],
        match_all: bool = True,
        include_related: bool = False,
    ) -> set[str]:
        """Notes filed under the tags, or under what they cover in the tag ontology."""
        wanted = [t for t in map(normalize_tag, tags) if t]
        if not wanted:
            return set()
        notes = self.notes_by_tag()
        graph = self.tag_graph()
        sets = [
            set().union(*(notes.get(name, ()) for name in graph.expand(tag, include_related)))
            for tag in wanted
        ]
        return set.intersection(*sets) if match_all else set.union(*sets)

    def tag_filter_counts(self, include_related: bool = False) -> list[tuple[str, int]]:
        """Each tag or ontology concept that finds live notes, with how many a filter on it
        shows: its own, its nested tags' and those the ontology adds."""
        notes = self.notes_by_tag(include_deleted=False)
        graph = self.tag_graph()
        counts = (
            (name, set().union(*(notes.get(t, ()) for t in graph.expand(name, include_related))))
            for name in self.all_tag_names()
        )
        return [(name, len(found)) for name, found in counts if found]

    # --- tag ontology -----------------------------------------------------

    def all_tag_names(self) -> list[str]:
        """Tags on notes and concepts that exist only in the ontology, in display order."""
        names = {r["tag"] for r in self.conn.execute("SELECT tag FROM tags")}
        names.update(
            r["name"]
            for r in self.conn.execute(
                "SELECT source AS name FROM tag_relationships "
                "UNION SELECT target FROM tag_relationships"
            )
        )
        return sorted(names, key=fold)

    def tag_relationships(self) -> list[TagRelationship]:
        return [
            TagRelationship(r["source"], r["target"], r["relation_type"])
            for r in self.conn.execute(
                "SELECT source, target, relation_type FROM tag_relationships "
                "ORDER BY source, target, relation_type"
            )
        ]

    def tag_graph(self) -> TagGraph:
        return TagGraph(self.tag_relationships())

    def _relationship_key(self, source: str, target: str, relation_type: str) -> tuple[str, str]:
        if relation_type not in TAG_RELATION_TYPES:
            raise VaultError(_("Unknown tag relationship type."))
        source, target = normalize_tag(source), normalize_tag(target)
        # Synonyms and related tags have no direction: each pair is stored one way only.
        return (source, target) if relation_type == "parent" else tuple(sorted((source, target)))

    def add_tag_relationship(self, source: str, target: str, relation_type: str) -> TagRelationship:
        source, target = self._relationship_key(source, target, relation_type)
        if not source or not target or source == target:
            raise VaultError(_("Enter two different tags."))
        if relation_type == "parent" and source in self.tag_graph().descendants(target):
            raise VaultError(_("That parent relationship would create a cycle."))
        with self.transaction():
            self.conn.execute(
                "INSERT OR IGNORE INTO tag_relationships (source, target, relation_type) "
                "VALUES (?, ?, ?)",
                (source, target, relation_type),
            )
        self._changed("tags")
        return TagRelationship(source, target, relation_type)

    def remove_tag_relationship(self, source: str, target: str, relation_type: str) -> None:
        source, target = self._relationship_key(source, target, relation_type)
        with self.transaction():
            self.conn.execute(
                "DELETE FROM tag_relationships "
                "WHERE source = ? AND target = ? AND relation_type = ?",
                (source, target, relation_type),
            )
        self._changed("tags")
