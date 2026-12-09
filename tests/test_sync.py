"""Device sync through a synced folder: deterministic merge, no conflicts, convergence."""

import json
import shutil
import time

import pytest

from tests.conftest import tiny_png
from zettelapp.core.models import new_mindmap_node
from zettelapp.core.storage import Vault
from zettelapp.core.sync import Clock, Stamp, picture_needs, read_ops, sync_folder


@pytest.fixture
def twins(tmp_path):
    """One vault and a wholesale copy of it (a second device holding the same vault)."""
    a = Vault.open(tmp_path / "vault")
    a.create_note("Seed", "start", tags=["idea"])
    a.close()
    shutil.copytree(tmp_path / "vault", tmp_path / "copy")
    a = Vault.open(tmp_path / "vault")
    b = Vault.open(tmp_path / "copy")
    yield a, b
    a.close()
    b.close()


def _round(vault, folder, device):
    time.sleep(0.002)  # rounds on real machines are milliseconds apart; so are these
    result = sync_folder(vault, folder, device=device)
    vault._changed("notes")  # wake the UI as a real round would
    return result


def test_stamps_order_total_and_clock_moves_forward():
    clock = Clock("a")
    first = clock.tick()
    second = clock.tick()
    assert first.order() < second.order()  # same millisecond: the counter breaks the tie
    received = Stamp(first.wall + 5, 0, "b")
    after = clock.update(received)
    assert after.wall >= received.wall  # the clock never goes back


def test_log_roundtrip(tmp_path):
    from zettelapp.core.sync import append_ops

    path = tmp_path / "log.zsync"
    ops = [{"stamp": [1, 0, "a"], "note": {"id": "n1"}}]
    append_ops(path, ops)
    append_ops(path, ops)  # appended, never rewritten
    entries, offset = read_ops(path, 0)
    assert len(entries) == 2
    assert read_ops(path, offset) == ([], offset)  # nothing new after the cursor
    path.write_bytes(path.read_bytes() + b'{"partial": tru')  # a peer writing right now
    entries, offset = read_ops(path, offset)
    assert entries == []  # an unfinished line is left for the next round


def test_notes_travel_between_devices(twins, tmp_path):
    a, b = twins
    folder = tmp_path / "folder"
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    note = b.all_notes()[0]
    assert note.title == "Seed" and note.tags == ["idea"]

    note.body = "edited on B with #plain"
    b.save_note(note, touch=False)
    _round(b, folder, "devB")
    _round(a, folder, "devA")
    assert a.get_note(note.id).body == "edited on B with #plain"

    # both directions keep working; a second round exports nothing new
    again = _round(a, folder, "devA")
    assert again["exported"] == 0


def test_concurrent_edits_converge_without_conflicts(twins, tmp_path):
    a, b = twins
    folder = tmp_path / "folder"
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    note_id = a.all_notes()[0].id

    # both devices edit the same note before seeing each other
    note_a = a.get_note(note_id)
    note_a.body = "version A"
    a.save_note(note_a, touch=False)
    note_b = b.get_note(note_id)
    note_b.body = "version B"
    b.save_note(note_b, touch=False)

    _round(a, folder, "devA")
    _round(b, folder, "devB")
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    assert a.get_note(note_id).body == b.get_note(note_id).body
    assert a.get_note(note_id).body in ("version A", "version B")  # one state won, everywhere


def test_deletion_and_creation_propagate(twins, tmp_path):
    a, b = twins
    folder = tmp_path / "folder"
    note_id = a.all_notes()[0].id
    fresh = a.create_note("Created on A", "body")
    fresh.mindmap = new_mindmap_node("Idea")
    a.save_note(fresh, touch=False)
    _round(a, folder, "devA")

    a.trash_note(note_id)
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    assert b.get_note(note_id).deleted
    arrived = b.get_note(fresh.id)
    assert arrived is not None and arrived.title == "Created on A"
    assert arrived.mindmap and arrived.mindmap["text"] == "Idea"

    # restoring on B travels back to A
    b.restore_note(fresh.id)
    _round(b, folder, "devB")
    _round(a, folder, "devA")
    assert not a.get_note(fresh.id).deleted


def test_manual_tags_survive_the_trip(twins, tmp_path):
    a, b = twins
    folder = tmp_path / "folder"
    note = a.get_note(a.all_notes()[0].id)
    note.body = "No hashtags here"
    time.sleep(1.1)  # an edit moves the note's time on (one-second resolution)
    a.save_note(note, manual_tags=["pinned"])
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    arrived = b.get_note(note.id)
    assert arrived.tags == ["pinned"]
    assert b.manual_tags(note.id) == ["pinned"]  # still hand-added after the trip


