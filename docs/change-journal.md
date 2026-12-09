# Design: the change journal (edit history, MCP review, safe sync)

Status: **built** (steps 1–6). This page is for contributors; it isn't
published on the website.

## The problem

Three requests share one missing piece:

1. **Review what AI agents change.** MCP clients that may write (`create_note`, `add_link`) change the
   vault straight away. The user wants an option, on by default, that holds their changes in a list to
   approve or reject first.
2. **A history of edits**, readable like a log or `git log`:
   ```
   [timestamp] create note (id)
   [timestamp] edit note (id) {+:"text added", -:"text removed"}
   ```
3. **Sync must never lose an edit silently.** Last-writer-wins is fine as a rule, but the losing state
   has to stay recoverable.

All three need a record of every change made to the vault: who made it, when, and what the note was
before. So it is built once, as **the change journal**, and the three features are views of it:

| Feature | Rows of the journal it shows |
|---|---|
| History (per note, and the whole vault) | `applied` and `reverted` |
| MCP review list | `pending` |
| Sync conflicts | `applied` rows by `sync` that replaced an edit not yet sent |

## What exists today

- **The MCP server** is a separate process that opens the vault with the same `Vault` class and writes
  straight into `zettel.db` (`ZettelMcpServer._create_note`, `_add_link`). The app notices within 3 s
  through `PRAGMA data_version` (`MainWindow._check_external_changes`). Nothing records what an agent
  did, except a log line on the client's stderr.
- **Backups** copy the whole database once a day when the vault opens, keeping the newest 10
  (`Vault.backup`). Images aren't included, and restoring means replacing the `.db` by hand. They are a
  disaster net, not a history.
- **Sync** (`zettelapp/core/sync.py`) appends whole note states, stamped with a hybrid logical clock, to
  one log per device in a synced folder; the greatest stamp per note wins. It runs only when the user
  starts a round.
- **There is no edit history.** Several write paths bypass `_write_note`: `apply_sync_note`, the rename
  cascade (`_retarget_wikilinks` writes other notes with raw SQL), trash / restore / purge, and every
  link method. The journal must hook all of them.

## Two sync bugs this design depends on (step 1)

1. **A local edit could be lost.** B edits a note and syncs; A then edits the same note (later in wall
   time) and syncs: A ended up with B's text, and A's edit was in no log. A local change only got its
   stamp at export, and the round imported first, so any peer state beat it.
   *Fix:* export first, and stamp each local change from the note's own `modified` time, never below the
   stamp of the state it was edited from (so an edit made after seeing a peer's state always beats it).
2. **Links written in the text didn't arrive.** `apply_sync_note` wrote the note, its tags and the search
   index, but didn't rebuild the note's links or inline flashcards from its text, so `[[Seed]]` made no
   link on the other device until the note was edited there.
   *Fix:* rebuild them on apply, and re-resolve `[[Title]]` in other notes when a synced note's title
   changes. The rename cascade is *not* re-run: the peer already rewrote those notes, and their new texts
   travel as states of their own.

## The journal

One table in `zettel.db` (schema 8), written by `Vault` **in the same transaction as the change**. The
app, the MCP process, sync and the importers all go through `Vault`, so all of them are recorded without
code of their own, and the daily backup carries the history with it.

```sql
CREATE TABLE changes (
  id     INTEGER PRIMARY KEY AUTOINCREMENT,
  at     TEXT NOT NULL,            -- UTC ISO time
  updated TEXT NOT NULL,           -- the last save folded into the row (an editing session)
  actor  TEXT NOT NULL,            -- user | mcp | sync | import
  via    TEXT NOT NULL DEFAULT '', -- "Claude Desktop" (MCP clientInfo.name), a device, "Zotero"
  batch  TEXT NOT NULL,            -- one MCP session / sync round / import / mind-map run
  action TEXT NOT NULL,            -- note.create | note.edit | note.trash | note.restore | note.purge
                                   -- link.add | link.remove | link.retype | link.reverse
  target TEXT NOT NULL,            -- a note id, or "src>dst:type" for a link
  status TEXT NOT NULL,            -- applied | pending | rejected | reverted
  before BLOB,                     -- zlib(JSON state): what Restore puts back (None: created)
  after  BLOB,                     -- links: the link afterwards; pending rows: the proposal
  base   TEXT,                     -- hash of the note text a proposal was made against
  reason TEXT NOT NULL DEFAULT ''  -- why the user rejected it (the agent can read this)
);
CREATE INDEX changes_target ON changes(target, id);
CREATE INDEX changes_status ON changes(status, id);
```

Who made a change comes from the vault's identity: `user` by default; `Vault.acting(actor, via)`
sets another for a block (the MCP server sets `mcp` and the client's name for its whole connection,
a sync round `sync` and the device, an import `import` and the file), each in a batch of its own.
What the user does directly is a batch per operation: each outermost transaction (a save, a trash of
several notes, a rename with the links it rewrites) starts one, so *Undo this batch* on one of the
user's rows takes back that one thing. Until 1.6.2 it was one batch per opening of the vault.

**What is journaled:** notes (create, edit, trash, restore, purge — including the notes a rename
rewrites, the lines *mirror links* writes into other notes, and states that arrive by sync) and links
made by hand (add, remove, retype, reverse, and those a deleted link type re-types). **What isn't:**
links and flashcards written in a note's text (they follow the text, so restoring the text restores
them), flashcards and review history, the tag ontology, link type styles, assets, suggestion
feedback. `tests/test_journal.py` lists every public `Vault` method as journaled or not, and checks
that the ones that aren't never change notes or links.

