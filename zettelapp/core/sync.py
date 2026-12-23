"""Syncing a vault across devices through a user-synced folder.

Every device appends its note states to its own log file inside a folder the user
keeps synchronised (Dropbox, Nextcloud, a USB drive, a self-hosted WebDAV mount…).
A log is JSON Lines: one note state per line, stamped with the time the note was
edited, never below the stamp of the state it was edited from (the hybrid-logical-
clock rule, per note), so the entries order the same way on every device. Merging
takes, for each note, the state with the greatest stamp — the same winner everywhere,
so concurrent edits converge without a server and without conflicts. A round sends
what changed here before it weighs what came in, so an edit made between rounds can
lose to a later one but never goes unsent. Each peer log is read from where the
device last left off (the entries are append-only), so a round only walks what is new.
A folder that is new to the vault (another one was chosen, or its logs were removed) gets
every note again, and the logs there are read from their start.

What moves is the notes: text, title, source, picture reference, tags (with which
of them were added by hand), mind map, alarm and deletion; and, when asked for,
the pictures the notes show, in the folder's own assets folder (named by their
content, so a copy never overwrites a different picture). What does not: other
assets, the links table (links written in the text come back with the text), and
the review history.

A vault copied wholesale to a new device keeps its vault id (so the note ids and
the log prefix still match), while the device id lives in the machine's settings —
so the two copies become two devices the moment they sync from different machines.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
import uuid
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from itertools import chain
from pathlib import Path

from zettelapp import settings
from zettelapp.core.models import Note, local_time, utc_now
from zettelapp.core.security import is_valid_asset_name, is_valid_note_id

SYNC_DIR = ".zettelapp-sync"
LOG_SUFFIX = ".zsync"
PICTURES_DIR = "assets"  # under SYNC_DIR: the pictures the notes show
_PICTURE_REF_RE = re.compile(r"asset:([0-9a-f]{20}\.(?:png|jpg|gif|webp|bmp))")
STATE_DIR = "sync"  # meta keys live under this prefix
MAX_BODY_BYTES = 6_000_000  # refuse to write a log line that can't travel well
_MAX_TICK = 10**18  # a stamp's time and counter stay far below this, whatever the clock says


class Stamp:
    """A hybrid logical clock stamp: wall time, a tie-break counter, and the device.

    Stamps order total: wall first, then the counter, then the device id — so two
    devices that note an edit at the same millisecond still agree on the winner."""

    __slots__ = ("wall", "counter", "device")

    def __init__(self, wall: int, counter: int, device: str):
        self.wall, self.counter, self.device = wall, counter, device

    @classmethod
    def from_list(cls, parts: list) -> Stamp:
        """A stamp this device kept (see from_peer for one in a log)."""
        wall, counter, device = parts
        return cls(int(wall), int(counter), str(device))

    @classmethod
    def from_peer(cls, parts: object) -> Stamp | None:
        """The stamp of a log entry, or None when it isn't one. Every later round compares
        and stores it, so an odd number or device id must not get past here."""
        if not isinstance(parts, list) or len(parts) != 3:
            return None
        wall, counter, device = parts
        if not all(type(n) is int and 0 <= n < _MAX_TICK for n in (wall, counter)):
            return None
        if not isinstance(device, str) or not 0 < len(device) <= 128 or not device.isprintable():
            return None
        return cls(wall, counter, device)

    def as_list(self) -> list:
        return [self.wall, self.counter, self.device]

    def order(self) -> tuple:
        return (self.wall, self.counter, self.device)

    def __lt__(self, other: Stamp) -> bool:
        return self.order() < other.order()

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Stamp) and self.order() == other.order()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Stamp({self.wall}, {self.counter}, {self.device!r})"


def _now_ms() -> int:
    return int(time.time() * 1000)


class Clock:
    """One device's hybrid logical clock (Kulkarni et al. 2014): wall time, advanced by
    received stamps, with a counter for ticks and receptions at the same millisecond.

    Rounds through a synced folder don't need it (they stamp each change from its note's
    edit time, see local_stamp); live peer-to-peer sync, which stamps changes as they
    happen, will."""

    def __init__(self, device: str, wall: int = 0, counter: int = 0):
        self.device = device
        self.wall, self.counter = wall, counter

    def tick(self) -> Stamp:
        now = _now_ms()
        if now > self.wall:
            self.wall, self.counter = now, 0
        else:
            self.counter += 1
        return Stamp(self.wall, self.counter, self.device)

    def update(self, stamp: Stamp) -> Stamp:
        now = _now_ms()
        if now > max(self.wall, stamp.wall):
            self.wall, self.counter = now, 0
        elif self.wall > stamp.wall:
            self.counter += 1
        elif stamp.wall > self.wall:
            self.wall, self.counter = stamp.wall, stamp.counter + 1
        else:
            self.counter = max(self.counter, stamp.counter) + 1
        return Stamp(self.wall, self.counter, self.device)

    def as_list(self) -> list:
        return [self.wall, self.counter]


def _iso_ms(value: str) -> int:
    """An ISO time as milliseconds since the epoch (0 when it can't be read)."""
    try:
        when = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return 0
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return int(when.timestamp() * 1000)


def local_stamp(modified: str, held: Stamp | None, device: str) -> Stamp:
    """The stamp of a change made on this device: the time the note was edited, so the
    later of two edits wins wherever they meet — but never below the stamp of the state it
    was edited from. An edit made after taking in a peer's state beats that state, even when
    the peer's clock runs ahead (the hybrid-logical-clock rule, applied per note)."""
    wall = _iso_ms(modified)
    if held is not None and wall <= held.wall:
        return Stamp(held.wall, held.counter + 1, device)
    return Stamp(wall, 0, device)


def _log_name(vault_id: str, device: str) -> str:
    return f"{vault_id}-{device[:8]}{LOG_SUFFIX}"


def own_log_name(vault, device: str | None = None) -> str:
    """The name of this device's log for *vault*, the one file a round writes."""
    return _log_name(vault.vault_id, device or _device_id(vault))


def _own_log(folder: Path, vault_id: str, device: str) -> Path:
    return folder / SYNC_DIR / _log_name(vault_id, device)


def peer_logs(folder: Path, vault_id: str, device: str) -> list[Path]:
    """Every other device's log for this vault in the synced folder."""
    logs = sorted((folder / SYNC_DIR).glob(f"{vault_id}-*{LOG_SUFFIX}"))
    return [p for p in logs if p.name != _log_name(vault_id, device)]


def append_ops(path: Path, ops: list[dict]) -> None:
    """Add *ops* to the device's log, one JSON object per line. The log is append-only."""
    if not ops:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        for op in ops:
            fh.write(json.dumps(op, ensure_ascii=False) + "\n")


def read_ops(path: Path, offset: int = 0) -> tuple[list[dict], int]:
    """The complete entries written after *offset* bytes, and the offset to resume from.
    A last line without its newline is still being written by a peer: it is left for the
    next round."""
    entries: list[dict] = []
    end = offset
    with open(path, "rb") as fh:
        fh.seek(offset)
        for line in fh:
            if not line.endswith(b"\n"):
                break
            end += len(line)
            try:
                entry = json.loads(line.decode("utf-8"))
            except (ValueError, RecursionError):
                continue  # a corrupted line never blocks the rest
            if isinstance(entry, dict):
                entries.append(entry)
    return entries, end


def _note_entries(entries: Iterable[dict]) -> Iterator[tuple[str, Stamp, dict]]:
    """The entries that are note states, each with its note's id and its stamp. Any other is
    skipped: one this version can't read must not stop those that follow."""
    for entry in entries:
        stamp, state = Stamp.from_peer(entry.get("stamp")), entry.get("note")
        note_id = state.get("id") if isinstance(state, dict) else None
        if stamp is not None and is_valid_note_id(note_id):
            yield note_id, stamp, entry


def newest_entries(entries: Iterable[dict]) -> dict[str, dict]:
    """The entry with the greatest stamp of each note, by note id."""
    best: dict[str, tuple[Stamp, dict]] = {}
    for note_id, stamp, entry in _note_entries(entries):
        if note_id not in best or best[note_id][0] < stamp:
            best[note_id] = (stamp, entry)
    return {note_id: entry for note_id, (_stamp, entry) in best.items()}


# --- the round ---------------------------------------------------------------------


def _note_state(note: Note, manual: list[str]) -> dict:
    return {
        "id": note.id,
        "title": note.title,
        "body": note.body,
        "url": note.url,
        "image": note.image,
        "created": note.created,
        "modified": note.modified,
        "deleted": note.deleted,
        "alarm": note.alarm,
        "mindmap": note.mindmap,
        "tags": list(note.tags),
        "manual": list(manual),
    }


def _state_key(state: dict) -> str:
    """A stable fingerprint of a note state, to tell 'the same as exported' from 'new'."""
    return json.dumps(state, ensure_ascii=False, sort_keys=True, default=str)


def _meta_get(vault, key: str, default, state: str = STATE_DIR):
    raw = vault.get_meta(f"{state}/{key}")
    return json.loads(raw) if raw else default


def _meta_put(vault, key: str, value, state: str = STATE_DIR) -> None:
    with vault.transaction():  # a bare execute would open a transaction nobody commits
        vault._set_meta(f"{state}/{key}", json.dumps(value, ensure_ascii=False))


def sync_folder(
    vault,
    folder: Path,
    device: str | None = None,
    state: str = STATE_DIR,
    pictures: bool = False,
    target: str = "",
) -> dict:
    """One sync round with the logs in *folder*: export what changed here, import what
    changed elsewhere, apply the greatest stamp per note. Returns the round's counts.
    *device* overrides this machine's identity (tests, and peer-to-peer sync, which
    keeps its own round's state under a different *state* prefix); *pictures* also
    carries the notes' pictures both ways through the folder. *target* names the folder
    when its path doesn't (the phone works on a staged copy of the one the user picked)."""
    vault_id = vault.vault_id
    device = device or _device_id(vault)
    stamps = _meta_get(vault, "stamps", {}, state)  # note id -> stamp list of the state we hold
    exported = _meta_get(vault, "exported", {}, state)  # note id -> state fingerprint sent out
    cursors = _meta_get(vault, "cursors", {}, state)  # peer file name -> bytes read

    own = _own_log(folder, vault_id, device)
    target = target or str(Path(folder).resolve())
    moved = _meta_get(vault, "target", target, state) != target
    new_folder = moved or _unknown_folder(own, stamps, cursors, device)
    if new_folder:
        cursors = {}

    # Export first: a change made here is stamped and in the log before any peer state is
    # weighed against it, so an edit made between rounds can lose to a newer one but is
    # never overwritten unsent.
    ops = _export_changes(vault, stamps, exported, device, resend=new_folder)
    append_ops(own, ops)
    best = _newest_peer_states(folder, vault_id, device, cursors)
    applied, conflicts = _apply_peer_states(vault, best, stamps, exported, device)

    _meta_put(vault, "target", target, state)
    _meta_put(vault, "stamps", stamps, state)
    _meta_put(vault, "exported", exported, state)
    _meta_put(vault, "cursors", cursors, state)
    sent, received = carry_pictures(vault, folder) if pictures else (0, 0)
    return {
        "exported": len(ops),
        "imported": applied,
        "conflicts": conflicts,
        "peers": len(peer_logs(folder, vault_id, device)),
        "pictures_sent": sent,
        "pictures_received": received,
    }


def picture_needs(vault) -> tuple[list[str], list[str]]:
    """The pictures the notes show (in the text or as the title picture), split into those
    this vault holds and those it lacks; notes in the Trash aside."""
    names: set[str] = set()
    for note in vault.all_notes():
        names.update(_PICTURE_REF_RE.findall(note.body))
        if note.image:
            names.add(note.image)
    names = {n for n in names if is_valid_asset_name(n)}
    have = sorted(n for n in names if vault.asset_path(n) is not None)
    return have, sorted(names - set(have))


def _copy_whole(src: Path, dest: Path) -> None:
    """Copy under a temporary name first, so nobody ever reads half a picture."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    shutil.copyfile(src, part)
    os.replace(part, dest)


def carry_pictures(vault, folder: Path) -> tuple[int, int]:
    """Copy into the folder the pictures it lacks, and bring in those this vault lacks
    that another device has put there. How many went each way."""
    shared = folder / SYNC_DIR / PICTURES_DIR
    there = {p.name: p.stat().st_size for p in shared.glob("*") if is_valid_asset_name(p.name)}
    have, need = picture_needs(vault)
    # Another size under the same name is a copy that stopped half way: it is put right.
    sent = [n for n in have if there.get(n) != (vault.assets_dir / n).stat().st_size]
    for name in sent:
        _copy_whole(vault.assets_dir / name, shared / name)
    return len(sent), take_in_pictures(vault, folder, [name for name in need if name in there])


def take_in_pictures(vault, folder: Path, names: list[str]) -> int:
    """Bring in the pictures *names* from the folder; how many came."""
    shared = folder / SYNC_DIR / PICTURES_DIR
    return sum(vault.take_in_image(shared / name) for name in names if is_valid_asset_name(name))


def _unknown_folder(own: Path, stamps: dict, cursors: dict, device: str) -> bool:
    """Whether the folder of our log *own* holds nothing of what this vault knows: no log of
    ours although we have written one, or, for a device that never had anything to say, none
    of the logs it read."""
    if own.exists():
        return False
    if any(stamp[2] == device for stamp in stamps.values()):
        return True
    return not any((own.parent / name).exists() for name in cursors)


def _export_changes(
    vault, stamps: dict, exported: dict, device: str, resend: bool = False
) -> list[dict]:
    """One log entry per note that changed here since the last round, each stamped; with
    *resend*, one for every other note too, under the stamp it already has."""
    ops = []
    notes = vault.all_notes(include_deleted=True)
    for note in sorted(notes, key=lambda n: n.id):
        note_state = _note_state(note, vault.manual_tags(note.id))
        if len(note_state["body"].encode("utf-8")) > MAX_BODY_BYTES:
            continue  # a note too big for a log line is left out rather than wedging it
        key = _state_key(note_state)
        sent = exported.get(note.id) == key
        if sent and not resend:
            continue
        held = stamps.get(note.id)
        if sent and held:  # the same state again: no new stamp, so nobody takes it for an edit
            ops.append({"stamp": held, "base": None, "note": note_state})
            continue
        stamp = local_stamp(note.modified, Stamp.from_list(held) if held else None, device)
        stamps[note.id] = stamp.as_list()
        exported[note.id] = key
        # base: the state this one was edited from, so a peer can tell an edit that built on
        # its own (no conflict) from one made alongside it (a conflict, flagged for the user)
        ops.append({"stamp": stamp.as_list(), "base": held, "note": note_state})
    return ops


def _newest_peer_states(folder: Path, vault_id: str, device: str, cursors: dict) -> dict:
    """The greatest stamp per note across every peer's new entries."""
    logs = []
    for peer in peer_logs(folder, vault_id, device):
        entries, cursors[peer.name] = read_ops(peer, cursors.get(peer.name, 0))
        logs.append(entries)
    return newest_entries(chain.from_iterable(logs))


def _apply_peer_states(
    vault, best: dict, stamps: dict, exported: dict, device: str
) -> tuple[int, int]:
    """Apply each peer state newer than what we hold; how many were applied, and how many of
    them were conflicts."""
    applied = conflicts = 0
    with vault.acting("sync"):  # the journal keeps what each applied state replaced
        for note_id, entry in best.items():
            stamp = Stamp.from_list(entry["stamp"])
            mine = stamps.get(note_id)
            if mine is not None and Stamp.from_list(mine).order() >= stamp.order():
                continue  # what we hold is the same state or a later one
            vault.via = stamp.device  # the device the state comes from
            try:
                key = _state_key(entry["note"])
            except RecursionError:
                continue  # a mind map nested too deep to write down: no note has one
            conflict = (
                mine is not None
                and mine[2] == device  # what we hold is an edit made here…
                and "base" in entry
                and entry["base"] != mine  # …that the peer didn't build on…
                and exported.get(note_id) != key  # …and the texts differ
            )
            if _apply(vault, entry, conflict):
                stamps[note_id] = stamp.as_list()
                exported[note_id] = key
                applied += 1
                conflicts += conflict
    return applied, conflicts


def _device_id(vault) -> str:
    """This machine's sync identity (in the settings, not the vault: a vault copied to
    another machine must become a different device).

    Every vault uses the machine's identity, except a second local vault of the same synced
    vault (one joined from another folder on this machine): sharing the identity would give
    both one log, so neither would see the other's notes. That one gets an identity of its
    own, kept by folder."""
    folder = str(Path(vault.folder).resolve())
    own = _json_setting(settings.SYNC_FOLDER_DEVICES)
    if isinstance(own.get(folder), str):
        return own[folder]
    device = settings.get(settings.SYNC_DEVICE, "")
    if not device:
        device = uuid.uuid4().hex
        settings.put(settings.SYNC_DEVICE, device)
    claims = _json_setting(settings.SYNC_CLAIMS)
    owner = claims.get(vault.vault_id)
    if owner is None or owner == folder or not Path(owner).exists():
        if owner != folder:
            claims[vault.vault_id] = folder
            settings.put(settings.SYNC_CLAIMS, json.dumps(claims))
        return device
    return _own_device(folder)


def _own_device(folder: str) -> str:
    """A new identity for the vault in *folder*, kept for it from now on."""
    own = _json_setting(settings.SYNC_FOLDER_DEVICES)
    own[folder] = uuid.uuid4().hex
    settings.put(settings.SYNC_FOLDER_DEVICES, json.dumps(own))
    return own[folder]


def separate_if_shared(vault, vault_id: str, synced: Path) -> None:
    """Before *vault* joins *vault_id*: when this vault's identity already writes a log of
    that vault in *synced* (another vault on this machine syncs it there), give it an
    identity of its own, so each keeps its own log."""
    if _own_log(synced, vault_id, _device_id(vault)).exists():
        _own_device(str(Path(vault.folder).resolve()))


def _json_setting(key: str) -> dict:
    raw = settings.get(key, "")
    try:
        data = json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _apply(vault, entry: dict, conflict: bool = False) -> bool:
    """Write a peer's note state into the vault (flagged in the journal when it replaced an
    edit made here alongside it). False when the entry is unusable."""
    state = entry["note"]

    def text(key: str) -> str:
        value = state.get(key)
        return value if isinstance(value, str) else ""

    def time_of(key: str) -> str:
        return text(key) if local_time(text(key)) else utc_now()

    def names(key: str) -> list[str]:
        value = state.get(key)
        return [t for t in value if isinstance(t, str) and t] if isinstance(value, list) else []

    mindmap = state.get("mindmap")
    note = Note(
        id=state["id"],
        title=text("title"),
        body=text("body"),
        url=text("url"),
        image=text("image"),
        tags=sorted(set(names("tags"))),
        mindmap=mindmap if isinstance(mindmap, dict) else None,
        created=time_of("created"),
        modified=time_of("modified"),
        deleted=bool(state.get("deleted")),
        alarm=text("alarm"),
    )
    try:
        vault.apply_sync_note(note, tags=names("tags"), manual=names("manual"), conflict=conflict)
    except Exception:  # noqa: BLE001 - one bad entry must not stop the round; it rolled back
        return False
    return True