def test_a_broken_line_never_blocks_the_round(tmp_path):
    vault = Vault.open(tmp_path / "v")
    vault.create_note("A", "")
    folder = tmp_path / "folder"
    _round(vault, folder, "devA")
    log = next((folder / ".zettelapp-sync").glob("*.zsync"))
    good = log.read_text(encoding="utf-8")
    log.write_text("this is not json\n" + good, encoding="utf-8")  # pre-log garbage
    entries, _offset = read_ops(log, 0)
    assert entries  # the good entries survive the broken one
    result = sync_folder(vault, folder, device="devA")
    assert result["exported"] == 0  # unchanged notes are not written again
    vault.close()


def test_a_peers_junk_entries_are_skipped_and_its_notes_cleaned(tmp_path):
    """A peer's log may hold entries this version can't read, or fields no save here would
    keep: the round skips the first and cleans the second, and applies the rest."""
    from zettelapp.core.sync import append_ops

    vault = Vault.open(tmp_path / "v")
    folder = tmp_path / "folder"
    _round(vault, folder, "devA")
    good, odd = "20260101120000", "20260101120001"
    wall = int(time.time() * 1000) + 1000

    def state(note_id, **fields):
        when = "2026-01-01T00:00:00+00:00"
        return {"id": note_id, "title": "T", "created": when, "modified": when, **fields}

    dirty = state(
        odd,
        title={"not": "text"},
        url="javascript:alert(1)",
        image="../../outside.png",
        tags=["kept", 3, None],
        mindmap="not a map",
    )
    append_ops(
        folder / ".zettelapp-sync" / f"{vault.vault_id}-devB.zsync",
        [
            {"stamp": [wall, 0, "devB"]},  # no note at all
            {"stamp": [wall, 1, "devB"], "note": ["not", "a", "state"]},
            {"stamp": [wall, 2, "devB"], "note": {"id": ["not", "an", "id"]}},
            {"stamp": [wall, 3, "devB"], "note": dirty},
            {"stamp": [wall, 4, "devB"], "note": state(good, title="Good")},
        ],
    )
    _round(vault, folder, "devA")
    assert vault.get_note(good).title == "Good"
    cleaned = vault.get_note(odd)
    assert (cleaned.title, cleaned.url, cleaned.image, cleaned.mindmap) == ("", "", "", None)
    assert cleaned.tags == ["kept"]
    vault.close()


def test_log_lines_are_uniqe_json_objects(tmp_path):
    vault = Vault.open(tmp_path / "v")
    note = vault.create_note("A", "body")
    folder = tmp_path / "folder"
    sync_folder(vault, folder, device="devA")
    log = next((folder / ".zettelapp-sync").glob("*.zsync"))
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["note"]["id"] == note.id and entry["stamp"][2] == "devA"
    vault.close()


def test_a_local_edit_made_between_rounds_is_never_lost(twins, tmp_path):
    """B's edit reaches the folder first, then A edits the same note later in time: A's edit
    must win on both devices — before, A's round imported B's state over it, unsent."""
    a, b = twins
    folder = tmp_path / "folder"
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    note_id = a.all_notes()[0].id

    note_b = b.get_note(note_id)
    note_b.body = "B's edit, earlier"
    b.save_note(note_b)
    _round(b, folder, "devB")
    time.sleep(1.1)  # note times have one-second resolution
    note_a = a.get_note(note_id)
    note_a.body = "A's edit, later"
    a.save_note(note_a)

    result = _round(a, folder, "devA")
    assert result["exported"] == 1  # A's edit went out
    assert a.get_note(note_id).body == "A's edit, later"
    _round(b, folder, "devB")
    assert b.get_note(note_id).body == "A's edit, later"


def test_an_edit_made_after_taking_in_a_peers_state_beats_it(twins, tmp_path):
    """Even when the peer's clock runs ahead: what A edits after receiving B's state is newer."""
    a, b = twins
    folder = tmp_path / "folder"
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    note_id = a.all_notes()[0].id
    note_b = b.get_note(note_id)
    note_b.body = "from B's fast clock"
    note_b.modified = "2099-01-01T00:00:00+00:00"
    b.save_note(note_b, touch=False)
    _round(b, folder, "devB")
    _round(a, folder, "devA")
    assert a.get_note(note_id).body == "from B's fast clock"

    note_a = a.get_note(note_id)
    note_a.body = "A, after reading B"
    a.save_note(note_a)  # its own time is far behind B's stamp
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    assert b.get_note(note_id).body == "A, after reading B"


