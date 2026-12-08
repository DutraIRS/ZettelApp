"""Review data (zettelapp/core/vault/review.py): flashcards, their spaced-repetition state, and
what the user said about suggested links."""

from datetime import date, timedelta

from zettelapp.core.models import Flashcard, ReviewState
from zettelapp.core.quiz import schedule


def test_a_card_by_hand_is_saved_edited_and_deleted(vault):
    note = vault.create_note("Note")
    card = vault.save_card(Flashcard(None, note.id, "Q?", "A.", kind="odd"))
    assert card.id is not None and card.kind == "basic"  # an unknown kind is stored as basic
    card.back = "Another answer"
    vault.save_card(card)
    assert [(c.front, c.back, c.source) for c in vault.cards_for(note.id)] == [
        ("Q?", "Another answer", "manual")
    ]
    assert vault.card_counts() == {note.id: 1}
    vault.delete_card(card.id)
    assert vault.cards_for(note.id) == []
    assert vault.card_counts() == {}


def test_cards_by_hand_come_before_those_written_in_the_text(vault):
    note = vault.create_note("Note", "Q: Written?\nA: In the text.")
    vault.save_card(Flashcard(None, note.id, "By hand?", "Yes."))
    assert [(c.front, c.source) for c in vault.cards_for(note.id)] == [
        ("By hand?", "manual"),
        ("Written?", "inline"),
    ]
    note.body = "Q: Written?\nA: Answered again."
    vault.save_note(note)
    assert [c.back for c in vault.cards_for(note.id) if c.source == "inline"] == ["Answered again."]


def test_a_card_remembers_its_anki_note(vault):
    note = vault.create_note("Note")
    card = vault.save_card(Flashcard(None, note.id, "Q?", "A."))
    vault.set_anki_note_id(card.id, 1234)
    assert vault.cards_for(note.id)[0].anki_note_id == 1234


def test_a_card_is_due_until_reviewed_and_again_when_its_day_comes(vault):
    note = vault.create_note("Note")
    card = vault.save_card(Flashcard(None, note.id, "Q?", "A."))
    assert vault.review_state(card.id) == ReviewState(card.id)  # never reviewed
    assert [c.id for c in vault.due_cards()] == [card.id]
    later = date.today() + timedelta(days=3)
    vault.save_review(ReviewState(card.id, 2.6, 3, 1, 0, later.isoformat()))
    assert vault.review_state(card.id) == ReviewState(card.id, 2.6, 3, 1, 0, later.isoformat())
    assert vault.due_cards() == []
    assert [c.id for c in vault.due_cards(today=later)] == [card.id]


def test_cards_of_notes_in_the_trash_are_left_out(vault):
    kept, gone = vault.create_note("Kept"), vault.create_note("Gone")
    vault.save_card(Flashcard(None, kept.id, "Kept?", ""))
    vault.save_card(Flashcard(None, gone.id, "Gone?", ""))
    vault.trash_note(gone.id)
    assert [c.front for c in vault.cards_for_notes()] == ["Kept?"]
    assert [c.front for c in vault.cards_for_notes([gone.id])] == []
    assert [c.front for c in vault.due_cards()] == ["Kept?"]


def test_feedback_on_a_suggested_link_is_one_verdict_per_pair(vault):
    vault.record_feedback("b", "a", 1)
    vault.record_feedback("a", "b", 0)  # the same pair either way round: the last word counts
    vault.record_feedback("c", "d", 5)  # any true value counts as yes
    assert vault.feedback() == {("a", "b"): 0, ("c", "d"): 1}
    vault.reset_feedback()
    assert vault.feedback() == {}


def test_grading_a_card_that_is_gone_changes_nothing(vault):
    note = vault.create_note("Note", "Q: Old?\nA: One.")
    [card] = vault.cards_for(note.id)
    note.body = "Q: New?\nA: One."
    vault.save_note(note)  # the question was reworded: another card now
    vault.save_review(ReviewState(card.id, reps=1, due="2026-01-01"))
    [new] = vault.cards_for(note.id)
    assert vault.review_state(new.id) == ReviewState(new.id)


def test_a_card_found_easy_again_and_again_stays_schedulable():
    state = ReviewState(1)
    for _round in range(60):
        state = schedule(state, "easy", today=date(2026, 12, 8))
    assert state.interval == 36500 and state.due == "2126-11-14"
