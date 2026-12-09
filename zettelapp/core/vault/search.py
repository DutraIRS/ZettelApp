"""Search: finding notes by words and `tag:name` filters, through the full-text index when
SQLite has one and LIKE when it hasn't."""

from __future__ import annotations

import re

from zettelapp.core.textutil import normalize_tag
from zettelapp.core.vault.base import VaultBase, _like_escape

# The full-text index only finds a word from its start. These scripts write words with no
# space between them (Chinese, Japanese), or carry the article and other particles on the
# front or back of a word (Korean, Arabic, Hebrew): there, look inside the text instead.
_INSIDE_WORDS_RE = re.compile(
    r"[\u0590-\u05ff\u0600-\u06ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]"
)


def split_query(query: str) -> tuple[str, list[str]]:
    """A search query's words and its `tag:name` filters."""
    tags = [normalize_tag(t) for t in re.findall(r"(?:^|\s)tag:(\S+)", query)]
    return " ".join(re.sub(r"(?:^|\s)tag:\S+", " ", query).split()), tags


class SearchMixin(VaultBase):
    """Searching the notes, and rebuilding the full-text index."""

    def search(
        self,
        query: str,
        include_deleted: bool = False,
        include_related_tags: bool = False,
    ) -> list[str]:
        """Ids of notes matching *query*; supports `tag:name` filters."""
        text, tag_filters = split_query(query)
        words = re.findall(r"\w+", text)
        tokens = words or ([text] if text else [])  # punctuation alone ("->"): as written
        deleted_clause = "" if include_deleted else " AND n.deleted = 0"
        if not tokens:
            ids = [
                r["id"]
                for r in self.conn.execute(
                    "SELECT id FROM notes n WHERE 1 = 1"
                    + deleted_clause
                    + " ORDER BY modified DESC"
                )
            ]
        elif words and self.has_fts and not _INSIDE_WORDS_RE.search(text):
            match = " ".join(f'"{t}"*' for t in tokens)
            ids = [
                r["note_id"]
                for r in self.conn.execute(
                    "SELECT f.note_id FROM notes_fts f JOIN notes n ON n.id = f.note_id "
                    "WHERE notes_fts MATCH ?"
                    + deleted_clause
                    + " ORDER BY bm25(notes_fts, 0.0, 6.0, 1.0, 3.0)",
                    (match,),
                )
            ]
        else:
            sql = "SELECT id FROM notes n WHERE 1 = 1" + deleted_clause
            params: list[str] = []
            for t in tokens:
                like = "%" + _like_escape(t) + "%"
                sql += (
                    " AND (n.title LIKE ? ESCAPE '\\' OR n.body LIKE ? ESCAPE '\\' OR EXISTS "
                    "(SELECT 1 FROM tags t WHERE t.note_id = n.id AND t.tag LIKE ? ESCAPE '\\'))"
                )
                params += [like, like, like]
            ids = [r["id"] for r in self.conn.execute(sql + " ORDER BY modified DESC", params)]
        if tag_filters:
            tagged = self.notes_with_tags(tag_filters, include_related=include_related_tags)
            ids = [i for i in ids if i in tagged]
        return ids

    def rebuild_search_index(self) -> None:
        """Recreate the full-text index from the notes."""
        if not self.has_fts:
            return
        with self.transaction():
            self.conn.execute("DELETE FROM notes_fts")
            self.conn.execute(
                "INSERT INTO notes_fts (note_id, title, body, tags) "
                "SELECT n.id, n.title, n.body, "
                "COALESCE((SELECT group_concat(tag, ' ') FROM tags WHERE note_id = n.id), '') "
                "FROM notes n"
            )