def test_links_and_cards_written_in_the_text_arrive_with_it(twins, tmp_path):
    a, b = twins
    folder = tmp_path / "folder"
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    seed = a.all_notes()[0]
    # "Early" links to a note created after it, so it arrives first in the round: its link
    # must resolve once "Target" arrives too.
    early = a.create_note("Early", "see [[Target]]")
    time.sleep(1.1)
    target = a.create_note("Target", "")
    linker = a.create_note("Linker", "see [[Seed]]\n\nQ: What grows?\nA: A seed")
    _round(a, folder, "devA")
    _round(b, folder, "devB")

    links = {(l.src, l.dst) for l in b.all_links()}
    assert (linker.id, seed.id) in links
    assert (early.id, target.id) in links
    assert [(c.front, c.back) for c in b.cards_for(linker.id)] == [("What grows?", "A seed")]
    assert _round(b, folder, "devB")["exported"] == 0  # what arrived isn't sent back


def test_a_renamed_note_keeps_the_links_written_to_it_elsewhere(twins, tmp_path):
    a, b = twins
    folder = tmp_path / "folder"
    seed = a.all_notes()[0]
    a.create_note("Linker", "see [[Seed]]")
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    renamed = a.get_note(seed.id)
    renamed.title = "Sprout"
    a.save_note(renamed)  # rewrites [[Seed]] to [[Sprout]] in Linker, here
    _round(a, folder, "devA")
    _round(b, folder, "devB")
    linker = next(n for n in b.all_notes() if n.title == "Linker")
    assert linker.body == "see [[Sprout]]"
    assert (linker.id, seed.id) in {(l.src, l.dst) for l in b.all_links()}


def test_pictures_travel_through_the_folder_both_ways(twins, tmp_path):
    a, b = twins
    folder = tmp_path / "folder"
    seen = a.add_image(tiny_png((200, 30, 30)))
    note = a.create_note("With a picture", f"![](asset:{seen})")
    note.image = seen
    a.save_note(note, touch=False)
    assert _round(a, folder, "devA")["pictures_sent"] == 0  # only when asked for
    sync_folder(a, folder, device="devA", pictures=True)
    assert (folder / ".zettelapp-sync" / "assets" / seen).is_file()

    _round(b, folder, "devB")  # the note arrives without its picture…
    assert picture_needs(b) == ([], [seen])
    result = sync_folder(b, folder, device="devB", pictures=True)  # …which comes when asked
    assert result["pictures_received"] == 1 and b.asset_path(seen) is not None

    taken = b.add_image(tiny_png((30, 200, 30)))
    b.create_note("From the other device", f"![](asset:{taken})")
    assert sync_folder(b, folder, device="devB", pictures=True)["pictures_sent"] == 1
    sync_folder(a, folder, device="devA", pictures=True)
    assert a.asset_path(taken) is not None
    assert not list((folder / ".zettelapp-sync" / "assets").glob("*.part"))


def test_choosing_the_wrong_folder_first_loses_nothing(twins, tmp_path):
    a, b = twins
    wrong, right = tmp_path / "wrong", tmp_path / "right"
    new = a.create_note("New", "made on A")
    _round(a, wrong, "devA")
    assert _round(a, right, "devA")["exported"] == 2
    _round(b, right, "devB")
    assert b.get_note(new.id).body == "made on A"


def test_going_back_to_a_folder_sends_what_changed_meanwhile(twins, tmp_path):
    a, b = twins
    first, second = tmp_path / "first", tmp_path / "second"
    _round(a, first, "devA")
    _round(b, first, "devB")
    new = a.create_note("New", "written while on the other folder")
    _round(a, second, "devA")
    _round(a, first, "devA")
    _round(b, first, "devB")
    assert b.note_exists(new.id)


@pytest.mark.parametrize("emptied", [False, True])
def test_both_devices_moving_to_a_new_folder_still_exchange(twins, tmp_path, emptied):
    a, b = twins
    old = tmp_path / "old"
    ids = iter(f"2026010100{n:04d}" for n in range(100))  # distinct on both devices

    def new_note(vault, body):
        return vault.create_note(body[:8], body, note_id=next(ids))

    for _n in range(5):  # long logs, so the old read positions lie past the new logs' ends
        new_note(a, "x" * 200)
        new_note(b, "y" * 200)
        _round(a, old, "devA")
        _round(b, old, "devB")
    _round(a, old, "devA")
    if emptied:
        shutil.rmtree(old)
    new_folder = old if emptied else tmp_path / "new"
    mine, theirs = new_note(a, "after on A"), new_note(b, "after on B")
    _round(a, new_folder, "devA")
    _round(b, new_folder, "devB")
    _round(a, new_folder, "devA")
    assert a.note_exists(theirs.id) and b.note_exists(mine.id)
    assert a.count_notes() == b.count_notes()
    assert not a.conflicts() and not b.conflicts()  # the same states again are not news
    third = Vault.open(tmp_path / "third")  # a device that reads the new folder only
    third._set_meta("vault_id", a.vault_id)
    third.conn.commit()
    _round(third, new_folder, "devC")
    assert third.count_notes() == a.count_notes()
    third.close()
