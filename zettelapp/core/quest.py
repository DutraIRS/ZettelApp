"""The Lost Prince of the Archive: an optional adventure that teaches ZettelApp.

Ten chapters each point at one feature. The app notices when the reader has really used
it (a note created, a link written, a card reviewed…) by comparing a probe of the vault
taken when the chapter began with one taken after each change, so there is never an
"I did it" button; the two chapters that open a page (the graph, Insights) are solved by
the app, which sees its pages. The story is the same on the desktop (zettelapp.ui.quest)
and on Android; only the tasks and hints that name keys and buttons differ (touch_*).

Text is translated when shown; the story is kept in short pieces for translators.
Illustrations are optional files in resources/quest (see docs/quest-images.md).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from zettelapp.core.starter import TITLES as STARTER_TITLES
from zettelapp.i18n import N_, _

if TYPE_CHECKING:
    from zettelapp.core.storage import Vault

_MEDIA_RE = re.compile(r"\]\(\s*<?((?:asset|file):[^)>\s]+)")


# --- what the vault looks like now (probes compared before and after) -------------------


def _titled_notes(vault: Vault) -> set[str]:
    return {n.id for n in vault.all_notes() if n.title.strip()}


def _links(vault: Vault) -> set[tuple[str, str, str]]:
    return {(link.src, link.dst, link.type) for link in vault.all_links()}


def _typed_links(vault: Vault) -> set[tuple[str, str, str]]:
    return {key for key in _links(vault) if key[2] != "related"}


def _tags(vault: Vault) -> set[tuple[str, str]]:
    return {(n.id, tag) for n in vault.all_notes() for tag in n.tags}


def _feedback(vault: Vault) -> set[tuple[tuple[str, str], int]]:
    return set(vault.feedback().items())


def _mindmap_sizes(vault: Vault) -> dict[str, int]:
    def size(node: dict) -> int:
        return 1 + sum(size(child) for child in node.get("children", []))

    return {n.id: size(n.mindmap) for n in vault.all_notes() if n.mindmap}


def _media(vault: Vault) -> set[tuple[str, str]]:
    found = set()
    for note in vault.all_notes():
        found.update((note.id, target) for target in _MEDIA_RE.findall(note.body))
        if note.image:
            found.add((note.id, "picture:" + note.image))
    return found


def _reviews(vault: Vault) -> set[tuple]:
    rows = vault.conn.execute("SELECT card_id, reps, lapses, interval, due FROM reviews")
    return {tuple(row) for row in rows}


def _new(before: set, now: set) -> bool:
    return bool(now - before)


def _mindmap_grew(before: dict[str, int], now: dict[str, int]) -> bool:
    return any(size >= 2 and size > before.get(note, 0) for note, size in now.items())


def _shown(_before: bool, now: bool) -> bool:
    return now


# --- the story ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Chapter:
    key: str  # also the illustration's file name: resources/quest/<key>.png
    glyph: str  # shown when the illustration is missing
    title: str
    story: tuple[str, ...]
    task: str
    hint: str
    clue: tuple[str, ...]
    probe: Callable[[Vault], Any] | None  # None: solved by opening *page*, which the app sees
    solved: Callable[[Any, Any], bool]
    page: str = ""  # "graph" or "insights"
    touch_task: str = ""  # the task and hint on a phone, where they differ
    touch_hint: str = ""


CHAPTERS: list[Chapter] = [
    Chapter(
        "journal",
        "edit",
        N_("The Archivist's Journal"),
        (
            N_(
                "“Rule one of the Archive,” says Quill: “what isn't written down is lost "
                "to the Fog.”"
            ),
            N_("“Start a journal of your search.”"),
        ),
        N_("Create a new note and give it a title, for example “The missing prince”."),
        N_(
            "Click New above the note list, or press Ctrl+N. The title goes at the top of the note."
        ),
        (
            N_(
                "Ink spreads across your note and forms words that aren't yours: “Follow "
                "the silver threads. — Z.”"
            ),
        ),
        _titled_notes,
        _new,
        touch_hint=N_(
            "Tap the + button at the bottom of the screen. The title goes at the top of the note."
        ),
    ),
    Chapter(
        "thread",
        "link",
        N_("The Silver Thread"),
        (
            N_("Silver threads are links: they tie one note to another."),
            N_("The Fog can't swallow a note that is tied to others."),
        ),
        N_("Link a note to another one: in its text, type [[ and pick a title, such as {example}."),
        N_(
            "Type two square brackets, a few letters of a title, then press Enter. "
            "Ctrl+K picks a note from a list."
        ),
        (
            N_(
                "The thread pulls tight. You follow it into the stacks, where every "
                "shelf bears a mark."
            ),
            N_("One mark is scratched in silver: a #."),
        ),
        _links,
        _new,
        touch_hint=N_(
            "While editing, type two square brackets and a few letters of a title, then tap "
            "the title in the list. Or tap Links and suggestions at the top, then Add link."
        ),
    ),
    Chapter(
        "marks",
        "tag",
        N_("Marks on the Shelves"),
        (
            N_("Archivists mark their notes so they can gather them later."),
            N_("Zetto marked every note he wrote."),
        ),
        N_("Give a note a tag."),
        N_(
            "Click Add tag under the title, type a word and press Enter. Or write a word "
            "with # in front of it in the text."
        ),
        (
            N_("Your mark glows, and the shelf slides aside."),
            N_("Behind it is a card in Zetto's hand: “A thread is strongest when it says why.”"),
        ),
        _tags,
        _new,
        touch_hint=N_(
            "While editing, tap Add tag under the title and type a word. Or write a word "
            "with # in front of it in the text."
        ),
    ),
    Chapter(
        "reason",
        "relationship",
        N_("Threads That Say Why"),
        (
            N_("A plain thread only says that two notes are related."),
            N_(
                "Zetto's threads said how: one note supports another, extends it, or is part of it."
            ),
        ),
        N_("Make a typed link: write a link type and two colons before a link, like {example}."),
        N_(
            "The types are supports, contradicts, extends, example, part_of and cites. "
            "Add link… in the side panel lets you choose one too."
        ),
        (
            N_("Your thread hums with meaning."),
            N_("All around you, the shelves begin to whisper the names of notes…"),
        ),
        _typed_links,
        _new,
        touch_hint=N_(
            "The types are supports, contradicts, extends, example, part_of and cites. "
            "Add link in Links and suggestions lets you choose one too."
        ),
    ),
    Chapter(
        "whispers",
        "lightbulb",
        N_("The Whispering Shelves"),
        (
            N_(
                "The Archive knows which notes belong together, and whispers them to "
                "those who listen."
            ),
            N_("It learns from every answer you give."),
        ),
        N_(
            "Under Suggested links on the right, click Link to accept a suggestion, or ✕ "
            "to dismiss one."
        ),
        N_(
            "Suggestions need a note with a few sentences. If none appear, open another "
            "note or write a little more."
        ),
        (N_("The whispers fade, all but one: “Climb to the Map Room and see the Archive whole.”"),),
        _feedback,
        _new,
        touch_task=N_(
            "In a note, tap Links and suggestions, then on Suggestions tap ✓ to accept a "
            "suggestion, or ✕ to dismiss one."
        ),
    ),
    Chapter(
        "map",
        "graph",
        N_("The Map Room"),
        (
            N_("From the Map Room you can see the whole Archive at once."),
            N_("Every note is a star, and every link a line between two stars."),
        ),
        N_("Open the Graph."),
        N_("Click Graph in the bar on the left, or press Ctrl+2."),
        (
            N_(
                "Near your notes, a tiny drawing flickers on the map: a branching tree "
                "in Zetto's hand."
            ),
            N_("It's his plan!"),
        ),
        None,
        _shown,
        page="graph",
        touch_hint=N_("Tap Graph in the navigation bar."),
    ),
    Chapter(
        "plan",
        "mindmap",
        N_("Zetto's Branching Plan"),
        (
            N_(
                "Zetto sketched his plans as mind maps: one idea in the middle, branches "
                "all around."
            ),
            N_("Add a branch of your own."),
        ),
        N_("Open a note's Mind map tab and add an idea."),
        N_(
            "Click Mind map above the note text, then Add idea. In the map, Tab adds a "
            "child idea and Enter a sibling."
        ),
        (
            N_(
                "Your new branch points east, to the gallery where Zetto pinned his "
                "evidence to the walls."
            ),
        ),
        _mindmap_sizes,
        _mindmap_grew,
        touch_task=N_("Open a note's mind map and add an idea."),
        touch_hint=N_(
            "In a note, tap ⋮ and then Mind map, then the + button. Each new idea branches "
            "from the one picked."
        ),
    ),
    Chapter(
        "evidence",
        "image",
        N_("Evidence on the Wall"),
        (
            N_("Pictures, documents and sources are evidence."),
            N_("Pin them to your notes, and the Fog can't take them."),
        ),
        N_("Add a picture to a note, or link a file."),
        N_(
            "Copy an image and press Ctrl+V in the text, or use Insert image or Link to "
            "a file on the toolbar above the note."
        ),
        (
            N_("Behind your evidence, a stone door appears, carved with a riddle."),
            N_("It opens only for those who remember."),
        ),
        _media,
        _new,
        touch_task=N_("Add a picture to a note."),
        touch_hint=N_("While editing a note, tap Picture on the toolbar above the keyboard."),
    ),
    Chapter(
        "riddle",
        "review",
        N_("The Riddle Door"),
        (
            N_("Forgetting is the Fog's only weapon."),
            N_("Flashcards turn it back: every answer you recall makes a memory stronger."),
        ),
        N_(
            "Review a flashcard: open Review, click Start review, show the answer and "
            "grade yourself."
        ),
        N_(
            "Space shows the answer, and keys 1 to 4 grade it. Nothing due? Write a Q: "
            "line and an A: line in a note first."
        ),
        (N_("The door swings open onto a spiral stair. At the top shines the Tower of Insight."),),
        _reviews,
        _new,
        touch_task=N_(
            "Review a flashcard: open Review, tap Start review, show the answer and grade yourself."
        ),
        touch_hint=N_("Nothing due? Write a Q: line and an A: line in a note first."),
    ),
    Chapter(
        "tower",
        "insights",
        N_("The Tower of Insight"),
        (
            N_("From the tower, the whole Archive can be counted: every note, link and tag."),
            N_("What is counted can't hide in the Fog."),
        ),
        N_("Open Insights."),
        N_("Click Insights in the bar on the left, or press Ctrl+3."),
        (),
        None,
        _shown,
        page="insights",
        touch_hint=N_("Tap Insights in the navigation bar."),
    ),
]
CHAPTER_KEYS = [c.key for c in CHAPTERS]

PROLOGUE = (
    N_(
        "The Fog of Forgetting has crept into the Great Archive. Whatever isn't written "
        "down and linked fades into grey."
    ),
    N_("Prince Zetto, keeper of the Archive, went in after it and hasn't come back."),
    N_(
        "His owl, Quill, lands on your desk: “Only a fox's nose can find him. Each clue "
        "hides in a corner of this app. Will you help?”"
    ),
)
FINALE = (
    N_(
        "Counted, linked and remembered, your Archive leaves the Fog nowhere to hide. It "
        "thins and fades, and Prince Zetto steps out of the mist."
    ),
    N_(
        "“You found me by following links,” he smiles. “Write one idea per note, link it "
        "with a reason, and the Fog will never return.”"
    ),
    N_(
        "Beyond the Archive's walls, Ask answers questions from your notes with an AI of "
        "your choice, and MCP lets AI agents read them."
    ),
)
# The phone has no MCP server, so its finale ends on Ask alone.
TOUCH_FINALE = (
    *FINALE[:2],
    N_(
        "Beyond the Archive's walls, Ask answers questions from your notes with an AI of "
        "your choice."
    ),
)


def example(key: str) -> str:
    """A [[link]] to a starter note, in the reader's language, for the tasks' examples."""
    title = _(STARTER_TITLES["atomic" if key == "reason" else "hub"])
    return f"supports::[[{title}]]" if key == "reason" else f"[[{title}]]"


def lines(pieces: tuple[str, ...]) -> str:
    return "\n".join(_(piece) for piece in pieces)