### Snapshots, not diffs

Each note row stores the note **as it was before** the change (text, title, source, picture, mind
map as stored, alarm, deletion, tags and which were added by hand).
A link row stores the link before and after. The state *after* a change is the `before` of
the next row for that note, or the note as it is now. Diffs are computed only for display (`difflib`, at
word level). A stored `{+:"…", -:"…"}` without positions can't be reversed or replayed, so the log
format from the request is a **view** (and a text export), not the storage:

```
[2026-12-05 14:03] Claude Desktop  create note 20261205140312 «Habitus»            approved by you
[2026-12-05 14:02] you             edit note 20261101093000 +"O poder simbólico" -"A distinção"
[2026-12-05 11:40] sync · laptop   edit note 20261020181500  replaced an edit not yet sent — keep mine?
```

### Grouping the user's typing

The editor autosaves 0.8 s after each pause, so one row per save would bury the log. Consecutive saves
of the same note by the same actor **fold into one row** (an editing session): the row keeps the
`before` of the first save. A session closes when the user opens another note or after 10 minutes
without saving. Rows by `mcp` and `sync` never fold into the user's.

### Retention

- Every version for 30 days, then the first of each day, and past a year the first of each week
  (`Vault.prune_history`, run when a vault opens). Thinning merges an edit into the one before it —
  same note, same actor, same day or week, nothing in between — so only intermediate states go.
- *Options ▸ Backups ▸ Clear History…* forgets it (the periods above are fixed for now).
- Purging a note from the trash purges its history too: *delete forever* means it.
- Pending and rejected rows are kept until the user clears them.

### Why not a real git repository

The notes live in SQLite. Mirroring every autosave into files and commits would add a dependency and a
second copy that can drift. The ideas are borrowed instead: a batch is a commit with an author, the
pending queue is the staging area, and *Restore* adds a new row instead of rewriting history.

## What the journal makes possible

