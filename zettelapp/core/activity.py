"""What a journal row did, in a sentence: the desktop's Activity page and the phone's history
say it the same way."""

from __future__ import annotations

from collections.abc import Callable

from zettelapp.core.models import Change
from zettelapp.i18n import N_, _

DONE = {
    "note.create": N_("Created «{title}»"),
    "note.edit": N_("Edited «{title}»"),
    "note.trash": N_("Moved «{title}» to the trash"),
    "note.restore": N_("Restored «{title}» from the trash"),
    "note.purge": N_("Deleted a note for good"),
    "link.add": N_("Linked «{src}» → «{dst}» ({type})"),
    "link.remove": N_("Removed the link «{src}» → «{dst}» ({type})"),
    "link.retype": N_("Made the link «{src}» → «{dst}» a {type} link"),
    "link.reverse": N_("Reversed the link «{src}» → «{dst}» ({type})"),
}
# A note's own history: each version, by what made it.
VERSION_ACTIONS = {
    "note.create": N_("Note created"),
    "note.edit": N_("Note edited"),
    "note.trash": N_("Moved to the trash"),
    "note.restore": N_("Restored from the trash"),
}
RESTORED_FIELDS = ("title", "body", "url", "image", "mindmap", "tags", "manual")
RENAMED = N_("Renamed «{old}» to «{title}»")
RESTORED_VERSION = N_("Restored an earlier version of «{title}»")
UNDID_EDIT = N_("Undid a change to «{title}»")


def who(change: Change) -> str:
    """Who made a change, as the history says it."""
    if change.actor == "user":
        return _("You")
    if change.actor == "mcp":
        return change.via or _("AI agent")
    if change.actor == "sync":
        return _("Another device")
    if change.actor == "import":
        return _("Import of {name}").format(name=change.via) if change.via else change.actor
    return change.actor


def is_conflict(change: Change) -> bool:
    """A synced state that replaced an edit made here (looked at or not)."""
    return change.flag in ("conflict", "resolved")


def _renamed(change: Change) -> tuple[str, str] | None:
    """The title an edit left and the one before it, when it changed the title."""
    before, after = change.before or {}, change.after or {}
    if change.action != "note.edit" or not before or not after:
        return None
    old, new = before.get("title"), after.get("title")
    return (old or _("Untitled"), new or _("Untitled")) if old != new else None


def version_label(change: Change) -> str:
    """What made a version of a note, for its history."""
    if change.action == "note.edit":
        if change.flag == "restored":
            return _("Earlier version restored")
        if change.flag == "undone":
            return _("Change undone")
        renamed = _renamed(change)
        if renamed:
            return _("Renamed from «{old}»").format(old=renamed[0])
    return _(VERSION_ACTIONS.get(change.action, change.action))


def describe(
    change: Change,
    title: Callable[[str], str | None],
    type_label: Callable[[str], str],
) -> str:
    """What *change* did. *title* names a note by its id (None when no note has that id any
    more); *type_label* names a link type."""
    before, after = change.before or {}, change.after or {}
    if change.action.startswith("link."):
        link = after or before
        src, dst = link.get("src", ""), link.get("dst", "")
        return _(DONE[change.action]).format(
            src=title(src) or src, dst=title(dst) or dst, type=type_label(link.get("type", ""))
        )
    # A note deleted for good: the change's own snapshot still has its name.
    name = title(change.target) or (after or before).get("title") or change.target
    if change.action == "note.edit":
        if change.flag == "restored":
            return _(RESTORED_VERSION).format(title=name)
        if change.flag == "undone":
            return _(UNDID_EDIT).format(title=name)
        renamed = _renamed(change)
        if renamed:
            return _(RENAMED).format(old=renamed[0], title=renamed[1])
    return _(DONE.get(change.action, change.action)).format(title=name)
