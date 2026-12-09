"""The change journal: every change to notes and links, with who made it and what was there
before (docs/change-journal.md). Also the changes held for the user's approval, undoing a
batch, sync conflicts, and how long the history is kept."""

from __future__ import annotations

import contextlib
import json
import sqlite3
import uuid
import zlib
from datetime import UTC, datetime, timedelta

from zettelapp.core.models import TEXT_ORIGINS, Change, Link, Note, utc_now
from zettelapp.core.security import is_valid_note_id
from zettelapp.core.vault.base import VaultBase, VaultError
from zettelapp.i18n import _

HISTORY_ALL_DAYS = 30  # every version is kept this long
HISTORY_DAILY_DAYS = 365  # then the first of each day, and after this the first of each week
SESSION_MINUTES = 10  # saves of one note closer than this fold into one editing session


def _pack(state: dict | None) -> bytes | None:
    if state is None:
        return None
    return zlib.compress(json.dumps(state, ensure_ascii=False).encode("utf-8"))


def _unpack(blob: bytes | None) -> dict | None:
    if not blob:
        return None
    try:
        state = json.loads(zlib.decompress(blob).decode("utf-8"))
    except (zlib.error, ValueError, UnicodeDecodeError):
        return None
    return state if isinstance(state, dict) else None


def _content(state: dict) -> dict:
    """A note state without its modified time: what an edit must change to count."""
    return {k: v for k, v in state.items() if k != "modified"}


def _when(iso: str) -> datetime:
    when = datetime.fromisoformat(iso)
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def _row_to_change(r: sqlite3.Row) -> Change:
    keys = r.keys()
    return Change(
        id=r["id"],
        at=r["at"],
        updated=r["updated"],
        actor=r["actor"],
        via=r["via"],
        batch=r["batch"],
        action=r["action"],
        target=r["target"],
        status=r["status"],
        before=_unpack(r["before"]),
        after=_unpack(r["after"]),
        reason=r["reason"],
        flag=r["flag"] if "flag" in keys else "",
    )


def link_key(src: str, dst: str, link_type: str) -> str:
    """How the journal names a link: src>dst:type."""
    return f"{src}>{dst}:{link_type}"