1. **History.** Per note: its versions with a diff and *Restore this version*. For the vault: the log
   above, with *Undo this batch* (an agent's session, an import, a mind-map-to-notes run).
2. **MCP review** (*Options ▸ MCP server ▸ Hold their changes for my approval*, under *Allow MCP clients
   to create notes and links*, **on by default**):
   - On: the MCP process writes `pending` rows and leaves notes and links untouched. The tool answers
     `{"status": "pending_review", "change": 42, "id": "…"}`. The app's 3-second watch notices and
     shows a count next to the MCP switch.
   - *Approve* applies the proposal through the ordinary `Vault` methods (so it is journaled as
     `mcp`, approved by the user). *Reject* keeps the row as `rejected`, with an optional reason.
   - Off: changes apply at once and are still journaled. The option picks *approve first* or *audit
     afterwards*, never *no record*.
3. **Sync safety.** A round journals what it overwrites, so a losing edit is never destroyed; when the
   overwritten state was an edit not yet sent, the row is flagged for *keep mine / keep theirs*.
   As built: every log entry carries `base`, the stamp of the state it was made on. An incoming entry
   is a conflict when the state held here is this device's own edit, the entry wasn't made on that
   edit (`base` differs), and the two states differ. Two copies of one vault meeting, and an edit made
   after syncing the other's, are not conflicts. *Keep mine* puts the replaced state back as a new
   edit, so the next round sends it everywhere; *keep theirs* only clears the flag.

## MCP details

- **Reserved note ids.** `new_note_id` skips ids held by pending creations, so `create_note` can return
  a real id the agent can pass to `add_link` in the same session. Rejecting a note rejects the pending
  links that depend on it; approving a link whose note is still pending approves that note first.
- **The agent can read what it proposed.** `get_note` on a pending id returns the proposal, marked
  `"status": "pending_review"`. Answering "No note with id" would make agents retry and create
  duplicates.
- **`list_my_changes`** (read-only): the agent's pending, approved and rejected changes, with the
  rejection reasons.
- **No approve tool, ever.** Approval happens only in the app. A note's text could carry injected
  instructions, and an agent must not be able to approve its own changes.
- **No blocking.** A tool call isn't held open until the user decides; clients time out.
- **Fail safe.** The option is re-read before every write, like `MCP_ALLOW_WRITES`. If settings can't be
  read, changes go to the queue.
- **Store `base` from the start.** Tools that edit, append to or trash notes become safe to offer once
  the queue exists, but only if a proposal knows what text it was made against: when the user has edited
  the note since, the review shows a three-way comparison instead of overwriting their work.
- MCP clients already ask before each tool call. The review list adds approval *inside ZettelApp*, with
  the rendered note and diff, in batches, and it still applies when the client is set to *always allow*.

## The screen

A sixth rail page, **Activity** (*Review* is the flashcards page):

```
 Activity     [ To approve · 3 ]   [ History ]
┌──────────────────────────────┬─────────────────────────────────────┐
│ Claude Desktop · 14:03       │ New note «Habitus and field»        │
│  [x] + «Habitus and field»   │ #bourdieu #sociologia               │
│  [x] → supports «O marxi…»   │ ─────────────────────────────────── │
│  [x] → related «Campo»       │ the body, rendered like any note    │
│                              │                                     │
│ [Approve selected] [Reject…] │             [Edit before approving] │
└──────────────────────────────┴─────────────────────────────────────┘
```

- Left: changes grouped by batch, each with a checkbox. Right: the selected change — a new note
  rendered, an edit as a word diff, a link drawn in its link type's style.
- Diffs mark insertions and deletions with underline / strikethrough **and** `+` / `−`, never colour
  alone, so they read in Narrator and in the high-contrast theme.
- As built, the page has three tabs: *To approve*, *Conflicts* and *History*. A proposed link is
  described in words (*Link «A» → «B» (Supports)*), not drawn. Selecting a batch lists what it would do.
- The History tab shows the log filtered by actor (everyone, you, AI agents, other devices, imports),
  with *Undo This Batch…* and *Copy as Text*; double-clicking a row opens its note. Undoing is
  journaled as the user's own change, so it can be looked at, and undone, like any other. A purge
  can't be undone, and a removed link that was written in a note's text comes back with the text.
- A note's own history opens from *Edit ▸ Note History…*: its versions, each compared with the
  one before (title and tags summed up above the word diff), and *Restore This Version*, which
  puts back the text, title, source, picture, mind map and tags but leaves the trash and the alarm
  as they are. The restore is an edit of its own, so nothing is lost by it.

## Steps

Each step is one small commit (or a few), with tests.

1. **Sync fixes**: export before import, stamps from edit time, links and inline cards rebuilt on apply. ✔
2. **The journal**: schema 8, the hooks in every `Vault` write path, grouping, retention. No UI. A test
   calls every public `Vault` method that writes and expects a journal row, so no path can skip it. ✔
3. **Per-note history**: *Edit ▸ Note History…* with versions, diff and *Restore*. ✔
4. **MCP pending mode**: the option, id reservation, pending notes readable by the agent,
   `list_my_changes`, docs (`mcp-server.md`, `mcp-reference.md`). ✔
5. **The Activity page** and the count by the MCP switch. ✔
6. **Sync conflict flags**: *keep mine / keep theirs* on rows where sync replaced an edit not yet sent. ✔
