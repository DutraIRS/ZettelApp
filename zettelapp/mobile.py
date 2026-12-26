"""Qt-free facade over the core, for the Android app (Chaquopy calls this).

The Android app is a native Kotlin/Compose shell over the same core the desktop app uses:
storage, search, rendering, scheduling, the graph layout and the link suggester. Kotlin
calls one function, :func:`call`, with a method name and JSON arguments, and gets JSON back:
``{"ok": result}`` or ``{"error": message}``. One call crosses the JNI boundary once (asking
a Python dict for each of its keys from Kotlin would cross it per key), and every failure
comes back the same way, translated, instead of as an exception in Kotlin.

The methods live on :class:`Session`, which holds the open vault and the caches that belong
to it (graph layout, link suggester). The app keeps one session for its whole process; the
tests make their own. Everything runs on the one thread the app reserves for Python, since
SQLite connections must stay on the thread that opened them.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import sqlite3
import threading
import uuid
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, NamedTuple
from urllib.parse import quote

from zettelapp import APP_NAME, __version__, i18n, settings
from zettelapp.core import type_names
from zettelapp.core.activity import RESTORED_FIELDS, describe, is_conflict, version_label, who
from zettelapp.core.adaptive import FeedbackModel
from zettelapp.core.graph_view import MAX_GROUP_COLORS
from zettelapp.core.models import Flashcard, LinkType, Note, link_type_tokens
from zettelapp.core.security import UnsafeInputError, normalize_source_url, normalize_web_url
from zettelapp.core.storage import Vault, VaultError, split_query
from zettelapp.core.textutil import (
    Snippets,
    fold,
    normalize_tag,
    picker_key,
    picture_names,
    slugify_type,
    strip_markdown,
    utf16_offsets,
)
from zettelapp.i18n import N_, _
from zettelapp.paths import documents_dir, local_data_dir

if TYPE_CHECKING:
    from zettelapp.core.wifi_sync import PairResult

GRAPH_COLOURS = ("tag", "kmeans", "hierarchical", "none")  # what the graph's colours tell


class GraphOptions(NamedTuple):
    """How the graph is coloured and laid out (part of its layout's cache key)."""

    color_by: str
    k: int  # clusters wanted; 0 picks the best
    overlap: bool
    group: bool
    dims: int
    ungrouped: frozenset[str]


log = logging.getLogger(__name__)

# The reading view (an Android WebView) loads pictures from this address; the app serves it
# from the vault's assets folder and nothing else (androidx.webkit's WebViewAssetLoader).
ASSET_BASE = "https://appassets.androidplatform.net/vault-assets/"
ORPHANS_SHOWN = 30  # Insights' notes waiting for a link: the rest are counted
# A phone is read at arm's length in a narrow column: its reading view is roomier than the
# desktop's until the user chooses otherwise.
_PHONE_DEFAULTS = {settings.PREVIEW_LINE_SPACING: 160, settings.PREVIEW_PARAGRAPH_SPACING: 80}
# The answer effort Claude may take (core.llm.EFFORTS), as the desktop's AI page names it.
_EFFORT_LABELS = {
    "low": N_("Low"),
    "medium": N_("Medium"),
    "high": N_("High"),
    "xhigh": N_("Extra high"),
    "max": N_("Max"),
}
_LEGACY_PREF = "mobile-vault.json"  # where versions before 1.5 remembered the vault
API: dict[str, Callable[..., Any]] = {}


def _setting(key: str) -> Any:
    """A setting as the phone sees it: its own default where it has one."""
    return settings.get(key, _PHONE_DEFAULTS.get(key))


def api(method: Callable[..., Any]) -> Callable[..., Any]:
    """Make a Session method callable from Kotlin by its name."""
    API[method.__name__] = method
    return method


class Session:
    """The open vault and what is computed from it, for one Android process."""

    def __init__(self, folder: Path | None = None) -> None:
        self.folder = folder
        self._vault: Vault | None = None
        self._layouts: dict[tuple, dict[str, tuple[float, ...]]] = {}
        self._groups: tuple | None = None  # (what they are of, the graph's groups)
        self._seed = 1  # Recompute layout starts the next one elsewhere
        self._suggester: Any = None
        self._suggester_key: tuple | None = None
        self._meaning: tuple[int, Any] | None = None  # (vault generation, MeaningIndex)
        self._analyses: dict[str, tuple] = {}  # see _until_changed
        # Remembered per note, so that a reload of the list works out only what changed.
        self._snippets = Snippets()
        self._words: dict = {}  # embed_notes()'s memory for the meaning index
        self._signals: dict[
            str, dict[str, float]
        ] = {}  # why each result of the last search was found
        self._quest: tuple[str, Any] | None = None  # the chapter being played and its first probe
        self._asks: dict[str, _Ask] = {}
        self._wifi: _Wifi | None = None
        self._wifi_exchanged: tuple[dict, str] = ({}, "")  # for wifi_merge
        self._anki: tuple[str, Any] | None = None  # (path, AnkiPackage), see anki_summary

    # --- the vault ----------------------------------------------------------

    @property
    def vault(self) -> Vault:
        if self._vault is None:
            self._vault = self._open()
        return self._vault

    def _candidates(self) -> list[Path]:
        if self.folder is not None:
            return [self.folder]
        folders = [documents_dir() / APP_NAME]
        saved = settings.get(settings.LAST_VAULT, "") or _legacy_vault_choice()
        if saved and Path(saved) not in folders:
            folders.insert(0, Path(saved))
        return folders

    def _open(self) -> Vault:
        errors: list[str] = []
        for folder in self._candidates():
            try:
                fresh = not Vault.is_vault(folder)
                vault = Vault.open(folder, create=True)
            except (OSError, RuntimeError, sqlite3.Error) as exc:
                errors.append(f"{folder}: {exc}")
                continue
            if fresh:  # like the desktop app: only a vault being created, not an emptied one
                seed_new_vault(vault)
            settings.put(settings.LAST_VAULT, str(folder))
            self.folder = folder
            return vault
        raise VaultError(_("Could not open vault") + " (" + "; ".join(errors) + ")")

    def close(self) -> None:
        self.wifi_stop()
        if self._vault is not None:
            self._vault.close()
            self._vault = None
        self._layouts.clear()
        self._groups = None
        self._suggester = self._suggester_key = None

    # --- the adventure --------------------------------------------------------

    @api
    def quest(self) -> dict:
        """The Lost Prince of the Archive in the interface language, with the phone's tasks and
        hints, its illustrations (paths, "" when missing) and where the reader is in it."""
        from zettelapp.core import quest
        from zettelapp.core.starter import QUEST_TITLE

        pictures = Path(__file__).parent / "resources" / "quest"

        def image(name: str) -> str:
            path = pictures / f"{name}.png"
            return str(path) if path.is_file() else ""

        return {
            "title": _(QUEST_TITLE),
            "prologue": quest.lines(quest.PROLOGUE),
            "prologue_image": image("prologue"),
            "finale": quest.lines(quest.TOUCH_FINALE),
            "finale_image": image("finale"),
            "chapters": [
                {
                    "key": c.key,
                    "title": _(c.title),
                    "story": quest.lines(c.story),
                    "task": _(c.touch_task or c.task).format(example=quest.example(c.key)),
                    "hint": _(c.touch_hint or c.hint),
                    "clue": quest.lines(c.clue),
                    "page": c.page,
                    "image": image(c.key),
                }
                for c in quest.CHAPTERS
            ],
            "state": settings.get(settings.QUEST_STATE) or "",
            "chapter": settings.get(settings.QUEST_CHAPTER) or "",
            "clues": [
                k for k in settings.get_list(settings.QUEST_CLUES) if k in quest.CHAPTER_KEYS
            ],
        }

    def _quest_probe(self, key: str) -> Any:
        from zettelapp.core.quest import CHAPTERS

        chapter = next((c for c in CHAPTERS if c.key == key), None)
        if chapter is None:
            raise ValueError(f"no chapter {key!r}")
        if chapter.probe is None:
            return None  # a page: the app sees it opened
        try:
            return chapter.probe(self.vault)
        except Exception:  # noqa: BLE001 - the adventure must never break the app
            return None

    @api
    def quest_begin(self, key: str) -> dict:
        """Chapter *key* starts now: what the vault holds is what doing its task changes."""
        self._quest = (key, self._quest_probe(key))
        return {}

    @api
    def quest_check(self, key: str) -> dict:
        """Has the reader done what chapter *key* asks since it began?"""
        from zettelapp.core.quest import CHAPTERS

        if self._quest is None or self._quest[0] != key or self._quest[1] is None:
            self.quest_begin(key)  # the app started again since: from now on
            return {"solved": False}
        now = self._quest_probe(key)
        chapter = next(c for c in CHAPTERS if c.key == key)
        try:
            solved = now is not None and bool(chapter.solved(self._quest[1], now))
        except Exception:  # noqa: BLE001 - the adventure must never break the app
            solved = False
        return {"solved": solved}

    # --- several vaults ------------------------------------------------------

    def _vault_folders(self) -> list[Path]:
        """The vaults the app can open: the folders in its Documents that hold one, by name,
        and the open one wherever it is."""
        home = documents_dir()
        found = []
        if home.is_dir():
            found = sorted(
                (p for p in home.iterdir() if p.is_dir() and Vault.is_vault(p)),
                key=lambda p: p.name.casefold(),
            )
        current = self.vault.folder.resolve()
        if all(p.resolve() != current for p in found):
            found.insert(0, self.vault.folder)
        return found

    @api
    def list_vaults(self) -> list[dict]:
        current = self.vault.folder.resolve()
        return [
            {"name": p.name, "path": str(p), "current": p.resolve() == current}
            for p in self._vault_folders()
        ]

    @api
    def new_vault(self, name: str) -> dict:
        """A new vault (with the starter notes, as the desktop makes one), opened."""
        from zettelapp.core.security import safe_filename

        clean = safe_filename(name.strip(), default="")
        if not clean or clean.startswith("."):
            raise UnsafeInputError(_("Enter a name for the vault."))
        folder = documents_dir() / clean
        if folder.exists():
            raise VaultError(_("A vault with that name already exists."))
        return self._switch(folder)

    @api
    def open_vault(self, path: str) -> dict:
        """Open another of the app's vaults; the app then starts again on it."""
        wanted = Path(path).resolve()
        for folder in self._vault_folders():
            if folder.resolve() == wanted:
                return self._switch(folder)
        raise ValueError("not one of the app's vaults")

    def _switch(self, folder: Path) -> dict:
        before = self.folder
        self.close()
        self._meaning = None
        self._snippets, self._words = Snippets(), {}
        self._signals = {}
        self._quest = None
        self.folder = folder
        try:
            vault = self.vault
        except VaultError:
            self.folder = before  # the vault that was open stays open
            raise
        return {"vault": str(vault.folder), "vault_name": vault.name}

    # --- start-up and preferences -------------------------------------------

    @api
    def start(self, language: str = "system", system_language: str = "en") -> dict:
        """Load the interface language and open the vault: the app's first call."""
        code = i18n.load(i18n.resolve(language, system_language))
        vault = self.vault
        self._daily_backup()
        return {
            "app": APP_NAME,
            "version": __version__,
            "language": code,
            "rtl": i18n.is_right_to_left(),
            "vault": str(vault.folder),
            "vault_name": vault.name,
            "assets": str(vault.assets_dir),
            "notes": vault.count_notes(),
        }

    @api
    def status(self) -> dict:
        vault = self._vault
        return {
            "app": APP_NAME,
            "version": __version__,
            "vault": str(vault.folder) if vault else "",
            "notes": vault.count_notes() if vault else 0,
        }

    @api
    def get_settings(self, keys: list[str]) -> dict:
        return {key: _setting(key) for key in keys}

    @api
    def put_setting(self, key: str, value: Any) -> dict:
        settings.put(key, value)
        if key.startswith("suggest/"):
            self._suggester = self._suggester_key = None
        return {"ok": True}

    # --- notes --------------------------------------------------------------

    def _row(
        self, note: Note, links: dict[str, int], cards: dict[str, int], text: str = ""
    ) -> dict:
        return {
            "id": note.id,
            "title": note.display_title,
            "snippet": self._snippets.around(note.id, note.body, text),
            "tags": note.tags,
            "created": note.created,
            "modified": note.modified,
            "links": links.get(note.id, 0),
            "cards": cards.get(note.id, 0),
            "image": note.image,
            "alarm": bool(note.alarm),
            "meaning": False,
        }

    def _counts(self) -> tuple[dict[str, int], dict[str, int]]:
        links: dict[str, int] = {}
        for link in self.vault.all_links():
            links[link.src] = links.get(link.src, 0) + 1
            links[link.dst] = links.get(link.dst, 0) + 1
        return links, self.vault.card_counts()

    @api
    def list_notes(
        self,
        query: str = "",
        tags: list[str] | None = None,
        match_all: bool = False,
        sort: str = "modified",
        trash: bool = False,
        anchor: str | None = None,
    ) -> list[dict]:
        """The note list: every live note (or the trash), filtered by tags and a search.

        A search ranks by relevance (full text, typo-tolerant titles and tags, the tag
        ontology, closeness in meaning), as the desktop's search box does; otherwise *sort*
        orders the list. "meaning" and "distance" order it around *anchor*, the note opened
        last: that note first, then the closest in meaning or the fewest links away, the
        rest by last edit (all by last edit when there is no anchor).
        """
        vault = self.vault
        notes = [n for n in vault.all_notes(include_deleted=trash) if n.deleted == trash]
        if tags:
            allowed = vault.notes_with_tags(tags, match_all=match_all)
            notes = [n for n in notes if n.id in allowed]
        links, cards = self._counts()
        if query.strip():
            return self._search_rows(query, notes, links, cards, trash)
        closeness = self._closeness(sort, anchor) if anchor and not trash else {}
        if closeness:
            notes.sort(key=lambda n: n.modified or n.created, reverse=True)
            notes.sort(key=lambda n: (n.id != anchor, -closeness.get(n.id, -2.0)))
        else:
            keys: dict[str, Callable[[Note], Any]] = {
                "created": lambda n: n.created,
                "title": lambda n: n.display_title.casefold(),
                "links": lambda n: links.get(n.id, 0),
            }
            notes.sort(
                key=keys.get(sort, lambda n: n.modified or n.created), reverse=sort != "title"
            )
        return [self._row(n, links, cards) for n in notes]

    def _search_rows(
        self,
        query: str,
        notes: list[Note],
        links: dict[str, int],
        cards: dict[str, int],
        trash: bool,
    ) -> list[dict]:
        """The notes a search finds, best first. Closeness in meaning comes from LSA, as there
        is no language model on Android; a row found by it alone says so (*meaning*)."""
        from zettelapp.core.search import hybrid_search

        weights = settings.search_weights()
        if settings.get(settings.SEARCH_ADAPTIVE_ENABLED):
            weights = FeedbackModel.from_json(settings.get(settings.SEARCH_ADAPTIVE_STATE)).adjust(
                weights
            )
        words = split_query(query)[0]
        semantic = None
        if words and not trash and weights.get("semantic", 0) > 0:
            semantic = self._meaning_index(recent=False).search(words)
        ranked = hybrid_search(self.vault, query, notes, weights, semantic, include_deleted=trash)
        self._signals = {r.note_id: r.signals for r in ranked}
        by_id = {n.id: n for n in notes}
        rows = []
        for r in ranked:
            if r.note_id in by_id:
                row = self._row(by_id[r.note_id], links, cards, query)
                row["meaning"] = set(r.signals) == {"semantic"}
                rows.append(row)
        return rows

    @api
    def search_feedback(self, note_id: str, relevant: bool) -> dict:
        """The desktop's *Relevant result* / *Not a relevant result* on a result of the last
        search: the kinds of match it was found by count for more, or less. Only running
        totals per kind of match are kept, never what was searched or which note."""
        signals = self._signals.get(note_id)
        if signals is None:
            raise ValueError("not a result of the last search")
        model = FeedbackModel.from_json(settings.get(settings.SEARCH_ADAPTIVE_STATE))
        model.update(signals, relevant)
        settings.put(settings.SEARCH_ADAPTIVE_STATE, model.to_json())
        return {"ok": True}

    def _closeness(self, sort: str, anchor: str) -> dict[str, float]:
        """How close each note is to *anchor* for the sort: in meaning or in links."""
        from zettelapp.core.proximity import link_closeness

        if sort == "distance":
            return link_closeness(anchor, self.vault.all_links())
        if sort == "meaning":
            return self._meaning_index().closeness(anchor)
        return {}

    def _meaning_index(self, recent: bool = True) -> Any:
        """LSA embeddings of the live notes, built again once the vault has changed. That takes
        seconds in a large vault, so a search, which finds a new note by its words anyway,
        doesn't ask for a *recent* one: it may lack a change for each hundred notes."""
        from zettelapp.core.proximity import MeaningIndex

        generation = self.vault.generation
        if self._meaning is not None:
            built, index = self._meaning
            if generation - built <= (0 if recent else len(index.position) // 100):
                return index
        self._meaning = (generation, MeaningIndex(self.vault.all_notes(), self._words))
        return self._meaning[1]

    def _note(self, note_id: str) -> Note:
        note = self.vault.get_note(note_id)
        if note is None:
            raise VaultError(_("That note no longer exists."))
        return note

    @api
    def read_note(self, note_id: str) -> dict:
        note = self._note(note_id)
        return {
            "id": note.id,
            "title": note.title,
            "body": note.body,
            "tags": note.tags,
            "manual_tags": self.vault.manual_tags(note.id),
            "url": note.url,
            "image": note.image,
            "created": note.created,
            "modified": note.modified,
            "deleted": note.deleted,
            "has_mindmap": bool(note.mindmap),
            "alarm": note.alarm,
        }

    @api
    def open_note(self, note_id: str) -> dict:
        """The user opened a note: its next save starts a new edit in the journal."""
        self.vault.end_editing_session()
        return self.read_note(note_id)

    @api
    def save_note(
        self,
        note_id: str,
        title: str,
        body: str,
        tags: list[str] | None = None,
        url: str | None = None,
        follow_rename: bool = True,
    ) -> dict:
        """Save an edit. *tags* are the tags added by hand (#tags in the text count too).
        The editor saves while a title is being typed with *follow_rename*=False and calls
        follow_rename when it is done."""
        vault = self.vault
        note = self._note(note_id)
        same_text = note.title == title and note.body == body
        if url is not None:
            url = url.strip()
            if url and normalize_source_url(url) is None:
                raise VaultError(
                    _("Use an http(s), mailto or zotero:// item link as the source link.")
                )
            url = (normalize_source_url(url) or "") if url else ""
        same_url = url is None or note.url == url
        stored = None if tags is None else {normalize_tag(t) for t in tags} - {""}
        same_tags = stored is None or stored == set(vault.manual_tags(note_id))
        if same_text and same_url and same_tags:
            return self.read_note(note_id)  # nothing changed: keep the date as it is
        note.title, note.body = title, body
        if note.image and note.image not in picture_names(body):
            note.image = ""  # its picture was taken out of the text: no title image
        if url is not None:
            note.url = url
        mirror = settings.get(settings.LINK_MIRROR, "") or ""
        vault.save_note(note, manual_tags=tags, mirror=mirror, follow_rename=follow_rename)
        return self.read_note(note_id)

    @api
    def follow_rename(self, note_id: str, old_title: str) -> dict:
        """A note's new title is finished: other notes' [[old_title]] links become it."""
        return {"changed": self.vault.follow_rename(note_id, old_title)}

    @api
    def normalize_tag(self, text: str) -> dict:
        """A typed tag as it will be stored ("C++" is "c"); "" when nothing of it can be."""
        return {"tag": normalize_tag(text)}

    @api
    def check_source_url(self, text: str) -> dict:
        """The source link as it will be saved (example.org becomes https://example.org), or
        None with the reason when it can't be one."""
        url = normalize_source_url(text)
        if url is None:
            return {
                "url": None,
                "error": _("Use an http(s), mailto or zotero:// item link as the source link."),
            }
        return {"url": url, "error": ""}

    @api
    def create_note(self, title: str = "", body: str = "", tags: list[str] | None = None) -> dict:
        note = self.vault.create_note(title=title, body=body, tags=tags or ())
        return self.read_note(note.id)

    @api
    def duplicate_note(self, note_id: str) -> dict:
        note = self._note(note_id)
        title = _("{title} (copy)").format(title=note.display_title)
        return self.read_note(self.vault.duplicate_note(note_id, title).id)

    @api
    def trash_note(self, note_id: str) -> dict:
        self.vault.trash_note(note_id)
        return {"ok": True}

    @api
    def restore_note(self, note_id: str) -> dict:
        self.vault.restore_note(note_id)
        return {"ok": True}

    @api
    def purge_note(self, note_id: str) -> dict:
        self.vault.purge_note(note_id)
        return {"ok": True}

    @api
    def discard_if_empty(self, note_id: str) -> dict:
        """A note closed with nothing in it goes, rather than stay in the list as Untitled."""
        return {"discarded": self.vault.discard_if_empty(note_id)}

    @api
    def empty_trash(self) -> dict:
        return {"removed": self.vault.empty_trash()}

    @api
    def toggle_task(self, note_id: str, index: int) -> dict:
        """Tick or untick the index-th checklist box in a note (tapped in the reading view)."""
        from zettelapp.core.textutil import toggle_task

        note = self._note(note_id)
        body = toggle_task(note.body, index)
        if body != note.body:
            note.body = body
            self.vault.save_note(note)
        return self.read_note(note_id)

    @api
    def add_image(self, path: str, note_id: str = "") -> dict:
        """Copy a picture (already copied out of its content URI by the app) into the vault.
        The first picture of *note_id* becomes its title image, as on the desktop."""
        from zettelapp.core.render import ASSET_SCHEME

        name = self.vault.add_image_file(path)
        note = self.vault.get_note(note_id) if note_id else None
        if note is not None and not note.image:
            note.image = name
            self.vault.save_note(note)
        return {"name": name, "markdown": f"![]({ASSET_SCHEME}{name})"}

    @api
    def note_pictures(self, text: str) -> list[dict]:
        """The vault pictures *text* shows, in order: what a title image can be chosen from."""
        return [{"name": n, "url": ASSET_BASE + quote(n)} for n in picture_names(text)]

    @api
    def set_title_image(self, note_id: str, name: str) -> dict:
        """Show picture *name* at the top of the note ("" for none); it must be in the text."""
        note = self._note(note_id)
        if name and name not in picture_names(note.body):
            raise ValueError(f"{name!r} is not in the note")  # the app offers only its pictures
        if note.image != name:
            note.image = name
            self.vault.save_note(note)
        return self.read_note(note_id)

    # --- alarms -------------------------------------------------------------------

    @api
    def set_alarm(self, note_id: str, when: str) -> dict:
        """Remind the user of the note at *when* (an ISO time with its offset), or "" for no
        alarm, as the desktop's Set an alarm for this note."""
        from zettelapp.core.vault.alarms import _clean_alarm

        note = self._note(note_id)
        alarm = _clean_alarm(when)
        if when and not alarm:
            raise ValueError(f"{when!r} is not a time")  # the app sends only picked times
        if note.alarm != alarm:
            note.alarm = alarm
            self.vault.save_note(note)
        return self.read_note(note_id)

    def _alarm(self, note: Note) -> dict:
        return {
            "id": note.id,
            "title": note.title or _("Untitled"),
            "text": strip_markdown(note.body)[:140] or _("Time for this note."),
            "alarm": note.alarm,
        }

    @api
    def pending_alarms(self) -> list[dict]:
        """Every alarm still to go off, soonest first, for the phone to schedule."""
        return [self._alarm(n) for n in self.vault.pending_alarms()]

    @api
    def take_due_alarms(self) -> list[dict]:
        """The alarms whose time has come, now marked as announced: each is shown once."""
        due = self.vault.due_alarms()
        for note in due:
            self.vault.mark_alarm_fired(note.id)
        return [self._alarm(n) for n in due]

    @api
    def web_link(self, url: str, text: str = "") -> dict:
        """[text](url) for a web address typed by the user, as the desktop's Insert web link."""
        safe = normalize_web_url(url)
        if safe is None:
            raise UnsafeInputError(_("Only http(s) and mailto links are allowed."))
        label = " ".join(text.split()).replace("[", "(").replace("]", ")") or safe
        return {"markdown": f"[{label}]({safe})"}

    @api
    def formula(self, latex: str, display: bool = False) -> dict:
        """The formula as it will look (MathML), what was not understood, and its Markdown."""
        from zettelapp.core.mathml import explain

        latex = latex.strip()
        if "\n" in latex and not display:
            latex = " ".join(latex.split())  # an inline formula stays on one line
        markup, problem = explain(latex, display)
        return {
            "html": markup or "",
            "error": _("Not understood: {problem}").format(problem=problem) if problem else "",
            "markdown": (f"$${latex}$$" if display else f"${latex}$") if latex else "",
        }

    @api
    def titles(self, prefix: str = "", limit: int = 30, exclude: str = "") -> list[dict]:
        """Notes whose title starts with (then contains) *prefix*, for [[link]] completion."""
        wanted = picker_key(prefix)
        choices = self._until_changed("link choices", self._link_choices)  # asked at every key
        found = [choice for choice in choices if wanted in choice[0] and choice[1] != exclude]
        found.sort(key=lambda choice: (not choice[0].startswith(wanted), choice[0]))
        return [
            {"id": i, "title": label or _("Untitled"), "link": link}
            for _key, i, label, link in found[:limit]
        ]

    def _link_choices(self) -> list[tuple[str, str, str, str]]:
        return [(picker_key(label), i, label, link) for i, label, link in self.vault.link_choices()]

    # --- rendering ----------------------------------------------------------

    def _renderer(self, reading: bool = False):
        from zettelapp.core.mathml import to_mathml
        from zettelapp.core.render import NoteRenderer

        vault = self.vault
        titles = vault.titles()
        renderer = NoteRenderer(
            vault.resolve_title,
            lambda i: titles.get(i) or _("Untitled"),
            asset_href=lambda name: ASSET_BASE + quote(name),
            link_types=vault.link_type_map(),
            allow_new_note_links=not reading,
            task_links=not reading,
            math_markup=to_mathml,  # the WebView lays MathML out itself, with no script
        )
        renderer.set_line_breaks(settings.get(settings.PREVIEW_LINE_BREAKS))
        return renderer

    @api
    def render(self, note_id: str = "", text: str | None = None) -> dict:
        """A note's text as an HTML fragment for the reading view (raw HTML stays text)."""
        from zettelapp.core.render import mindmap_to_html

        note = self.vault.get_note(note_id) if note_id else None
        body = text if text is not None else (note.body if note else "")
        mindmap = ""
        if note is not None and note.mindmap:
            live = self.vault.live_mindmap(note.mindmap)
            mindmap = mindmap_to_html(live, lambda i: "zettel:" + i)
        return {
            "html": self._renderer().render(body),
            "mindmap": mindmap,
            "image": ASSET_BASE + quote(note.image) if note is not None and note.image else "",
            "justify": settings.get(settings.PREVIEW_ALIGN) == "justify",
            "line_spacing": _setting(settings.PREVIEW_LINE_SPACING),
            "paragraph_spacing": _setting(settings.PREVIEW_PARAGRAPH_SPACING),
        }

    # --- mind maps ------------------------------------------------------------

    @api
    def mindmap(self, note_id: str) -> dict:
        """A note's mind map (None when it has none) and the limits on its size."""
        from zettelapp.core.models import MAX_MINDMAP_DEPTH, MAX_MINDMAP_NODES

        note = self._note(note_id)
        return {
            "root": self.vault.live_mindmap(note.mindmap),
            "max_nodes": MAX_MINDMAP_NODES,
            "max_depth": MAX_MINDMAP_DEPTH,
        }

    @api
    def save_mindmap(self, note_id: str, root: dict | None) -> dict:
        """Replace a note's mind map (None removes it); the map as stored comes back."""
        from zettelapp.core.models import sanitize_mindmap

        note = self._note(note_id)
        clean = sanitize_mindmap(root, strict=True) if root else None
        if clean != note.mindmap:
            note.mindmap = clean
            self.vault.save_note(note)
        return {"root": note.mindmap}

    @api
    def mindmap_from_links(self, note_id: str) -> dict:
        """A mind map of the note's links, as the desktop's From links; not saved until the
        app saves it. *left_out* counts the notes a map has no room for."""
        from zettelapp.core.models import MAX_MINDMAP_NODES

        note = self._note(note_id)
        root, left_out = self.vault.mindmap_from_links(note.id, note.display_title)
        if root is None:
            raise VaultError(_("This note has no links yet. Link it to other notes first."))
        return {"root": root, "left_out": left_out, "limit": MAX_MINDMAP_NODES}

    @api
    def mindmap_freemind(self, root: dict) -> dict:
        """A mind map as FreeMind (.mm) XML, which FreeMind, Freeplane and XMind open."""
        from zettelapp.core.models import sanitize_mindmap
        from zettelapp.core.render import mindmap_to_freemind

        clean = sanitize_mindmap(root, strict=True)
        if not clean:
            raise ValueError("not a mind map")  # the app exports only the map it shows
        return {"text": mindmap_to_freemind(clean)}

    @api
    def mindmap_to_notes(self, note_id: str) -> dict:
        """A note for every idea of the mind map without one, linked to its parent's note."""
        note = self._note(note_id)
        if not note.mindmap:
            raise VaultError(_("This note has no mind map. Add ideas first."))
        with self.vault.acting():  # a batch of its own, for the history to undo as one
            created, root = self.vault.notes_from_mindmap(note.mindmap)
            if created:
                note.mindmap = root  # the new notes' ids are on the ideas now
                self.vault.save_note(note)
        return {"created": [n.id for n in created], "root": note.mindmap}

    @api
    def render_markdown(self, texts: list[str]) -> list[str]:
        """Several snippets of Markdown (flashcards, answers) as HTML, in one call."""
        renderer = self._renderer(reading=True)
        return [renderer.render(text) for text in texts]

    @api
    def resolve_link(self, href: str) -> dict:
        """Where a link tapped in the reading view leads: a note's id, or a note to create."""
        from zettelapp.core.render import NEW_NOTE_SCHEME, NOTE_SCHEME, new_note_title

        if href.startswith(NEW_NOTE_SCHEME):
            return {"id": "", "new_title": new_note_title(href) or ""}
        note_id = href.removeprefix(NOTE_SCHEME)
        return {"id": note_id if self.vault.note_exists(note_id) else "", "new_title": ""}

    # --- links, backlinks, flashcards and suggestions --------------------------

    @api
    def note_details(self, note_id: str) -> dict:
        """Links, backlinks, the links that follow from others, and flashcards of a note."""
        vault = self.vault
        self._note(note_id)
        titles = vault.labels()
        types = vault.link_type_map()

        def link_dict(link, outgoing: bool) -> dict:
            lt = types.get(link.type)
            other = link.dst if outgoing else link.src
            named = link.type == "related" and link.from_text
            return {
                "id": other,
                "title": titles.get(other) or _("Untitled"),
                "type": link.type,
                "label": lt.label_for(outgoing) if lt else link.type,
                # Written with a name that no type has, which is why it is a related link.
                "unknown": unknown.get((link.src, link.dst), "") if named else "",
                "color": lt.color if lt else "#898781",
                "from_text": link.from_text,
                "outgoing": outgoing,
            }

        outgoing = vault.links_from(note_id)
        # Both notes naming each other with an undirected type is one link: list it once.
        mutual = {
            (l.dst, l.type) for l in outgoing if l.type in types and not types[l.type].directed
        }
        incoming = [l for l in vault.links_to(note_id) if (l.src, l.type) not in mutual]
        implied, more = vault.implied_links(note_id)
        unknown = vault.unknown_link_types(note_id)
        return {
            "links": [link_dict(l, True) for l in outgoing],
            "backlinks": [link_dict(l, False) for l in incoming],
            "implied": [
                link_dict(link, link.src == note_id)
                | {"via": " → ".join(titles.get(n) or _("Untitled") for n in through)}
                for link, through in implied
            ],
            "implied_cut": more,
            "cards": [_card_dict(c) for c in vault.cards_for(note_id)],
        }

    @api
    def add_link(self, src: str, dst: str, link_type: str = "related") -> dict:
        return {"added": bool(self.vault.add_link(src, dst, link_type))}

    @api
    def remove_link(self, src: str, dst: str, link_type: str | None = None) -> dict:
        self.vault.remove_link(src, dst, link_type)
        return {"ok": True}

    @api
    def change_link_type(self, src: str, dst: str, old_type: str, new_type: str) -> dict:
        self.vault.change_link_type(src, dst, old_type, new_type)
        return {"ok": True}

    @api
    def reverse_link(self, src: str, dst: str, link_type: str) -> dict:
        self.vault.reverse_link(src, dst, link_type)
        return {"ok": True}

    @api
    def link_types(self) -> list[dict]:
        counts: dict[str, int] = {}
        for link in self.vault.all_links():
            counts[link.type] = counts.get(link.type, 0) + 1
        return [_type_dict(lt, counts.get(lt.id, 0)) for lt in self.vault.link_types()]

    @api
    def save_link_type(
        self,
        type_id: str,
        label: str,
        inverse_label: str,
        color: str,
        directed: bool,
        line_style: str = "solid",
        arrow: str = "triangle",
        start_arrow: str | None = None,
        transitive: bool | None = None,
    ) -> dict:
        """Add or change a link type: its names, colour, direction, line pattern, the tips at
        its ends and whether it is transitive (*start_arrow* and *transitive* None keep what
        it had)."""
        from zettelapp.core.models import ARROW_TIPS, LINE_STYLES, START_TIPS, TARGET_TIPS

        types = self.vault.link_type_map()
        existing = types.get(type_id)
        if not type_id and slugify_type(label) in types:  # it would be written over
            raise UnsafeInputError(
                _("There is already a link type “{name}”.").format(name=label.strip())
            )
        if start_arrow is None:
            start_arrow = existing.start_arrow if existing else "none"
        if transitive is None:
            transitive = existing.transitive if existing else False
        if line_style not in LINE_STYLES or arrow not in (*TARGET_TIPS, *ARROW_TIPS):
            raise UnsafeInputError(f"Unknown line style or tip: {line_style}, {arrow}")
        if start_arrow not in START_TIPS:
            raise UnsafeInputError(f"Unknown start tip: {start_arrow}")
        lt = LinkType(
            id=type_id,
            label=label.strip(),
            inverse_label=inverse_label.strip() or label.strip(),
            color=color,
            directed=directed,
            builtin=existing.builtin if existing else False,
            line_style=line_style,
            arrow=arrow,
            start_arrow=start_arrow,
            transitive=transitive,
        )
        return _type_dict(self.vault.save_link_type(lt), 0)

    @api
    def link_type_names(self) -> list[str]:
        """Every name a [[link]]'s text can have before its ::, to mark the others."""
        return list(link_type_tokens(self.vault.link_types()))

    @api
    def link_type_help(self, before: str, after: str = "") -> dict:
        """What the note editor offers at the caret, given the text *before* it and the rest of
        its line *after* it: the link types for a \\ and what follows it, or the one meant by
        a name that none has. Each choice's *insert* goes over *back* UTF-16 units before the
        caret and *ahead* after it; *create* is the name a new type could have ("" for none)."""
        types = self.vault.link_types()
        typed = type_names.menu_text(before)
        if typed is not None:
            found = type_names.matching_types(type_names.type_choices(types), typed)
            create = typed if not found and type_names.creatable(typed) else ""
            tail = type_names.link_tail(after)
            return _type_help(found, tail, create, 1 + utf16_offsets(typed)[-1], 0)
        at = len(before) - before.rfind("\n") - 1  # the caret's place in its line
        line = before[len(before) - at :] + after
        unknown = type_names.unknown_at(line, at, link_type_tokens(types))
        if unknown is None or type_names.in_code_block(before):
            return _type_help([], "", "", 0, 0)
        close = type_names.closest_type(unknown.name, types)
        back = utf16_offsets(line[unknown.start : at])[-1]
        ahead = utf16_offsets(line[at : unknown.end])[-1]
        return _type_help([close] if close else [], "", unknown.name, back, ahead)

    @api
    def delete_link_type(self, type_id: str) -> dict:
        self.vault.delete_link_type(type_id)
        return {"ok": True}

    def _link_suggester(self):
        from zettelapp.core.suggest import LinkSuggester, NoteData

        vault = self.vault
        prior = settings.get(settings.SUGGEST_PRIOR)
        features = self._suggest_features()
        key = (vault.generation, prior, tuple(features))
        if self._suggester is None or self._suggester_key != key:
            suggester = self._suggester
            if suggester is None or self._suggester_key[1:] != key[1:]:
                suggester = LinkSuggester(prior_strength=prior, enabled=features)
            # Kept through edits: it prepares again only the notes that changed.
            corpus = [NoteData(n.id, n.title, n.body, frozenset(n.tags)) for n in vault.all_notes()]
            links = [(l.src, l.dst) for l in vault.all_links()]
            suggester.rebuild(corpus, links, vault.feedback())
            self._suggester, self._suggester_key = suggester, key
        return self._suggester

    @staticmethod
    def _suggest_features() -> list[str]:
        """The features the suggester weighs: those chosen, or all of them."""
        from zettelapp.core.suggest import FEATURE_KEYS

        chosen = [k for k in settings.get_list(settings.SUGGEST_FEATURES) if k in FEATURE_KEYS]
        return chosen or list(FEATURE_KEYS)

    @api
    def suggestion_features(self) -> list[dict]:
        """Each feature the suggester can weigh, its name, and whether it is on."""
        from zettelapp.core.suggest import FEATURES

        on = set(self._suggest_features())
        return [{"key": f.key, "label": _(f.label), "on": f.key in on} for f in FEATURES]

    @api
    def forget_dismissed_suggestions(self) -> dict:
        """Dismissed suggestions are suggested again and stop counting against a link."""
        self.vault.reset_feedback()
        self._suggester = self._suggester_key = None
        return {"ok": True}

    @api
    def suggestions(self, note_id: str) -> list[dict]:
        """Notes worth linking to this one, and why (the suggester that learns from you)."""
        from zettelapp.core.suggest import NoteData

        if not settings.get(settings.SUGGEST_ENABLED):
            return []
        note = self._note(note_id)
        found = self._link_suggester().suggest(
            NoteData(note.id, note.title, note.body, frozenset(note.tags)),
            limit=settings.get(settings.SUGGEST_LIMIT),
            min_probability=settings.get(settings.SUGGEST_MIN_PROB),
        )
        titles = self.vault.labels()
        return [
            {
                "id": s.note_id,
                "title": titles.get(s.note_id) or _("Untitled"),
                "probability": round(float(s.probability), 3),
                "reasons": [_(label) for label, weight in s.contributions if weight > 0][:3],
            }
            for s in found
            if s.note_id in titles
        ]

    @api
    def suggestion_feedback(
        self, src: str, dst: str, accepted: bool, link_type: str = "related"
    ) -> dict:
        """Accept (link the notes) or dismiss a suggestion; the suggester learns from both."""
        if accepted:
            self.vault.add_link(src, dst, link_type)
        self.vault.record_feedback(src, dst, 1 if accepted else 0)
        return {"ok": True}

    # --- tags ---------------------------------------------------------------

    @api
    def tags(self) -> list[dict]:
        """Every tag or ontology concept, with how many notes a filter on it shows."""
        return [{"tag": t, "count": n} for t, n in self.vault.tag_filter_counts()]

    @api
    def tag_relationships(self) -> list[dict]:
        return [
            {"source": r.source, "target": r.target, "type": r.relation_type}
            for r in self.vault.tag_relationships()
        ]

    @api
    def add_tag_relationship(self, source: str, target: str, relation_type: str) -> dict:
        r = self.vault.add_tag_relationship(source, target, relation_type)
        return {"source": r.source, "target": r.target, "type": r.relation_type}

    @api
    def remove_tag_relationship(self, source: str, target: str, relation_type: str) -> dict:
        self.vault.remove_tag_relationship(source, target, relation_type)
        return {"ok": True}

    # --- graph --------------------------------------------------------------

    @api
    def graph(
        self,
        center: str = "",
        depth: int = 2,
        hidden_types: list[str] | None = None,
        hidden_tags: list[str] | None = None,
        any_tag: bool = True,
        ungrouped_tags: list[str] | None = None,
        color_by: str = "tag",
        k: int = 0,
        overlap: bool = False,
        group: bool = False,
        dims: int = 2,
        implied: bool = False,
    ) -> dict:
        """The graph view as the desktop shows it: notes and links laid out by the
        force-directed layout, with x, y (and z in 3D) from 0 to 1, each note in a group (by
        its tags or by clustering) for its colour. With *center*, only the notes within
        *depth* links of it (a local graph). *hidden_types* and *hidden_tags* leave links
        and notes out (*any_tag*: a note goes when any of its tags is hidden, else when all
        are); *group* pulls a group's notes together; *implied* adds the links that follow
        from others, which move no note. The layout is kept until the vault or the options
        change, so opening the graph again is instant."""
        from zettelapp.core.graph import hop_distances

        vault = self.vault
        types = vault.link_type_map()
        notes = self._graph_notes(center, set(hidden_tags or ()), any_tag)
        links = self._graph_links(notes, set(hidden_types or ()))
        ids = list(notes)
        depth = max(1, min(depth, 4))
        if center in notes:
            near = hop_distances([center], links, depth)
            ids = [i for i in ids if i in near]
            links = [l for l in links if l.src in near and l.dst in near]
        options = GraphOptions(
            color_by if color_by in GRAPH_COLOURS else "tag",
            max(0, min(k, 20)),
            overlap,
            group,
            3 if dims == 3 else 2,
            frozenset(ungrouped_tags or ()),
        )
        group_of, names, quality, extras = self._groups_for(ids, notes, options)
        positions = self._positions_for(ids, links, group_of, options)
        follow = vault.implied_between(ids, hidden_types or ()) if implied else []
        return {
            "nodes": _graph_nodes(ids, notes, links, positions, group_of, extras),
            "edges": [
                {"src": l.src, "dst": l.dst, "type": l.type, "implied": l.implied}
                for l in links + follow
            ],
            "types": [_type_dict(lt, 0) for lt in types.values()],
            "groups": names[:MAX_GROUP_COLORS],
            "quality": quality,
            "dims": options.dims,
        }

    def _graph_notes(self, center: str, hidden_tags: set[str], any_tag: bool) -> dict:
        from zettelapp.core.graph_view import tag_shown

        return {
            n.id: n
            for n in self.vault.all_notes()
            if n.id == center or tag_shown(n, hidden_tags, any_tag)
        }

    def _graph_links(self, notes: dict, hidden: set[str]) -> list:
        return [
            l
            for l in self.vault.relations()
            if l.type not in hidden and l.src in notes and l.dst in notes
        ]

    def _graph_groups(self, ids: list[str], notes: dict, options: GraphOptions) -> tuple:
        """group_of, names, quality and extras, as the desktop's graph page makes them."""
        from zettelapp.core.graph_view import cluster_groups, tag_groups, tag_stand_ins

        if options.color_by == "tag":
            canon = tag_stand_ins(ids, notes, self.vault.tag_graph(), options.ungrouped)
            return tag_groups(ids, notes, canon, options.overlap)
        if options.color_by in ("kmeans", "hierarchical"):
            from zettelapp.core.cluster import cluster_notes

            result = cluster_notes(
                [notes[i] for i in ids],
                options.color_by,
                options.k or None,
                ignore_tags=options.ungrouped,
                overlap=options.overlap,
            )
            if result is not None:
                return cluster_groups(ids, result)
        return {}, [], "", {}

    def _groups_for(self, ids: list[str], notes: dict, options: GraphOptions) -> tuple:
        """The groups, worked out again once the vault or what is shown has changed."""
        key = (self.vault.generation, tuple(ids), options)
        if self._groups is None or self._groups[0] != key:
            self._groups = (key, self._graph_groups(ids, notes, options))
        return self._groups[1]

    def _positions_for(
        self, ids: list[str], links: list, group_of: dict, options: GraphOptions
    ) -> dict:
        """The layout, kept by all that shapes it, so an edit that changes none of that (to a
        note's text, say) shows the graph at once."""
        from zettelapp.core.graph import force_layout

        pull = None
        if options.group and options.color_by != "none":
            pull = tuple(
                (i, g) for i, g in group_of.items() if g is not None and g < MAX_GROUP_COLORS
            )
        edges = tuple((l.src, l.dst) for l in links)
        key = (options.dims, self._seed, tuple(ids), edges, pull)
        positions = self._layouts.get(key)
        if positions is None:
            positions = _unit_box(
                force_layout(
                    ids,
                    edges,
                    dims=options.dims,
                    groups=None if pull is None else dict(pull),
                    group_strength=0.0 if pull is None else 0.5,
                    seed=self._seed,
                )
            )
            self._layouts[key] = positions
            while len(self._layouts) > 4:  # such as 2D and 3D, and the graph around one note
                del self._layouts[next(iter(self._layouts))]
        return positions

    @api
    def relayout(self) -> dict:
        """Forget the graph's layout, so the next one is computed afresh (Recompute layout)."""
        self._seed += 1
        self._layouts.clear()
        self._groups = None
        return {"ok": True}

    @api
    def diffusion(
        self, source: str, ids: list[str], measure: str = "distance", hidden_types=None
    ) -> list[dict]:
        """How *source*'s influence spreads through the notes *ids* (the graph on screen):
        five frames from the start to where it settles, each note's share from 0 to 1. By
        link distance, or by links weighted by how similar the linked notes are."""
        from zettelapp.core.diffusion import (
            distance_frames,
            sample_frames,
            similarity_weights,
            weighted_frames,
        )

        shown = set(ids)
        if source not in shown:
            raise VaultError(_("Select a note in the graph to start a diffusion from."))
        notes = {n.id: n for n in self.vault.notes_by_ids(shown)}
        links = self._graph_links(notes, set(hidden_types or ()))
        if measure == "similarity":
            from zettelapp.core.cluster import embed_notes

            index, x = embed_notes(list(notes.values()))
            vectors = {i: x[index.position[i]] for i in index.ids}
            frames = weighted_frames(source, similarity_weights(links, vectors))
        else:
            frames = distance_frames(source, links)
        return [{i: round(v, 3) for i, v in f.items()} for f in sample_frames(frames)]

    @api
    def tag_ontology_graph(self) -> dict:
        """The tag ontology as a graph, as Options ▸ Tag ontology draws it: tags as nodes
        (x and y from 0 to 1), relationships as typed links; *used* tells the tags on
        notes from those only in the ontology."""
        import math

        from zettelapp.core.graph import force_layout

        vault = self.vault
        relationships = vault.tag_relationships()
        used = {tag for tag, _count in vault.all_tags()}
        ids = sorted({t for r in relationships for t in (r.source, r.target)}, key=fold)
        edges = [(r.source, r.target) for r in relationships]
        degree: dict[str, int] = {}
        for a, b in edges:
            degree[a] = degree.get(a, 0) + 1
            degree[b] = degree.get(b, 0) + 1
        size = min(1000.0, 90.0 * math.sqrt(max(len(ids), 1)))
        positions = _unit_box(force_layout(ids, edges, size=size))
        return {
            "nodes": [
                {
                    "id": t,
                    "title": f"#{t}",
                    "tags": [t] if t in used else [],
                    "x": round(positions[t][0], 4),
                    "y": round(positions[t][1], 4),
                    "degree": degree.get(t, 0),
                    "group": 0 if t in used else None,
                }
                for t in ids
            ],
            "edges": [
                {"src": r.source, "dst": r.target, "type": r.relation_type} for r in relationships
            ],
            "types": [
                {
                    "id": "parent",
                    "label": _("Parent → child"),
                    "inverse_label": "",
                    "color": "#2f6fb2",
                    "directed": True,
                    "builtin": True,
                    "line_style": "solid",
                    "arrow": "triangle",
                    "count": 0,
                },
                {
                    "id": "synonym",
                    "label": _("Synonym / alias"),
                    "inverse_label": "",
                    "color": "#8e4bb4",
                    "directed": False,
                    "builtin": True,
                    "line_style": "dashed",
                    "arrow": "none",
                    "count": 0,
                },
                {
                    "id": "related",
                    "label": _("Related concept"),
                    "inverse_label": "",
                    "color": "#898781",
                    "directed": False,
                    "builtin": True,
                    "line_style": "dotted",
                    "arrow": "none",
                    "count": 0,
                },
            ],
            "groups": [],
            "quality": "",
            "dims": 2,
        }

    # --- review and quizzes -------------------------------------------------

    @api
    def review_home(self) -> dict:
        from zettelapp.core.quiz import MODES

        vault = self.vault
        return {
            "due": len(vault.due_cards()),
            "total": len(vault.cards_for_notes()),  # not those in the Trash
            "notes": vault.count_notes(),
            "modes": [{"id": k, "label": _(v)} for k, v in MODES.items()],
            "tags": [{"tag": name, "count": n} for name, n in vault.all_tags()],
        }

    def _quiz_scope(
        self, note_ids: list[str] | None, around: str | None, depth: int, tag: str | None
    ) -> set[str] | None:
        """The notes a quiz or an export draws on, as the desktop's scope picker chooses: some
        notes, a note and those up to *depth* links away, a tag's notes, or all (None)."""
        from zettelapp.core.graph import subgraph

        if around:
            return subgraph([around], self.vault.all_links(), max(1, min(int(depth), 6)))
        if tag:
            return self.vault.notes_with_tags([tag])
        return set(note_ids) if note_ids else None

    @api
    def start_quiz(
        self,
        mode: str = "flashcards",
        count: int = 20,
        note_ids: list[str] | None = None,
        due_only: bool = True,
        around: str | None = None,
        depth: int = 2,
        tag: str | None = None,
    ) -> list[dict]:
        """Questions for a session: the cards due today (flashcards), every card of some
        notes (*due_only* False), or a quiz of *count* questions on a scope. The "auto"
        mode is the desktop's neighbourhood quiz: multiple choice, typed answers or
        naming the notes, whichever the notes' cards allow."""
        from zettelapp.core.quiz import build_quiz, neighbourhood_quiz

        vault = self.vault
        wanted = self._quiz_scope(note_ids, around, depth, tag)
        notes = {n.id: n for n in vault.all_notes() if wanted is None or n.id in wanted}
        count = max(1, min(int(count), 100))
        if mode == "flashcards":
            cards = vault.due_cards(note_ids=wanted) if due_only else vault.cards_for_notes(wanted)
            questions = build_quiz("flashcards", notes, cards, count=500)
        else:
            cards = vault.cards_for_notes(wanted)
            if mode == "auto":
                questions = neighbourhood_quiz(notes, cards, count)[1]
            else:
                questions = build_quiz(mode, notes, cards, count=count)
        renderer = self._renderer(reading=True)
        return [
            {
                "kind": q.kind,
                "prompt": renderer.render(q.prompt),
                "answer": renderer.render(q.answer),
                "answer_text": strip_markdown(q.answer),
                "note_id": q.note_id,
                "note_title": q.note_title,
                "card_id": q.card_id,
                "choices": [strip_markdown(c) for c in q.choices],
                "correct": q.correct,
                "in_place": q.in_place,
                "intervals": self._intervals(q.card_id) if q.card_id is not None else {},
            }
            for q in questions
        ]

    def _intervals(self, card_id: int) -> dict[str, int]:
        """Days until the card comes back, for each answer button."""
        from zettelapp.core.quiz import GRADES, schedule

        state = self.vault.review_state(card_id)
        return {grade: schedule(state, grade).interval for grade in GRADES}

    @api
    def grade_card(self, card_id: int, grade: str) -> dict:
        """Record a review with the desktop's SM-2 schedule: again, hard, good or easy."""
        from zettelapp.core.quiz import GRADES, schedule

        if grade not in GRADES:
            raise UnsafeInputError(f"Unknown grade: {grade}")
        state = schedule(self.vault.review_state(card_id), grade)
        self.vault.save_review(state)
        return {"interval": state.interval, "due": state.due}

    @api
    def check_typed(self, given: str, expected: str) -> dict:
        from zettelapp.core.quiz import grade_typed

        score, verdict = grade_typed(given, expected)
        return {"score": round(float(score), 3), "verdict": verdict}

    @api
    def save_card(
        self,
        note_id: str,
        front: str,
        back: str = "",
        card_id: int | None = None,
        kind: str = "basic",
    ) -> dict:
        """Add a flashcard to a note, or edit one added by hand (*card_id*). A cloze card's
        *front* holds the {{c1::…}} deletions and *back* an optional extra."""
        if kind not in ("basic", "cloze"):
            raise UnsafeInputError(f"Unknown flashcard kind: {kind}")
        if not front.strip():
            raise VaultError(_("A flashcard needs a front."))
        if card_id is not None:
            old = next((c for c in self.vault.cards_for(note_id) if c.id == card_id), None)
            if old is None or old.source == "inline":
                raise VaultError(
                    _("This card comes from the note text (Q:/A: or {{c1::…}}). Edit it there.")
                )
        card = Flashcard(card_id, note_id, front.strip(), back.strip(), kind)
        return _card_dict(self.vault.save_card(card))

    @api
    def delete_card(self, card_id: int) -> dict:
        """Delete a flashcard added by hand; one made from the text goes with its lines."""
        source = self.vault.conn.execute(
            "SELECT source FROM flashcards WHERE id = ?", (card_id,)
        ).fetchone()
        if source is not None and source[0] == "inline":
            raise VaultError(
                _("This card comes from the note text (Q:/A: or {{c1::…}}). Edit it there.")
            )
        self.vault.delete_card(card_id)
        return {"ok": True}

    # --- insights -----------------------------------------------------------

    @api
    def insights(self) -> dict:
        vault = self.vault
        notes = vault.all_notes()
        links = vault.relations()  # as the graph counts them
        tags = vault.all_tags()
        linked = {l.src for l in links} | {l.dst for l in links}
        today = date.today()
        months = []
        for back in range(11, -1, -1):
            year, month = divmod(today.year * 12 + today.month - 1 - back, 12)
            prefix = f"{year:04d}-{month + 1:02d}"
            count = sum(1 for n in notes if (n.created or "").startswith(prefix))
            months.append({"month": prefix, "count": count})
        types = vault.link_type_map()
        by_type: dict[str, int] = {}
        degree: dict[str, int] = {}
        for l in links:
            by_type[l.type] = by_type.get(l.type, 0) + 1
            degree[l.src] = degree.get(l.src, 0) + 1
            degree[l.dst] = degree.get(l.dst, 0) + 1
        titles = {n.id: n.display_title for n in notes}
        hubs = sorted((i for i in degree if i in titles), key=lambda i: -degree[i])[:5]
        orphans = sorted(
            (n for n in notes if n.id not in linked), key=lambda n: n.modified, reverse=True
        )
        return {
            "notes": len(notes),
            "links": len(links),
            "tags": len(tags),
            "unlinked": len(orphans),
            "cards": len(vault.cards_for_notes()),
            "due": len(vault.due_cards()),
            "words": sum(len(n.body.split()) for n in notes),
            "months": months,
            "top_tags": [
                {"tag": t, "count": c} for t, c in sorted(tags, key=lambda tc: -tc[1])[:8]
            ],
            "links_by_type": [
                {
                    "type": t,
                    "label": types[t].label if t in types else t,
                    "color": types[t].color if t in types else "#898781",
                    "count": c,
                }
                for t, c in sorted(by_type.items(), key=lambda kv: -kv[1])
            ],
            "hubs": [{"id": i, "title": titles[i], "count": degree[i]} for i in hubs],
            "orphans": [{"id": n.id, "title": n.display_title} for n in orphans[:ORPHANS_SHOWN]],
        }

    def _until_changed(self, name: str, work: Callable[[], Any]) -> Any:
        """*work*()'s answer, kept until the vault changes: Insights asks again every time it
        is opened, and grouping a large vault takes seconds; [[ asks again at every key."""
        key = (self.vault, self.vault.generation)
        kept = self._analyses.get(name)
        if kept is None or kept[0] != key:
            kept = self._analyses[name] = (key, work())
        return kept[1]

    @api
    def insights_topics(self) -> list[dict]:
        """The notes grouped by meaning, as the desktop's Topics (k-means clusters): each
        cluster's number and first keywords, and how many notes it holds."""
        return self._until_changed("topics", self._topics)

    def _topics(self) -> list[dict]:
        from zettelapp.core.cluster import cluster_notes

        result = cluster_notes(self.vault.all_notes(), "kmeans", None)
        if result is None:
            return []
        sizes: dict[int, int] = {}
        for c in result.labels.tolist():
            sizes[c] = sizes.get(c, 0) + 1
        return [
            {"label": f"{c + 1}: " + ", ".join(result.keywords.get(c, [])[:3]), "count": n}
            for c, n in sorted(sizes.items())
        ]

    @api
    def insights_network(self) -> dict:
        """The desktop's Network section: connected parts, clustering, the power-law fit,
        the degree distribution and the notes that bridge or centre the graph."""
        return self._until_changed("network", self._network)

    def _network(self) -> dict:
        from zettelapp.core.network import degree_columns, network_stats

        notes = self.vault.all_notes()
        titles = {n.id: n.display_title for n in notes}
        stats = network_stats(list(titles), self.vault.all_links())
        parts = stats.components
        fit = stats.power_law

        def best(values: dict[str, float]) -> list[dict]:
            top = [i for i in sorted(values, key=lambda i: -values[i])[:10] if values[i] > 0]
            return [{"id": i, "title": titles.get(i, i), "share": values[i]} for i in top]

        return {
            "parts": len(parts),
            "largest": parts[0] / len(titles) if parts and titles else 0.0,
            "clustering": stats.clustering,
            "transitivity": stats.transitivity,
            "power_law": None
            if fit is None
            else {"alpha": fit.alpha, "k_min": fit.k_min, "ks": fit.ks},
            "degrees": [{"label": k, "count": n} for k, n in degree_columns(stats.distribution)],
            "bridges": best(stats.betweenness),
            "central": best(stats.pagerank),
        }

    # --- history and activity (docs/change-journal.md) --------------------------

    @api
    def note_history(self, note_id: str) -> list[dict]:
        """A note's versions, newest first, as Edit ▸ Note History… lists them."""
        versions = self.vault.note_versions(note_id)
        current = versions[0][1] if versions else {}
        return [
            {
                "id": change.id,
                "at": change.at,
                "who": who(change),
                "what": version_label(change),
                "current": index == 0,
                # Restoring a version the note already matches would do nothing.
                "restorable": index > 0
                and any(state.get(k) != current.get(k) for k in RESTORED_FIELDS),
            }
            for index, (change, state) in enumerate(versions)
        ]

    @api
    def note_version(self, note_id: str, change_id: int) -> dict:
        """What one change did to a note: a summary of its fields, and its text as runs of
        ("=", kept), ("-", removed) and ("+", added) words, compared with the version before."""
        from zettelapp.core.history import field_summary, word_diff

        versions = self.vault.note_versions(note_id)
        index = next((i for i, (c, _s) in enumerate(versions) if c.id == change_id), None)
        if index is None:
            raise VaultError(_("That version of the note is no longer in its history."))
        change, state = versions[index]
        earlier = versions[index + 1][1] if index + 1 < len(versions) else None
        if change.action == "note.create":
            earlier = None  # a creation is compared with nothing
        summary = field_summary(earlier, state)
        old_body, new_body = (earlier or {}).get("body", ""), state.get("body", "")
        if earlier is not None and old_body == new_body:
            summary.append(_("Text unchanged."))
        if earlier is None or old_body == new_body:  # a new note is shown as written
            runs = [("=", new_body)] if new_body else []
        else:
            runs = word_diff(old_body, new_body)
        return {
            "title": state.get("title", "") if change.action == "note.create" else "",
            "summary": summary,
            "runs": [list(run) for run in runs],
        }

    @api
    def restore_version(self, note_id: str, change_id: int) -> dict:
        """Put a note back as a change left it; the text it replaces stays in the history."""
        self.vault.restore_version(note_id, change_id)
        return self.read_note(note_id)

    @api
    def activity(self, actor: str | None = None, limit: int = 1000) -> dict:
        """The vault's history, newest first (the Activity page), narrowed to one actor, and
        how many sync conflicts wait to be looked at."""
        vault = self.vault
        rows = vault.changes(status=("applied", "reverted"), actor=actor, limit=limit)
        titles = vault.titles(include_trashed=True)
        types = vault.link_type_map()
        # A batch can be undone while any of its changes still stands.
        standing = {c.batch for c in rows if c.status == "applied"}
        live = vault.titles()
        out = []
        for change in rows:
            note_id = change.target.split(">")[0]
            out.append(
                {
                    "id": change.id,
                    "at": change.at,
                    "who": who(change),
                    "what": self._describe(change, titles, types),
                    "undone": change.status == "reverted",
                    "conflict": is_conflict(change),
                    "batch": change.batch,
                    "can_undo": change.batch in standing,
                    "note": note_id if note_id in live else "",
                }
            )
        return {"rows": out, "conflicts": len(vault.conflicts())}

    def _describe(self, change, titles: dict[str, str], types: dict[str, LinkType]) -> str:
        """What a change did, in a sentence (as the desktop's Activity page says it)."""

        def title(note_id: str) -> str | None:
            if note_id in titles:
                return titles[note_id] or _("Untitled")
            pending = self.vault.pending_note(note_id)
            if pending is not None:
                return (pending.after or {}).get("title") or _("Untitled")
            return None

        def type_label(type_id: str) -> str:
            kind = types.get(type_id)
            return kind.label if kind else type_id

        return describe(change, title, type_label)

    @api
    def batch_size(self, batch: str) -> dict:
        """How many changes of a batch still stand, to say so before undoing it."""
        return {"count": len(self.vault.changes(status="applied", batch=batch, limit=100_000))}

    @api
    def undo_batch(self, batch: str) -> dict:
        """Undo every change made together with one: an import, a sync round, a session."""
        return {"count": self.vault.revert_batch(batch)}

    @api
    def conflicts(self) -> list[dict]:
        """Synced edits that replaced one made here, each compared from yours to theirs."""
        from zettelapp.core.history import word_diff

        vault = self.vault
        titles = vault.titles(include_trashed=True)
        out = []
        for change in vault.conflicts():
            theirs = next(
                (s for c, s in vault.note_versions(change.target) if c.id == change.id), {}
            )
            mine = change.before or {}
            out.append(
                {
                    "id": change.id,
                    "at": change.at,
                    "note": change.target,
                    "title": titles.get(change.target) or _("Untitled"),
                    "runs": [
                        list(r) for r in word_diff(mine.get("body", ""), theirs.get("body", ""))
                    ],
                }
            )
        return out

    @api
    def resolve_conflict(self, change_id: int, keep_mine: bool) -> dict:
        """Keep the synced edit, or put the one made here back."""
        self.vault.resolve_conflict(change_id, keep_mine)
        return {"ok": True}

    # --- ask your notes -------------------------------------------------------

    @staticmethod
    def _llm_settings() -> Any:
        from zettelapp.core.llm import PROVIDERS, LLMSettings

        provider = settings.get(settings.LLM_PROVIDER) or "anthropic"
        return LLMSettings(
            provider=provider if provider in PROVIDERS else "anthropic",
            model=settings.get(settings.LLM_MODEL, "") or "",
            base_url=settings.get(settings.LLM_BASE_URL, "") or "",
            effort=settings.get(settings.LLM_EFFORT),
        )

    @api
    def ask_setup(self) -> dict:
        """What Ask shows: the providers, whether each needs a key and has one saved (a local
        model needs an address instead), the one chosen with its model and address, whether
        keys persist (the Keystore), and the choices kept from last time."""
        from zettelapp.core import apikeys, secrets
        from zettelapp.core.llm import EFFORTS, PROVIDERS

        cfg = self._llm_settings()
        providers = [
            {
                "id": p.id,
                "label": p.label,
                "has_key": apikeys.has_key(p.id),
                "keys": [
                    {"id": k.id, "label": k.label, "active": k.id == apikeys.active_id(p.id)}
                    for k in apikeys.list_keys(p.id)
                ],
                "default_model": p.default_model,
                "models": list(p.suggested_models),
                "key_url": p.key_url,
                "requires_key": p.requires_key,
                "base_url": p.base_url,
            }
            for p in PROVIDERS.values()
        ]
        return {
            "provider": cfg.info.id,
            "model": cfg.effective_model(),
            "base_url": cfg.base_url,
            "providers": providers,
            "keys_persist": secrets.secrets_available(),
            "privacy_acknowledged": bool(settings.get(settings.LLM_PRIVACY_ACK)),
            "review": bool(settings.get(settings.LLM_REVIEW_CONTEXT)),
            "limit": int(settings.get(settings.LLM_CONTEXT_NOTES)),
            "effort": cfg.effective_effort(),
            "efforts": [{"id": e, "label": _(_EFFORT_LABELS[e])} for e in EFFORTS],
        }

    @api
    def set_ask_provider(self, provider: str, model: str = "", base_url: str = "") -> dict:
        """Ask *provider* from now on, with *model* (its default when empty) at *base_url*
        (its own when empty): https anywhere, plain http only on this device's network."""
        from zettelapp.core.llm import PROVIDERS, validate_base_url

        info = PROVIDERS.get(provider)
        if info is None:
            raise UnsafeInputError(_("Unknown AI provider: {provider!r}").format(provider=provider))
        model = model.strip()
        base_url = validate_base_url(base_url) if base_url.strip() else ""
        settings.put(settings.LLM_PROVIDER, provider)
        settings.put(settings.LLM_MODEL, "" if model == info.default_model else model)
        settings.put(settings.LLM_BASE_URL, "" if base_url == info.base_url else base_url)
        return self.ask_setup()

    @api
    def set_api_key(self, provider: str, key: str) -> dict:
        """Keep *key* as the provider's API key, in place of any kept before; an empty key
        forgets it."""
        from zettelapp.core import apikeys

        for saved in apikeys.list_keys(provider):
            apikeys.delete_key(provider, saved.id)
        if key.strip():
            try:
                apikeys.add_key(provider, "", key)
            except ValueError as exc:  # too long, or the provider unknown
                raise UnsafeInputError(str(exc)) from exc
        return self.ask_setup()

    @api
    def add_api_key(self, provider: str, label: str, key: str) -> dict:
        """Keep *key* under the name *label* as one of the provider's keys, the one used now."""
        from zettelapp.core import apikeys

        try:
            apikeys.add_key(self._provider_id(provider), label, key)
        except ValueError as exc:  # empty or too long
            raise UnsafeInputError(str(exc)) from exc
        return self.ask_setup()

    @api
    def rename_api_key(self, provider: str, key_id: str, label: str) -> dict:
        from zettelapp.core import apikeys

        apikeys.rename_key(self._provider_id(provider), key_id, label)
        return self.ask_setup()

    @api
    def use_api_key(self, provider: str, key_id: str) -> dict:
        """Ask with the saved key *key_id* from now on."""
        from zettelapp.core import apikeys

        apikeys.set_active(self._provider_id(provider), key_id)
        return self.ask_setup()

    @api
    def delete_api_key(self, provider: str, key_id: str) -> dict:
        from zettelapp.core import apikeys

        apikeys.delete_key(self._provider_id(provider), key_id)
        return self.ask_setup()

    @staticmethod
    def _provider_id(provider: str) -> str:
        from zettelapp.core.llm import PROVIDERS

        if provider not in PROVIDERS:
            raise UnsafeInputError(_("Unknown AI provider: {provider!r}").format(provider=provider))
        return provider

    @api
    def ask_test(self, provider: str, model: str = "", base_url: str = "") -> dict:
        """Reach *provider* with its key in use, as the desktop's Test connection: what it said."""
        from zettelapp.core import apikeys
        from zettelapp.core.llm import LLMSettings, test_connection, validate_base_url

        cfg = LLMSettings(
            provider=self._provider_id(provider),
            model=model.strip(),
            base_url=validate_base_url(base_url) if base_url.strip() else "",
            effort=settings.get(settings.LLM_EFFORT),
        )
        return {"text": test_connection(cfg, apikeys.active_secret(provider))}

    @api
    def set_ask_options(
        self,
        review: bool | None = None,
        limit: int | None = None,
        privacy_acknowledged: bool | None = None,
        effort: str | None = None,
    ) -> dict:
        """Remember how Ask sends notes: reviewed first or not, how many at most, whether the
        privacy notice needs showing again, and how much Claude thinks first (its effort)."""
        from zettelapp.core.llm import EFFORTS

        if effort in EFFORTS:  # anything else keeps the effort chosen before
            settings.put(settings.LLM_EFFORT, effort)
        if review is not None:
            settings.put(settings.LLM_REVIEW_CONTEXT, bool(review))
        if limit is not None:
            settings.put(settings.LLM_CONTEXT_NOTES, max(1, min(50, int(limit))))
        if privacy_acknowledged is not None:
            settings.put(settings.LLM_PRIVACY_ACK, bool(privacy_acknowledged))
        return self.ask_setup()

    @api
    def ask_context(self, question: str, note_id: str = "") -> list[dict]:
        """The notes a question would send: the most relevant, up to the limit, beginning with
        *note_id* (the note asked about, if any) and as much as the provider takes."""
        from zettelapp.core.llm import retrieve_context

        info = self._llm_settings().info
        context = retrieve_context(
            self.vault.all_notes(),
            question,
            int(settings.get(settings.LLM_CONTEXT_NOTES)),
            focus_ids=[note_id] if note_id else [],
            max_chars=info.max_context_chars,
        )
        return [{"id": n.id, "title": n.title or _("Untitled")} for n in context]

    @api
    def ask_start(self, question: str, note_ids: list[str]) -> dict:
        """Send the question with these notes, packed as the desktop packs them, and stream
        the answer in a thread of its own: ask_poll reads it. Any answer still coming stops."""
        from zettelapp.core import apikeys
        from zettelapp.core.llm import pack_context, stream_answer

        for running in self._asks.values():
            running.stop.set()
        self._asks.clear()
        cfg = self._llm_settings()
        info = cfg.info
        key = apikeys.active_secret(info.id)
        wanted = set(note_ids)
        notes = [n for n in self.vault.all_notes() if n.id in wanted]
        context = pack_context(notes, note_ids, max_chars=info.max_context_chars)
        job = _Ask(question, context)
        self._asks[job.id] = job
        threading.Thread(
            target=job.run, args=(stream_answer(cfg, key, question, context),), daemon=True
        ).start()
        return {"job": job.id, "provider": info.label, "sent": len(context)}

    @api
    def ask_poll(self, job: str) -> dict:
        """The answer so far, and whether it is still coming ("running"), "done", "stopped"
        or "failed" (with the error)."""
        ask = self._asks.get(job)
        if ask is None:
            return {"text": "", "state": "stopped", "error": ""}
        return {"text": ask.text, "state": ask.state, "error": ask.error}

    @api
    def ask_stop(self, job: str) -> dict:
        if ask := self._asks.get(job):
            ask.stop.set()
        return {"ok": True}

    @api
    def ask_save(self, job: str) -> dict:
        """The answer as a new note tagged #ai-answer, its sources listed with *cites* links,
        as the desktop saves one."""
        ask = self._asks.get(job)
        if ask is None or not ask.text.strip():
            raise VaultError(_("There is no answer to save yet."))

        def alias(title: str) -> str:
            return "".join(c for c in (title or _("Untitled")) if c not in "[]|")

        sources = "\n".join(f"- cites:: [[{n.id}|{alias(n.title)}]]" for n in ask.sources)
        body = f"{ask.text.strip()}\n\n## {_('Sources')}\n\n{sources}\n"
        note = self.vault.create_note(title=ask.question[:120], body=body, tags=["ai-answer"])
        return {"id": note.id}

    # --- import and export ----------------------------------------------------

    @staticmethod
    def _temp_dir_ready() -> None:
        """Make sure the temporary directory exists: it lies in the app's cache, which Android
        may empty whenever storage runs low, while the app runs too. Importing a zip and
        writing an Anki package both go through it."""
        if tmp := os.environ.get("TMPDIR"):  # set by Chaquopy
            os.makedirs(tmp, exist_ok=True)

    @api
    def export_formats(self) -> list[dict]:
        """What the notes can be exported as, in the desktop's order and words."""
        from zettelapp.core.export import FORMATS

        return [
            {
                "key": f.key,
                "label": _(f.label),
                "extension": f.extension,
                "description": _(f.description),
            }
            for f in FORMATS
        ]

    @api
    def export_vault(
        self,
        fmt: str,
        path: str,
        around: str | None = None,
        depth: int = 2,
        tag: str | None = None,
    ) -> dict:
        """The notes outside the trash, or a scope of them (a note and those up to *depth*
        links away, or a tag's), written to *path* in a desktop export format (in the app's
        cache; the app then copies it where the person chose)."""
        from zettelapp.core.export import FORMATS_BY_KEY, export

        if fmt not in FORMATS_BY_KEY:
            raise ValueError(f"Unknown export format: {fmt}")
        self._temp_dir_ready()
        vault = self.vault
        wanted = self._quiz_scope(None, around, depth, tag)
        result = export(
            vault,
            fmt,
            [n.id for n in vault.all_notes() if wanted is None or n.id in wanted],
            path,
            title=vault.name,
            deck_name=settings.get(settings.ANKI_DECK),
        )
        return {
            "notes": result.notes,
            "links": result.links,
            "cards": result.cards,
            "images": result.assets,
        }

    # --- sync through a folder ------------------------------------------------
    # Python can't open the content:// folder the user picked, so the app copies the folder's
    # logs into a staging folder (a log only ever grows: each side takes the longer copy),
    # runs these on it, and copies back this device's log and the pictures each side lacks.

    @api
    def sync_check(self, folder: str) -> dict:
        """What the staged logs say before a round: whether this vault already syncs there,
        the other vaults that do (each with its devices and notes), and how many notes
        joining one would have to merge or replace."""
        from zettelapp.core.sync_join import folder_vaults, own_notes

        vaults = folder_vaults(Path(folder))
        mine = self.vault.vault_id
        others = [{"id": key, **counts} for key, counts in vaults.items() if key != mine]
        others.sort(key=lambda v: -v["notes"])
        return {"joined": mine in vaults, "others": others, "own_notes": own_notes(self.vault)}

    @api
    def sync_join(self, folder: str, vault_id: str, replace: bool = False) -> dict:
        """Become a device of the vault *vault_id* (core.sync_join): merging this vault's own
        notes into it, or replacing them after a backup copy of the vault."""
        from zettelapp.core.sync_join import join_vault
        from zettelapp.paths import backups_dir

        if not vault_id.isalnum():  # a vault id is hex; it names files in the folder
            raise UnsafeInputError(_("That is not a vault in the synced folder."))
        backup = ""
        if replace:
            backup = str(self.vault.backup(backups_dir() / "before-joining", keep=5))
        return {**join_vault(self.vault, vault_id, Path(folder), replace), "backup": backup}

    @api
    def sync_round(self, folder: str, target: str = "") -> dict:
        """One round on the staged logs; then the log to copy back, and the pictures the
        notes show that this vault holds (*have*, in *assets*) and lacks (*need*: the app
        stages the ones the folder has for sync_pictures). *target* names the folder the user
        picked, which the staged copy stands for."""
        from zettelapp.core.sync import own_log_name, picture_needs, sync_folder

        self.vault.end_editing_session()
        result = sync_folder(self.vault, Path(folder), target=target)
        have, need = picture_needs(self.vault)
        return {
            **result,
            "own_log": own_log_name(self.vault),
            "have": have,
            "need": need,
            "assets": str(self.vault.assets_dir),
        }

    @api
    def sync_pictures(self, folder: str, names: list[str]) -> dict:
        """Take in the pictures *names* the app copied from the synced folder into the staged
        one (core.sync.take_in_pictures checks each), and clear them from there."""
        from zettelapp.core.sync import PICTURES_DIR, SYNC_DIR, take_in_pictures

        received = take_in_pictures(self.vault, Path(folder), names)
        shutil.rmtree(Path(folder) / SYNC_DIR / PICTURES_DIR, ignore_errors=True)
        return {"received": received}

    # --- sync over Wi-Fi ------------------------------------------------------
    # The app finds the devices with Android's own service discovery (NsdManager) and
    # announces this one; the core serves the logs, pairs and exchanges (core.wifi_sync) and
    # merges through the synced folder's merge, as the desktop does. A phone that keeps
    # another vault than the device it pairs with can join that vault (core.sync_join),
    # when it is the one of the two that is asked (core.wifi_sync.asks_to_join).

    @api
    def wifi_start(self, name: str) -> dict:
        """Serve this vault's logs to paired devices; what the app announces."""
        from zettelapp.core.wifi_sync import PSK_AVAILABLE, vault_ref

        self.wifi_stop()
        if not PSK_AVAILABLE:
            raise VaultError(_("Wi-Fi sync needs Python 3.13 or newer on this machine."))
        self._wifi = _Wifi(self.vault, name)
        return {
            "port": self._wifi.server.port,
            "device": self._wifi.device,
            "ref": vault_ref(self.vault.vault_id),
        }

    @api
    def wifi_stop(self) -> dict:
        if self._wifi is not None:
            self._wifi.server.stop()
            self._wifi = None
        return {}

    @api
    def wifi_status(self) -> dict:
        """The paired devices, the code on screen, and the pairings made from this side
        since the last call (a device typed this phone's code)."""
        from zettelapp.core.wifi_sync import paired_peers

        wifi = self._wifi
        # Taken before the list is read: the server thread stores a device before it
        # reports it, so each one reported here is in the list too.
        paired = wifi.drain() if wifi else []
        peers = [
            {
                "device": device,
                "name": peer.name,
                "address": peer.address,
                "port": peer.port,
                "guessable": peer.guessable,
            }
            for device, peer in paired_peers().items()
        ]
        return {
            "running": wifi is not None,
            "peers": sorted(peers, key=lambda p: (p["name"].lower(), p["device"])),
            "code": wifi.code.value if wifi else "",
            "paired": paired,
        }

    @api
    def wifi_pairing(self, on: bool) -> dict:
        """Show a pairing code (a new one each time), or stop answering it."""
        code = self._running_wifi().code
        if on:
            code.show()
        else:
            code.hide()
        return {"code": code.value}

    @api
    def wifi_pair(self, host: str, port: int, code: str) -> dict:
        """Pair with the device at *host*:*port* through the code it shows."""
        from zettelapp.core.wifi_sync import WifiSyncError, pair_with, remember_peer

        wifi = self._running_wifi()
        code = "".join(ch for ch in code if ch.isdigit())
        if len(code) != 9:
            raise UnsafeInputError(_("The code has nine digits."))
        try:
            mine = self.vault.vault_id
            done = pair_with(
                host, int(port), code, wifi.device, wifi.name, mine, wifi.port, kind="phone"
            )
        except WifiSyncError as error:
            raise VaultError(_("Could not pair: {reason}").format(reason=error)) from error
        remember_peer(done.peer, done.key, name=done.name, address=host, port=int(port))
        wifi.refresh()  # or this phone's own server would refuse the computer it paired with
        wifi.vaults[done.peer] = done.vault_id
        return {
            "device": done.peer,
            "name": done.name,
            "other_vault": bool(done.vault_id) and done.vault_id != self.vault.vault_id,
        }

    @api
    def wifi_offer(self, device: str, host: str, port: int) -> dict:
        """The paired device keeps another vault: bring its logs here and count what
        joining it would mean (its notes, and this phone's own)."""
        from zettelapp.core.sync_join import folder_vaults, own_notes

        vault_id = self._running_wifi().vaults.get(device, "")
        if not vault_id:
            raise VaultError(_("Pair with the device again to join its vault."))
        self._exchange(device, host, port, vault_id)
        notes = folder_vaults(self.vault.folder).get(vault_id, {}).get("notes", 0)
        return {"notes": notes, "own_notes": own_notes(self.vault)}

    @api
    def wifi_join(self, device: str, host: str, port: int, replace: bool = False) -> dict:
        """Become a device of the paired device's vault (merging this phone's notes into
        it, or replacing them after a backup), then sync with it."""
        from zettelapp.core.sync_join import join_vault
        from zettelapp.paths import backups_dir

        wifi = self._running_wifi()
        vault_id = wifi.vaults.get(device, "")
        if not vault_id:
            raise VaultError(_("Pair with the device again to join its vault."))
        self.vault.end_editing_session()
        backup = ""
        if replace:
            backup = str(self.vault.backup(backups_dir() / "before-joining", keep=5))
        joined = join_vault(self.vault, vault_id, self.vault.folder, replace)
        wifi.vaults.pop(device, None)
        self._layouts.clear()
        self._groups = None
        started = self.wifi_start(wifi.name)  # the vault has a new id: serve and announce that
        return {**joined, "backup": backup, **self.wifi_round(device, host, port), **started}

    @api
    def wifi_round(self, device: str, host: str, port: int) -> dict:
        """One round with a paired device: the entries each side lacks travel, then the
        merge runs here."""
        self.wifi_exchange(device, host, port)
        return self.wifi_merge()

    @api
    def wifi_exchange(self, device: str, host: str, port: int) -> dict:
        """The first half of wifi_round, which takes as long as the network does. The app
        saves what was typed meanwhile before it asks for wifi_merge."""
        self.vault.end_editing_session()
        before = self._wifi_sync_logs()  # this phone's edits go too
        found = self._exchange(device, host, port, self.vault.vault_id)
        self._wifi_exchanged = (before, found["name"])
        return {"ok": True}

    @api
    def wifi_merge(self) -> dict:
        """Apply what the last wifi_exchange brought; the counts are those of both halves."""
        before, name = self._wifi_exchanged
        after = self._wifi_sync_logs()
        counts = {key: before[key] + after[key] for key in ("exported", "imported", "conflicts")}
        return {**after, **counts, "name": name}

    def _wifi_sync_logs(self) -> dict:
        from zettelapp.core.sync import sync_folder

        device = self._running_wifi().device
        return sync_folder(self.vault, self.vault.folder, device=device, state="sync-wifi")

    @api
    def wifi_merge_logs(self) -> dict:
        """For a device that syncs with this phone (see wifi_listener): this phone's edits
        into its log, and what the device left here into the vault."""
        wifi = self._running_wifi()
        try:
            self.vault.end_editing_session()
            return self._wifi_sync_logs()
        finally:
            wifi.merged.set()

    @api
    def wifi_forget(self, device: str) -> dict:
        from zettelapp.core.wifi_sync import forget_peer

        forget_peer(device)
        if self._wifi is not None:
            self._wifi.refresh()
        return {}

    def _running_wifi(self) -> _Wifi:
        if self._wifi is None:
            raise VaultError(_("Turn on Wi-Fi sync first."))
        return self._wifi

    def _exchange(self, device: str, host: str, port: int, vault_id: str) -> dict:
        from zettelapp.core.wifi_sync import WifiSyncError, paired_peers, remember_peer, round_with

        wifi = self._running_wifi()
        peer = paired_peers().get(device)
        if peer is None:
            raise VaultError(_("That device is not paired."))
        try:
            found = round_with(
                host,
                int(port),
                self.vault.folder,
                vault_id,
                wifi.device,
                device,
                peer.key,
                name=wifi.name,
            )
        except WifiSyncError as error:
            name = peer.name or device[:8]
            raise VaultError(
                _("Could not sync with {name}: {reason}").format(name=name, reason=error)
            ) from error
        remember_peer(device, name=found["name"], address=host, port=int(port))
        return found

    @api
    def send_to_ankidroid(self) -> dict:
        """Every flashcard sent to AnkiDroid on this phone, into the deck the desktop sends to:
        new cards added, the ones sent before updated (each remembers its AnkiDroid note), as
        the desktop syncs with AnkiConnect. The app has asked for AnkiDroid's permission."""
        from java import jclass  # type: ignore[import-not-found]

        from zettelapp.core.anki import AnkiDroidSync, anki_renderer, build_payloads

        vault = self.vault
        cards = vault.cards_for_notes()
        if not cards:
            raise VaultError(_("There are no flashcards to send."))
        notes = {n.id: n for n in vault.all_notes()}
        renderer = anki_renderer(
            vault.resolve_title, lambda i: notes[i].display_title if i in notes else i
        )
        payloads = build_payloads(cards, notes, vault.vault_id, renderer)
        bridge = jclass("com.dutrairs.zettelapp.core.AnkiDroid")
        report = AnkiDroidSync(bridge).sync(
            payloads, settings.get(settings.ANKI_DECK), vault.asset_path, vault.set_anki_note_id
        )
        return {
            "added": report.added,
            "updated": report.updated,
            "failed": report.failed,
            "errors": report.errors[:5],
        }

    # --- backups and history ---------------------------------------------------

    def _backup_folder(self) -> Path:
        """Where this vault's daily copies go, named as the desktop names its folder."""
        from zettelapp.core.security import safe_filename
        from zettelapp.paths import backups_dir

        vault = self.vault
        return backups_dir() / f"{safe_filename(vault.name)}-{vault.vault_id[:8]}"

    def _daily_backup(self) -> None:
        """A copy of the database once a day, when the app opens the vault, as on the
        desktop, keeping the newest few (Settings ▸ Backups)."""
        if not settings.get(settings.BACKUP_ENABLED):
            return
        folder = self._backup_folder()
        if Vault.last_backup_date(folder) == date.today():
            return
        try:
            self.vault.backup(folder, int(settings.get(settings.BACKUP_KEEP)))
        except (OSError, sqlite3.Error):
            log.exception("Automatic backup failed")

    @api
    def backup_info(self) -> dict:
        folder = self._backup_folder()
        last = Vault.last_backup_date(folder)
        return {
            "enabled": bool(settings.get(settings.BACKUP_ENABLED)),
            "keep": int(settings.get(settings.BACKUP_KEEP)),
            "copies": len(list(folder.glob("zettel-*.db"))),
            "last": last.isoformat() if last else "",
        }

    @api
    def backup_now(self) -> dict:
        keep = int(settings.get(settings.BACKUP_KEEP))
        try:
            path = self.vault.backup(self._backup_folder(), keep)
        except (OSError, sqlite3.Error) as exc:
            raise VaultError(str(exc)) from exc
        return {**self.backup_info(), "name": path.name}

    @api
    def clear_history(self) -> dict:
        """Forget every note's history (changes waiting for approval stay)."""
        self.vault.clear_history()
        return {"ok": True}

    @api
    def anki_summary(self, path: str) -> dict:
        """The decks and note types of an Anki package the app staged, with the default
        choices, for the import screen. The package stays open for anki_preview until
        import_file or anki_close."""
        from zettelapp.core.anki_import import summarize
        from zettelapp.core.anki_package import open_package

        self._temp_dir_ready()
        self.anki_close()
        try:
            package = open_package(path)
        except (ValueError, OSError) as exc:  # as import_file reports them
            raise UnsafeInputError(str(exc)) from exc
        self._anki = (path, package)
        return summarize(package)

    @api
    def anki_preview(self, path: str, options: dict, type_id: int, index: int = 0) -> dict:
        """What the note number *index* of a note type becomes under *options* (the
        desktop's AnkiOptions, as JSON): its title and tags, and its text and flashcards as
        HTML."""
        from zettelapp.core.anki_import import options_from_dict, preview

        if self._anki is None or self._anki[0] != path:
            self.anki_summary(path)
        assert self._anki is not None
        shown = preview(self._anki[1], options_from_dict(options), int(type_id), int(index))
        renderer = self._renderer(reading=True)
        if shown.get("body"):
            shown["body"] = renderer.render(shown["body"])
        for card in shown.get("cards", []):
            card["front"], card["back"] = (
                renderer.render(card["front"]),
                renderer.render(card["back"]),
            )
        return shown

    @api
    def anki_close(self) -> dict:
        if self._anki is not None:
            self._anki[1].close()
            self._anki = None
        return {"ok": True}

    @api
    def import_file(self, path: str, anki: dict | None = None) -> dict:
        """Import a file the app copied out of its content URI, under its own name (the history
        names the import after it): a ZettelApp archive or JSON export, a Markdown file or a
        zip of them, an Evernote export, or an Anki package, whose notes and cards become what
        *anki* says (AnkiOptions as JSON). *opened* is the new note when there is just one, as
        when a Markdown file is opened from another app."""
        from zettelapp.core.anki_import import options_from_dict
        from zettelapp.core.importer import import_path

        self._temp_dir_ready()
        self.anki_close()
        vault = self.vault
        before = {n.id for n in vault.all_notes()}
        options = options_from_dict(anki) if anki is not None else None
        try:
            result = import_path(vault, Path(path), options)
        except (ValueError, OSError) as exc:  # as the desktop reports them
            raise UnsafeInputError(str(exc)) from exc
        new = [n.id for n in vault.all_notes() if n.id not in before]
        return {
            "notes": result.notes,
            "links": result.links,
            "cards": result.cards,
            "images": result.images,
            "skipped": result.skipped,
            "warnings": result.warnings,
            "opened": new[0] if len(new) == 1 else None,
        }


def _unit_box(positions: dict[str, tuple[float, ...]]) -> dict[str, tuple[float, ...]]:
    """A layout (2D or 3D) scaled into the box 0..1 on every axis, keeping its proportions
    and centred."""
    if not positions:
        return {}
    dims = len(next(iter(positions.values())))
    lows = [min(p[d] for p in positions.values()) for d in range(dims)]
    highs = [max(p[d] for p in positions.values()) for d in range(dims)]
    span = max(h - lo for h, lo in zip(highs, lows, strict=True)) or 1.0
    mids = [(h + lo) / 2 for h, lo in zip(highs, lows, strict=True)]
    return {
        node: tuple(0.5 + (p[d] - mids[d]) / span for d in range(dims))
        for node, p in positions.items()
    }


def _graph_nodes(ids, notes, links, positions, group_of, extras) -> list[dict]:
    degree: dict[str, int] = {}
    for l in links:
        degree[l.src] = degree.get(l.src, 0) + 1
        degree[l.dst] = degree.get(l.dst, 0) + 1
    nodes = []
    for i in ids:
        if i not in positions:
            continue
        p = positions[i]
        group = group_of.get(i)
        node = {
            "id": i,
            "title": notes[i].display_title,
            "tags": notes[i].tags,
            "x": round(p[0], 4),
            "y": round(p[1], 4),
            "degree": degree.get(i, 0),
            "group": group if group is not None and group < MAX_GROUP_COLORS else None,
            "extra": sorted(g for g in extras.get(i, ()) if g < MAX_GROUP_COLORS),
        }
        if len(p) > 2:
            node["z"] = round(p[2], 4)
        nodes.append(node)
    return nodes


def _card_dict(card: Flashcard) -> dict:
    from zettelapp.core.textutil import cloze_back, cloze_front

    cloze = card.kind == "cloze"
    return {
        "id": card.id,
        # A cloze shows its blanks on the front and the filled-in text on the back.
        "front": cloze_front(card.front) if cloze else card.front,
        "back": cloze_back(card.front) if cloze else card.back,
        "kind": card.kind,
        "from_text": card.source == "inline",
        "text_front": card.front,  # as written, for the flashcard editor
        "text_back": card.back,
    }


def _type_help(
    choices: list[type_names.TypeChoice], tail: str, create: str, back: int, ahead: int
) -> dict:
    return {
        "choices": [
            {"insert": c.name + tail, "label": c.label, "type": c.type.id} for c in choices
        ],
        "create": create,
        "create_label": type_names.label_of(create),
        "create_tail": tail,
        "back": back,
        "ahead": ahead,
    }


def _type_dict(lt: LinkType, count: int) -> dict:
    return {
        "id": lt.id,
        "label": lt.label,
        "inverse_label": lt.inverse_label,
        "color": lt.color,
        "directed": lt.directed,
        "builtin": lt.builtin,
        "line_style": lt.line_style,
        "arrow": lt.arrow,
        "start_arrow": lt.start_arrow,
        "transitive": lt.transitive,
        "count": count,
    }


def _legacy_vault_choice() -> str:
    try:
        data = json.loads((local_data_dir() / _LEGACY_PREF).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return str(data.get("vault") or "") if isinstance(data, dict) else ""


def seed_new_vault(vault: Vault) -> None:
    """Fill a new vault with the starter notes, in the interface language."""
    try:
        from zettelapp.core.starter import create_starter_notes

        create_starter_notes(vault)
    except Exception:  # the vault works without them; never block opening it
        log.exception("Could not write the starter notes")


# --- the entry point Kotlin calls --------------------------------------------

_session: Session | None = None


def session() -> Session:
    global _session
    if _session is None:
        _session = Session()
    return _session


class _Ask:
    """An answer streamed in a thread of its own; the Python thread reads it as it grows."""

    def __init__(self, question: str, sources: list) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.question = question
        self.sources = sources
        self.text = ""
        self.state = "running"  # running | done | stopped | failed
        self.error = ""
        self.stop = threading.Event()

    def run(self, chunks) -> None:
        try:
            for chunk in chunks:
                if self.stop.is_set():
                    self.state = "stopped"
                    return
                self.text += chunk
            self.state = "stopped" if self.stop.is_set() else "done"
        except Exception as exc:  # LLMError, or whatever a dropped connection raises
            if type(exc).__name__ == "LLMError":
                self.error = str(exc)
            else:
                log.warning("Ask failed: %s", type(exc).__name__)
                self.error = _("Failed: {error}").format(error=type(exc).__name__)
            self.state = "failed"
        finally:
            chunks.close()  # lets go of the connection, a stopped answer's too


_WIFI_LISTENER = None


def wifi_listener(listener) -> None:
    """The app's: something with a run() method (a java.lang.Runnable on the phone) that makes
    it call wifi_merge_logs soon. It runs on a server thread, which cannot open the vault."""
    global _WIFI_LISTENER
    _WIFI_LISTENER = listener


class _Wifi:
    """Wi-Fi sync while it is on: the server, this device's identity, the code on screen,
    the vault each newly paired device keeps (to offer joining it), and the pairings the
    server made since the app last asked. The server thread only reads the peers'
    snapshot and appends to *paired*, under the lock."""

    def __init__(self, vault: Vault, name: str) -> None:
        from zettelapp.core.pairing import PairingCode
        from zettelapp.core.sync import _device_id
        from zettelapp.core.wifi_sync import SyncServer

        self.name = name[:60]
        self.device = _device_id(vault)
        self.vault_id = vault.vault_id
        self.code = PairingCode()
        self.vaults: dict[str, str] = {}
        self._paired: list[dict] = []
        self._lock = threading.Lock()
        self.merged = threading.Event()  # set by wifi_merge_logs
        self.refresh()
        self.server = SyncServer(
            vault.folder,
            self.vault_id,
            self.device,
            self._key_for,
            self._paired_here,
            self.name,
            self._peer_round,
            kind="phone",
            code=self.code,
        )
        self.port = self.server.start()

    def refresh(self) -> None:
        from zettelapp.core.wifi_sync import paired_peers

        self._peers = paired_peers()

    def _key_for(self, identity: str) -> bytes | None:
        peer = self._peers.get(identity)
        return peer.key if peer else None

    def _paired_here(self, done: PairResult, host: str, port: int) -> None:
        """The server thread: a device typed this phone's code (and said where it serves)."""
        from zettelapp.core.wifi_sync import asks_to_join, remember_peer

        remember_peer(done.peer, done.key, name=done.name, address=host, port=port)
        self.refresh()
        with self._lock:
            if done.vault_id:
                self.vaults[done.peer] = done.vault_id
            other = bool(done.vault_id) and done.vault_id != self.vault_id
            told = {"device": done.peer, "name": done.name, "other_vault": other}
            self._paired.append({**told, "offer": asks_to_join("phone", done.kind, typed=False)})

    def drain(self) -> list[dict]:
        with self._lock:
            done, self._paired = self._paired, []
        return done

    def _peer_round(self, arrived: bool) -> None:
        """The server thread: a paired device syncs with this phone (see SyncServer)."""
        if _WIFI_LISTENER is None:
            return
        self.merged.clear()
        _WIFI_LISTENER.run()
        if not arrived:
            self.merged.wait(5)  # it is about to read this phone's log


def call(method: str, args: str = "") -> str:
    """Run a Session method by name with JSON arguments; JSON back, never an exception."""
    try:
        target = API.get(method)
        if target is None:
            raise LookupError(f"No such method: {method}")
        params = json.loads(args) if args else {}
        return json.dumps({"ok": target(session(), **params)}, ensure_ascii=False)
    except (VaultError, UnsafeInputError) as exc:
        return json.dumps({"error": str(exc)}, ensure_ascii=False)
    except Exception as exc:
        if type(exc).__name__ == "LLMError":  # core.llm's, imported only when it is used
            return json.dumps({"error": str(exc)}, ensure_ascii=False)
        log.exception("Android call %s failed", method)
        message = _("Failed: {error}").format(error=f"{type(exc).__name__}: {exc}")
        return json.dumps({"error": message, "bug": True}, ensure_ascii=False)


def close() -> None:
    """Release the vault (the process is ending, or a test is done)."""
    global _session
    if _session is not None:
        _session.close()
        _session = None
