"""Joining a vault that other devices sync through a folder.

The folder's logs are named after the vault they belong to (core.sync), so a vault only
syncs with copies of itself. A phone starts with a vault of its own; to sync with the
desktop it becomes another device of the desktop's vault: it takes that vault's id and
starts its sync state afresh, so the next round sends every note it keeps and brings in
the others'.

What it keeps is the user's choice. *Merge* keeps every note but the starter notes nobody
has changed (the other devices have their own), and gives a new id to a note whose
timestamp id the vault already uses for a different note, so neither is lost. *Replace*
deletes every note for good; the caller keeps a backup first.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from zettelapp.core.models import Flashcard, Note
from zettelapp.core.starter import STARTER_META, fingerprint
from zettelapp.core.sync import (
    LOG_SUFFIX,
    STATE_DIR,
    SYNC_DIR,
    Stamp,
    read_ops,
    separate_if_shared,
)

SYNC_STATES = (STATE_DIR, "sync-wifi")  # the meta prefixes of the folder and Wi-Fi rounds
_ID_FORMAT = "%Y%m%d%H%M%S"


def _logs_by_vault(folder: Path) -> dict[str, list[Path]]:
    logs: dict[str, list[Path]] = {}
    for path in sorted((folder / SYNC_DIR).glob(f"*{LOG_SUFFIX}")):
        vault_id, _, device = path.name.removesuffix(LOG_SUFFIX).rpartition("-")
        if vault_id and device:
            logs.setdefault(vault_id, []).append(path)
    return logs


def _newest_states(logs: list[Path]) -> dict[str, dict]:
    """The newest state of every note the logs hold, by note id."""
    best: dict[str, tuple[tuple, dict]] = {}
    for path in logs:
        for entry in read_ops(path)[0]:
            try:
                order = Stamp.from_list(entry["stamp"]).order()
                state = entry["note"]
                note_id = state["id"]
            except (KeyError, TypeError, ValueError):
                continue
            if note_id not in best or order > best[note_id][0]:
                best[note_id] = (order, state)
    return {note_id: state for note_id, (_, state) in best.items()}


def folder_vaults(folder: Path) -> dict[str, dict[str, int]]:
    """The vaults that sync through *folder*: for each vault id, how many devices write
    there and how many notes (not in the Trash) their logs add up to."""
    vaults = {}
    for vault_id, logs in _logs_by_vault(folder).items():
        states = _newest_states(logs)
        notes = sum(1 for state in states.values() if not state.get("deleted"))
        vaults[vault_id] = {"devices": len(logs), "notes": notes}
    return vaults


def untouched_starter_notes(vault) -> set[str]:
    """The starter notes still as they were written: not edited, trashed or synced over."""
    try:
        written = json.loads(vault.get_meta(STARTER_META) or "{}")
    except ValueError:
        return set()
    untouched = set()
    for note_id, said in written.items() if isinstance(written, dict) else ():
        note = vault.get_note(note_id)
        if note is not None and not note.deleted and fingerprint(note) == said:
            untouched.add(note_id)
    return untouched


def own_notes(vault) -> int:
    """How many notes joining another vault would have to merge or replace."""
    starter = untouched_starter_notes(vault)
    return sum(1 for note in vault.all_notes(include_deleted=True) if note.id not in starter)


def _free_id(vault, taken: set[str], after: str) -> str:
    """A timestamp id unused here and in the vault being joined, from *after* on."""
    try:
        when = datetime.strptime(after, _ID_FORMAT)
    except ValueError:
        when = datetime.now().replace(microsecond=0)
    candidate = vault.new_note_id(when)
    while candidate in taken:
        when = datetime.strptime(candidate, _ID_FORMAT) + timedelta(seconds=1)
        candidate = vault.new_note_id(when)
    return candidate


def _renumber(vault, note: Note, new_id: str) -> None:
    """Move *note* to *new_id*: its text, tags, picture, mind map and alarm, the links and
    flashcards made by hand (those written in the text come back with the text)."""
    manual = vault.manual_tags(note.id)
    links = [link for link in vault.links_from(note.id) if not link.from_text]
    cards = [card for card in vault.cards_for(note.id) if card.source == "manual"]
    vault.purge_note(note.id)
    moved = vault.create_note(note.title, note.body, manual, note.url, new_id, note.created)
    moved.image, moved.mindmap, moved.alarm = note.image, note.mindmap, note.alarm
    vault.save_note(moved, manual_tags=manual, touch=False)
    for link in links:
        vault.add_link(new_id, link.dst, link.type, link.origin)
    for card in cards:
        vault.save_card(Flashcard(None, new_id, card.front, card.back, card.kind))
    if note.deleted:
        vault.trash_note(new_id)


def join_vault(vault, vault_id: str, folder: Path, replace: bool = False) -> dict[str, int]:
    """Make *vault* another device of the vault *vault_id* that syncs through *folder*
    (see the module's note on what is kept). How many notes were removed and renumbered."""
    taken = set(_newest_states(_logs_by_vault(folder).get(vault_id, [])))
    starter = set() if replace else untouched_starter_notes(vault)
    separate_if_shared(vault, vault_id, folder)
    removed = renumbered = 0
    with vault.transaction():
        for note in vault.all_notes(include_deleted=True):
            if replace or note.id in starter:
                vault.purge_note(note.id)
                removed += 1
            elif note.id in taken:
                _renumber(vault, note, _free_id(vault, taken, note.id))
                renumbered += 1
        vault._set_meta("vault_id", vault_id)
        vault._set_meta(STARTER_META, "")
        for state in SYNC_STATES:
            for key in ("stamps", "exported", "cursors"):
                vault._set_meta(f"{state}/{key}", "")
    return {"removed": removed, "renumbered": renumbered}
