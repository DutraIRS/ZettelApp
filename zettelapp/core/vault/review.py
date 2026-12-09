"""Review data: what the user reviews and how it went. Flashcards (by hand or written in a
note's text), their spaced-repetition state, and the verdicts on suggested links."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from datetime import date

from zettelapp.core.models import Flashcard, Note, ReviewState, utc_now
from zettelapp.core.textutil import extract_inline_cards
from zettelapp.core.vault.base import VaultBase


def _pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a <= b else (b, a)


class ReviewMixin(VaultBase):
    """Flashcards, their review state, and the feedback on link suggestions."""

    # --- flashcards -------------------------------------------------------

    @staticmethod
    def _row_to_card(r: sqlite3.Row) -> Flashcard:
        return Flashcard(
            r["id"], r["note_id"], r["front"], r["back"], r["kind"], r["source"], r["anki_note_id"]
        )

    def cards_for(self, note_id: str) -> list[Flashcard]:
        return [
            self._row_to_card(r)
            for r in self.conn.execute(
                "SELECT * FROM flashcards WHERE note_id = ? ORDER BY source DESC, id", (note_id,)
            )
        ]

    def cards_for_notes(self, note_ids: Iterable[str] | None = None) -> list[Flashcard]:
        rows = self.conn.execute(
            "SELECT c.* FROM flashcards c JOIN notes n ON n.id = c.note_id WHERE "
            "n.deleted = 0 ORDER BY c.note_id, c.id"
        )
        wanted = None if note_ids is None else set(note_ids)
        return [self._row_to_card(r) for r in rows if wanted is None or r["note_id"] in wanted]

    def card_counts(self) -> dict[str, int]:
        return {
            r["note_id"]: r["n"]
            for r in self.conn.execute(
                "SELECT note_id, COUNT(*) AS n FROM flashcards GROUP BY note_id"
            )
        }

    def save_card(self, card: Flashcard) -> Flashcard:
        card.kind = "cloze" if card.kind == "cloze" else "basic"
        with self.transaction():
            if card.id is None:
                cur = self.conn.execute(
                    "INSERT INTO flashcards (note_id, front, back, kind, source) VALUES "
                    "(?, ?, ?, ?, ?)",
                    (card.note_id, card.front, card.back, card.kind, card.source),
                )
                card.id = cur.lastrowid
            else:
                self.conn.execute(
                    "UPDATE flashcards SET front = ?, back = ?, kind = ? WHERE id = ?",
                    (card.front, card.back, card.kind, card.id),
                )
        self._changed("cards")
        return card

    def delete_card(self, card_id: int) -> None:
        with self.transaction():
            self.conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))
        self._changed("cards")

    def set_anki_note_id(self, card_id: int, anki_note_id: int | None) -> None:
        with self.transaction():
            self.conn.execute(
                "UPDATE flashcards SET anki_note_id = ? WHERE id = ?", (anki_note_id, card_id)
            )

    def _sync_inline_cards(self, note: Note) -> None:
        found = {(c.kind, c.front): c.back for c in extract_inline_cards(note.body)}
        existing = {
            (r["kind"], r["front"]): (r["id"], r["back"])
            for r in self.conn.execute(
                "SELECT id, kind, front, back FROM flashcards WHERE note_id = ? AND "
                "source = 'inline'",
                (note.id,),
            )
        }
        for key, (card_id, back) in existing.items():
            if key not in found:
                self.conn.execute("DELETE FROM flashcards WHERE id = ?", (card_id,))
            elif found[key] != back:
                self.conn.execute(
                    "UPDATE flashcards SET back = ? WHERE id = ?", (found[key], card_id)
                )
        for (kind, front), back in found.items():
            if (kind, front) not in existing:
                self.conn.execute(
                    "INSERT INTO flashcards (note_id, front, back, kind, source) VALUES "
                    "(?, ?, ?, ?, 'inline')",
                    (note.id, front, back, kind),
                )

    # --- spaced repetition state -----------------------------------------

    def review_state(self, card_id: int) -> ReviewState:
        r = self.conn.execute("SELECT * FROM reviews WHERE card_id = ?", (card_id,)).fetchone()
        if r is None:
            return ReviewState(card_id)
        return ReviewState(card_id, r["ease"], r["interval"], r["reps"], r["lapses"], r["due"])

    def save_review(self, state: ReviewState) -> None:
        """Record how a review went. A card that is gone meanwhile (deleted, or its question
        reworded in the note) is left alone."""
        values = (state.card_id, state.ease, state.interval, state.reps, state.lapses, state.due)
        with self.transaction():
            self.conn.execute(
                "INSERT OR REPLACE INTO reviews (card_id, ease, interval, reps, lapses, due) "
                "SELECT ?, ?, ?, ?, ?, ? WHERE EXISTS (SELECT 1 FROM flashcards WHERE id = ?)",
                (*values, state.card_id),
            )
        self._changed("reviews")

    def due_cards(
        self, today: date | None = None, note_ids: Iterable[str] | None = None
    ) -> list[Flashcard]:
        today_s = (today or date.today()).isoformat()
        due_ids = {
            r["id"]
            for r in self.conn.execute(
                "SELECT c.id FROM flashcards c LEFT JOIN reviews r ON r.card_id = c.id "
                "WHERE r.card_id IS NULL OR r.due <= ?",
                (today_s,),
            )
        }
        return [c for c in self.cards_for_notes(note_ids) if c.id in due_ids]

    # --- link-suggestion feedback ----------------------------------------

    def record_feedback(self, a: str, b: str, label: int) -> None:
        a, b = _pair(a, b)
        with self.transaction():
            self.conn.execute(
                "INSERT OR REPLACE INTO suggestion_feedback (a, b, label, created) "
                "VALUES (?, ?, ?, ?)",
                (a, b, int(bool(label)), utc_now()),
            )
        self._changed("feedback")

    def feedback(self) -> dict[tuple[str, str], int]:
        return {
            (r["a"], r["b"]): r["label"]
            for r in self.conn.execute("SELECT a, b, label FROM suggestion_feedback")
        }

    def reset_feedback(self) -> None:
        with self.transaction():
            self.conn.execute("DELETE FROM suggestion_feedback")
        self._changed("feedback")