class JournalMixin(VaultBase):
    """Recording changes, reading them back, and acting on them."""

    @contextlib.contextmanager
    def _flagged(self, flag: str):
        """Mark the rows journaled inside with *flag* ("restored", "undone"), so the history
        can say what they were rather than only "Edited"."""
        saved, self._flag = self._flag, flag
        try:
            yield
        finally:
            self._flag = saved

    @contextlib.contextmanager
    def acting(
        self,
        actor: str | None = None,
        via: str | None = None,
        new_batch: bool = True,
        batch: str | None = None,
    ):
        """Journal the changes made inside as *actor*, through *via* (an MCP client, a
        device, a file), in a batch of their own unless *new_batch* is False — or in *batch*
        when given (an approved proposal joins the agent's session). The previous identity
        comes back afterwards."""
        saved = (self.actor, self.via, self.batch, self.batch_fixed, self._session_row)
        self.batch_fixed = True
        if actor is not None:
            self.actor = actor
        if via is not None:
            self.via = str(via)[:200]
        if batch is not None:
            self.batch = batch
        elif new_batch:
            self.batch = uuid.uuid4().hex
        self._session_row = None
        try:
            yield
        finally:
            self.actor, self.via, self.batch, self.batch_fixed, self._session_row = saved

    def end_editing_session(self) -> None:
        """The next save of any note starts a new journal row (the user opened a note)."""
        self._session_row = None

    def _note_snapshot(self, note_id: str) -> dict | None:
        """Everything a note's history needs to put it back as it is now."""
        row = self.conn.execute(
            "SELECT title, body, url, image, mindmap, created, modified, deleted, alarm"
            " FROM notes WHERE id = ?",
            (note_id,),
        ).fetchone()
        if row is None:
            return None
        tags = self.conn.execute(
            "SELECT tag, source FROM tags WHERE note_id = ? ORDER BY tag", (note_id,)
        ).fetchall()
        return {
            "id": note_id,
            "title": row["title"],
            "body": row["body"],
            "url": row["url"],
            "image": row["image"],
            "mindmap": row["mindmap"],  # the stored JSON text, kept as is
            "created": row["created"],
            "modified": row["modified"],
            "deleted": bool(row["deleted"]),
            "alarm": row["alarm"],
            "tags": [t["tag"] for t in tags],
            "manual": [t["tag"] for t in tags if t["source"] == "manual"],
        }

    def _journal_note(self, note_id: str, before: dict | None, flag: str = "") -> None:
        """Journal what happened to a note since *before* (its snapshot, None when it didn't
        exist): a creation, a trash, a restore or an edit — or nothing, when only its
        modified time moved."""
        after = self._note_snapshot(note_id)
        if after is None:
            return
        if before is None:
            action = "note.create"
        elif _content(before) == _content(after):
            return
        elif after["deleted"] and not before["deleted"]:
            action = "note.trash"
        elif before["deleted"] and not after["deleted"]:
            action = "note.restore"
        else:
            action = "note.edit"
        # An edit keeps the title it left, so the history can tell a rename.
        title = {"title": after["title"]} if action == "note.edit" else None
        self._journal(action, note_id, before=before, after=title, flag=flag)

    def _journal_link(self, action: str, before: Link | None, after: Link | None) -> None:
        def state(link: Link | None) -> dict | None:
            if link is None:
                return None
            return {"src": link.src, "dst": link.dst, "type": link.type, "origin": link.origin}

        named = before or after
        assert named is not None
        self._journal(
            action, link_key(named.src, named.dst, named.type), state(before), state(after)
        )

    def _journal(
        self,
        action: str,
        target: str,
        before: dict | None = None,
        after: dict | None = None,
        flag: str = "",
    ) -> None:
        """Add a row to the journal, in the transaction of the change itself. Saves of the
        same note by the same actor, one after another and closer than SESSION_MINUTES,
        fold into one row: the editing session keeps the state from before its first save."""
        now = utc_now()
        flag = flag or self._flag
        if action == "note.edit" and self._session_row is not None and not flag:
            last = self.conn.execute(
                "SELECT id, target, actor, batch, status, updated FROM changes"
                " ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if (
                last is not None
                and last["id"] == self._session_row
                and last["target"] == target
                and last["actor"] == self.actor
                and last["batch"] == self.batch
                and last["status"] == "applied"
                and _when(now) - _when(last["updated"]) < timedelta(minutes=SESSION_MINUTES)
            ):
                self.conn.execute(
                    "UPDATE changes SET updated = ?, after = COALESCE(?, after) WHERE id = ?",
                    (now, _pack(after), last["id"]),
                )
                return
        if not self.batch_fixed and (
            self._transaction_depth == 0 or self._batch_operation != self._operation
        ):
            self.batch = uuid.uuid4().hex  # the user's own: one batch per operation
            self._batch_operation = self._operation
        cur = self.conn.execute(
            "INSERT INTO changes (at, updated, actor, via, batch, action, target, status,"
            " before, after, flag) VALUES (?, ?, ?, ?, ?, ?, ?, 'applied', ?, ?, ?)",
            (
                now,
                now,
                self.actor,
                self.via,
                self.batch,
                action,
                target,
                _pack(before),
                _pack(after),
                flag,
            ),
        )
        if action in ("note.create", "note.edit"):
            self._session_row = cur.lastrowid

    def changes(
        self,
        target: str | None = None,
        limit: int = 1000,
        status: str | tuple[str, ...] | None = None,
        actor: str | None = None,
        flag: str | None = None,
        batch: str | None = None,
    ) -> list[Change]:
        """The journal, newest first: every row, or those of one note (and its links) or
        link, narrowed to a status (or several), an actor, a flag or a batch."""
        if not self._table_exists("changes"):
            return []  # a vault from before schema 8, opened read-only
        clauses: list[str] = []
        params: list = []
        if target is not None and is_valid_note_id(target):
            clauses.append("(target = ? OR target LIKE ? OR target LIKE ?)")
            params += [target, f"{target}>%", f"%>{target}:%"]
        elif target is not None:
            clauses.append("target = ?")
            params.append(target)
        if status is not None:
            statuses = (status,) if isinstance(status, str) else tuple(status)
            clauses.append("status IN (" + ", ".join("?" * len(statuses)) + ")")
            params += statuses
        for column, value in (("actor", actor), ("flag", flag), ("batch", batch)):
            if value is not None:
                clauses.append(f"{column} = ?")
                params.append(value)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = self.conn.execute(
            "SELECT * FROM changes" + where + " ORDER BY id DESC LIMIT ?", (*params, limit)
        ).fetchall()
        return [_row_to_change(r) for r in rows]

    def change(self, change_id: int) -> Change | None:
        """One journal row."""
        row = self.conn.execute("SELECT * FROM changes WHERE id = ?", (change_id,)).fetchone()
        return _row_to_change(row) if row else None

    def note_versions(self, note_id: str) -> list[tuple[Change, dict]]:
        """A note's versions, newest first: each change to it, with the note as that change
        left it (the next change's *before*, or the note as it is now)."""
        rows = [
            c
            for c in self.changes(note_id, limit=1_000_000)
            if c.target == note_id
            and c.status in ("applied", "reverted")  # an undone change still happened
            and c.action != "note.purge"
        ]
        state = self._note_snapshot(note_id)
        if state is None:
            return []
        versions = []
        for change in rows:  # newest first: each one's state is the one after it
            versions.append((change, state))
            if change.before is None:
                break  # the creation: nothing came before it
            state = change.before
        return versions

    def restore_version(self, note_id: str, change_id: int) -> Note:
        """Put a note back as the change *change_id* left it: title, text, source, picture,
        mind map and tags. Whether it is in the trash, and its alarm, stay as they are now.
        The restore is itself a change: the text it replaces stays in the history."""
        state = next((s for c, s in self.note_versions(note_id) if c.id == change_id), None)
        if state is None or not self.note_exists(note_id, include_deleted=True):
            raise VaultError(_("That version of the note is no longer in its history."))
        with self._flagged("restored"):
            return self._put_state(note_id, state)

    def _put_state(self, note_id: str, state: dict) -> Note:
        """Write a snapshot's text, title, source, picture, mind map and tags back into a
        note, as an edit of its own (never folded into the typing around it)."""
        note = self.get_note(note_id)
        if note is None:
            raise VaultError(_("That note no longer exists."))
        try:
            mindmap = json.loads(state["mindmap"]) if state.get("mindmap") else None
        except (TypeError, ValueError):
            mindmap = note.mindmap
        note.title, note.body = state.get("title", ""), state.get("body", "")
        note.url, note.image, note.mindmap = state.get("url", ""), state.get("image", ""), mindmap
        note.tags = list(state.get("tags", []))
        self.end_editing_session()
        self.save_note(note, manual_tags=state.get("manual", []))
        self.end_editing_session()
        return note

    # --- proposals: changes held for the user's approval ------------------

    def _reserved(self, note_id: str) -> bool:
        """A note id held by a creation waiting for approval (so no other note takes it)."""
        try:
            row = self.conn.execute(
                "SELECT 1 FROM changes WHERE status = 'pending' AND action = 'note.create'"
                " AND target = ?",
                (note_id,),
            ).fetchone()
        except sqlite3.OperationalError:
            return False  # no journal yet (a vault being created)
        return row is not None

    def propose(self, action: str, target: str, after: dict) -> int:
        """Hold a change for the user's approval instead of making it: a pending journal row,
        by the current actor and batch, with *after* as the proposal. Returns its id."""
        if action not in ("note.create", "link.add"):
            raise ValueError(f"Can't propose {action}")
        now = utc_now()
        with self.transaction():
            cur = self.conn.execute(
                "INSERT INTO changes (at, updated, actor, via, batch, action, target, status,"
                " after) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
                (now, now, self.actor, self.via, self.batch, action, target, _pack(after)),
            )
        self._changed("proposals")
        return int(cur.lastrowid)

    def pending_count(self) -> int:
        try:
            return self.conn.execute(
                "SELECT COUNT(*) FROM changes WHERE status = 'pending'"
            ).fetchone()[0]
        except sqlite3.OperationalError:
            return 0

    def pending_changes(self) -> list[Change]:
        """Changes waiting for approval, oldest first."""
        return list(reversed(self.changes(status="pending", limit=10_000)))

    def pending_note(self, note_id: str) -> Change | None:
        """The pending creation of *note_id*, if a proposal reserved it."""
        found = [c for c in self.changes(note_id, status="pending") if c.action == "note.create"]
        return found[0] if found else None

    def _pending(self, change_id: int) -> Change:
        change = self.change(change_id)
        if change is None or change.status != "pending":
            raise VaultError(_("That change is no longer waiting for approval."))
        return change

    def update_proposal(self, change_id: int, after: dict) -> None:
        """Edit a proposed note before approving it (its title, text or tags)."""
        change = self._pending(change_id)
        if change.action != "note.create":
            raise VaultError(_("Only a proposed note can be edited."))
        merged = {**(change.after or {}), **after, "id": change.target}
        with self.transaction():
            self.conn.execute(
                "UPDATE changes SET after = ?, updated = ? WHERE id = ?",
                (_pack(merged), utc_now(), change_id),
            )
        self._changed("proposals")

    def approve_change(self, change_id: int) -> list[int]:
        """Make a proposed change, journaled as its proposer's (in their batch). A link whose
        note is still a proposal approves that note first. Returns the ids approved."""
        change = self._pending(change_id)
        approved: list[int] = []
        after = change.after or {}
        with self.transaction(), self.acting(change.actor, via=change.via, batch=change.batch):
            if change.action == "note.create":
                note_id = change.target
                if self.note_exists(note_id, include_deleted=True):  # taken meanwhile (sync)
                    self.conn.execute(
                        "UPDATE changes SET status = 'approved' WHERE id = ?", (change_id,)
                    )  # free the reservation, then find the next free id
                    new_id = self.new_note_id()
                    self._retarget_proposals(note_id, new_id)
                    note_id = new_id
                self.create_note(
                    after.get("title", ""),
                    after.get("body", ""),
                    after.get("tags", ()),
                    note_id=note_id,
                )
            else:
                for end in (after.get("src", ""), after.get("dst", "")):
                    waiting = self.pending_note(end)
                    if waiting is not None:
                        approved += self.approve_change(waiting.id)
                src, dst = after.get("src", ""), after.get("dst", "")
                if not (self.note_exists(src, True) and self.note_exists(dst, True)):
                    raise VaultError(_("A note this link needs no longer exists."))
                self.add_link(src, dst, after.get("type", "related"), origin="manual")
            self.conn.execute(
                "UPDATE changes SET status = 'approved', updated = ? WHERE id = ?",
                (utc_now(), change_id),
            )
        approved.append(change_id)
        self._changed("proposals")
        return approved

    def _retarget_proposals(self, old: str, new: str) -> None:
        """A proposed note got another id: its pending links follow it."""
        for c in self.changes(old, status="pending"):
            if c.action != "link.add" or not c.after:
                continue
            after = dict(c.after)
            after["src"] = new if after.get("src") == old else after.get("src")
            after["dst"] = new if after.get("dst") == old else after.get("dst")
            self.conn.execute(
                "UPDATE changes SET after = ?, target = ? WHERE id = ?",
                (_pack(after), link_key(after["src"], after["dst"], after["type"]), c.id),
            )

    def reject_change(self, change_id: int, reason: str = "") -> list[int]:
        """Turn a proposal down, with an optional reason the agent can read. Rejecting a note
        rejects the proposed links that need it. Returns the ids rejected."""
        change = self._pending(change_id)
        rejected = [change_id]
        with self.transaction():
            self.conn.execute(
                "UPDATE changes SET status = 'rejected', reason = ?, updated = ? WHERE id = ?",
                (reason[:2000], utc_now(), change_id),
            )
            if change.action == "note.create":
                for c in self.changes(change.target, status="pending"):
                    if c.action == "link.add":
                        self.conn.execute(
                            "UPDATE changes SET status = 'rejected', reason = ?, updated = ?"
                            " WHERE id = ?",
                            ("The note it links was rejected.", utc_now(), c.id),
                        )
                        rejected.append(c.id)
        self._changed("proposals")
        return rejected

    # --- undoing a batch --------------------------------------------------

    def revert_batch(self, batch: str) -> int:
        """Undo every change of a batch (an agent's session, an import, a sync round), newest
        first: a creation goes to the trash, an edit gets its earlier text back, links come
        and go back. Undoing is itself a set of changes, by the user; the undone rows stay in
        the history, marked reverted. Returns how many changes were undone."""
        rows = self.changes(status="applied", batch=batch, limit=100_000)
        with self.transaction(), self.acting("user"), self._flagged("undone"):
            for change in rows:  # newest first
                self._revert(change)
                self.conn.execute(
                    "UPDATE changes SET status = 'reverted' WHERE id = ?", (change.id,)
                )
        self._changed("notes")
        return len(rows)

    def _revert(self, change: Change) -> None:
        before, after = change.before or {}, change.after or {}
        target = change.target
        exists = self.note_exists(target, include_deleted=True)
        if change.action == "note.create" and exists:
            self.trash_note(target)
        elif change.action == "note.edit" and exists and before:
            self._put_state(target, before)
        elif change.action == "note.trash" and exists:
            self.restore_note(target)
        elif change.action == "note.restore" and exists:
            self.trash_note(target)
        elif change.action == "link.add" and after:
            self.remove_link(after["src"], after["dst"], after["type"])
        elif change.action == "link.remove" and before and before.get("origin") not in TEXT_ORIGINS:
            self.add_link(before["src"], before["dst"], before["type"], before["origin"])
        elif change.action == "link.retype" and before and after:
            self.change_link_type(after["src"], after["dst"], after["type"], before["type"])
        elif change.action == "link.reverse" and after:
            self.reverse_link(after["src"], after["dst"], after["type"])

    # --- sync conflicts ---------------------------------------------------

    def conflicts(self) -> list[Change]:
        """Synced states that replaced an edit made here, newest first, still to look at."""
        return self.changes(flag="conflict", limit=10_000)

    def resolve_conflict(self, change_id: int, keep_mine: bool) -> None:
        """Settle a conflict: keep the synced state (theirs), or put the edit made here back
        (mine) — a new edit, so the next round sends it everywhere."""
        change = self.change(change_id)
        if change is None or change.flag != "conflict":
            raise VaultError(_("That conflict was already settled."))
        with self.transaction():
            if keep_mine and change.before and self.note_exists(change.target, True):
                with self.acting("user"):
                    self._put_state(change.target, change.before)
            self.conn.execute("UPDATE changes SET flag = 'resolved' WHERE id = ?", (change_id,))
        self._changed("notes")

    def prune_history(self, now: datetime | None = None) -> int:
        """Thin the journal: every version of the last HISTORY_ALL_DAYS days, then the first
        of each day, and past HISTORY_DAILY_DAYS the first of each week. Thinning merges
        an edit into the one before it — same note, same actor, same day (or week), nothing
        in between — so what is dropped is only an intermediate state. Returns the rows
        dropped."""
        now = now or datetime.now(UTC)
        recent = (now - timedelta(days=HISTORY_ALL_DAYS)).isoformat(timespec="seconds")
        daily = now - timedelta(days=HISTORY_DAILY_DAYS)

        def bucket(at: str) -> str:
            when = _when(at)
            if when < daily:
                year, week, _day = when.isocalendar()
                return f"w{year}-{week}"
            return when.date().isoformat()

        rows = self.conn.execute(
            "SELECT id, at, actor, action, target, status FROM changes WHERE target IN"
            " (SELECT target FROM changes WHERE at < ? AND action = 'note.edit')"
            " ORDER BY target, id",
            (recent,),
        ).fetchall()
        drop: list[int] = []
        previous = None
        for row in rows:
            if (
                previous is not None
                and row["at"] < recent
                and previous["target"] == row["target"]
                and previous["action"] == row["action"] == "note.edit"
                and previous["status"] == row["status"] == "applied"
                and previous["actor"] == row["actor"]
                and bucket(previous["at"]) == bucket(row["at"])
            ):
                drop.append(row["id"])
                continue  # the earlier row stays the bucket's first and absorbs this one
            previous = row
        if drop:
            with self.transaction():
                self.conn.executemany("DELETE FROM changes WHERE id = ?", [(i,) for i in drop])
        return len(drop)

    def clear_history(self) -> None:
        """Forget the journal (changes waiting for approval stay)."""
        with self.transaction():
            self.conn.execute("DELETE FROM changes WHERE status != 'pending'")
        self._session_row = None
