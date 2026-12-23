# Export and import

## Export

*File ▸ Export…* (Ctrl+Shift+E) exports **the whole collection or any part of it**:

| Scope | What is exported |
|---|---|
| **Entire collection** | Every note (not the Trash). |
| **Current note and linked notes** | The open note and the notes within **Depth** links of it, following links in both directions: a *subgraph*. |
| **Notes with tag** | Notes with the tag, including nested tags (`math` includes `math/algebra`). |

The dialog shows how many notes, links and flashcards the scope contains. You can also export from the
note list (right-click ▸ *Export with linked notes…*), from a note's ⋯ menu, from the graph (the export
button exports the notes on screen) and from a graph node's menu.

### Formats

| Format | File | Contents |
|---|---|---|
| **ZettelApp archive** | `.zip` | Everything, including images: notes, typed links, link types (with their colours, line styles and arrow tips), flashcards, mind maps, the tag ontology. Re-import it into ZettelApp on any computer. Best for backups and moving vaults. |
| **Markdown files** | `.zip` | One `.md` file per note with YAML front matter (id, title, tags, source link, dates, typed links, mind map) and `[[wiki links]]` between files. Links not written in the text are listed under *Links* as `type:: [[Note]]`, and manual flashcards under *Flashcards* as `Q:`/`A:`. Images are in `assets/`. Opens in Obsidian and other Markdown editors. |
| **Website** | `.zip` | A self-contained static website: an index with a graph overview, a tag index and one page per note, with links drawn in their link types' colours and line styles, mind maps and flashcards (answers revealed on click). No scripts; it works offline by opening `index.html`. Light and dark themes. |
| **JSON** | `.json` | Structured data for scripts and other tools (images referenced, not included). |
| **GraphML** | `.graphml` | The link graph for Gephi, yEd, Cytoscape or NetworkX, with titles, tags and dates on nodes and link types on edges (directed or not), with each type's colour, line style and arrow tip. |
| **Graphviz DOT** | `.dot` | The graph as a Graphviz diagram, with link types coloured, labelled and styled: solid, dashed or dotted lines (Graphviz draws dash-dot and long-dash lines dashed) and each type's arrow tip; undirected types have no arrows. |
| **Anki deck** | `.apkg` | The flashcards of the exported notes. See [Anki](review-and-anki.md#anki). |

Exports are written to a temporary file and moved into place only when complete, so an interrupted
export never leaves a half-written file. They run in the background, and **Show in folder** reveals the
result in your file manager.

Mind maps also have their own export (PNG, SVG or FreeMind `.mm`) in the **Mind map** tab, and the graph
can be saved as a PNG image.

## Import

*File ▸ Import…* accepts:

- **ZettelApp archives** (`.zip`) and **JSON** exports;
- **Markdown files** (`.md`) or a **`.zip` of Markdown files**;
- **Evernote exports** (`.enex`);
- **Anki decks and collections** (`.apkg`, `.colpkg`), with their flashcards: see
  [From Anki](#from-anki);
- *File ▸ Import Markdown Folder…* for a folder of Markdown files, such as an **Obsidian vault**.
- Other apps that export Markdown, such as **Notion**, Joplin, Bear or Logseq, import the same way.

What is kept:

- **From ZettelApp archives and JSON:** notes keep their IDs, typed links, flashcards, mind maps and
  images. Link types the vault doesn't have yet are added with their colours and styles; types it has
  keep their own. Importing the same archive twice skips notes that haven't changed. If an ID is already
  used by a different note, the import gets a new ID and the links are updated.
- **From Markdown:**
  - the title comes from the front matter `title`, the first `# heading` or the file name;
  - tags come from front matter `tags` and inline `#hashtags`;
  - the source link comes from `url` or `source`, and the creation date from `created`;
  - `[[wiki links]]` (including Obsidian's file-name links) and `type:: [[links]]` become links;
  - images referenced with `![](path)` or Obsidian's `![[image.png]]` are copied into the vault;
  - links to other Markdown files (`[text](Note.md)`, as Notion writes them), names listed under
    `aliases` in the front matter and embedded notes (`![[Note]]`) become links; Notion's long IDs
    are left out of titles;
  - hidden folders such as `.obsidian` and `.trash` are skipped;
  - ZettelApp's own Markdown export imports back with its typed links, flashcards and mind maps.
- **From Evernote:** each note keeps its title, text (headings, lists, checklists, bold, italics,
  links and tables as plain rows), tags, source link and creation date. Pictures are copied into the
  vault; other attachments aren't, and their file names stay in the text. Encrypted text is left out.

### From Anki

Choose a deck (`.apkg`) or a whole collection (`.colpkg`) exported from Anki or AnkiDroid. Before
anything is imported, a dialog asks what it becomes, and shows a note as it will come in (step through
the notes with **Previous** and **Next**):

- **Decks**: untick the decks to leave out. A deck inside another shows as *Parent ▸ Child*.
- **Each note**, chosen for each note type (*Basic*, *Basic (and reversed card)*, *Cloze*, your own):
  - **Title**: any of its fields, or **The first card's question**. Anki's sort field (*Front* in
    Basic) is the default. When the field is empty, the first field with text is used.
  - **Text**: the fields that make the note's text, in the order you put them (drag them on the
    desktop, use the arrows on Android). **Each field under its name, as a heading** writes each one
    under a `### Field name` heading.
  - **Card types**: which of the note type's cards become flashcards, shown by what they ask:
    *Card 1 · Front → Back*, *Card 2 · Back → Front*. So a *Basic (and reversed card)* note gives
    two flashcards, or only the one you keep.
- **Flashcards**: untick **Create flashcards** to import notes only. **Keep Anki's schedule** brings
  each card's due date, interval, ease and lapses along; **Start them as new cards** makes them all
  due for a first review. Suspended cards stay out unless you tick **Include the suspended cards**.
- **Tags**: Anki's tags come along (`lang::spanish` becomes `lang/spanish`), and **Tag each note with
  its deck** adds the deck's name as a tag.

Each card becomes the flashcard Anki shows: its question and its answer drawn from the card's
template, with bold, italics, lists and pictures. A **cloze** note gives a flashcard for each
deletion, the hidden part shown as **[…]** (or **[hint]**) on the question and in bold on the answer;
in the note's text the deletions read as plain text. Type-in answers show the expected answer; MathJax
and LaTeX formulas become ZettelApp formulas.

Pictures are copied into the vault. Sounds are left out, since a vault keeps pictures, not sounds,
and so are image occlusion cards, which only Anki can draw (their notes still come in); the import
says how many. Importing the same package again skips the notes that came in before.

Anki 2.1.50 and later compress their packages with Zstandard, which ZettelApp reads. If a package
still can't be read, export it again in Anki with **Support older Anki versions** ticked.

On Android, open **Settings ▸ Import notes** and choose the file: the same choices appear on one
screen.

### Safety

Imported files are treated as untrusted:

- archive paths are checked, so files can't be written outside the import (no "zip-slip");
- archives with too many files, too much data or suspicious compression ratios (decompression "bombs")
  are refused;
- every field is type-checked and size-limited;
- images are re-verified by content;
- remote images and links to other places on disk are not imported.

A daily backup is made when a vault is opened, and you can make one any time with *File ▸ Back Up Vault
Now*. See [Privacy and security](privacy-and-security.md).

## Sync between devices

*Tools ▸ Sync with a Synced Folder…* keeps a vault the same on several computers through any folder
they all keep synchronised: OneDrive, Dropbox, Google Drive, Nextcloud, Syncthing, a network drive or
a USB stick. There is no account and no server: ZettelApp writes files in that folder, and your sync
service carries them.

1. **Start every device from a copy of the same vault.** Close ZettelApp, copy the vault folder to
   the other computer and open it there with *File ▸ Open Vault…*. Keep each copy outside the synced
   folder, so the sync service doesn't copy the database itself. A vault rebuilt from an archive with
   *File ▸ Import…* is a different vault and doesn't sync with the original.
2. **Sync on each device**: choose *Tools ▸ Sync with a Synced Folder…* and pick the synced folder,
   the same one on every device, every time. A round sends what changed on this device since its
   last round, then brings in what the other devices sent. The status bar says how many notes went
   each way. ZettelApp remembers the folder: *Tools ▸ Options ▸ Sync* shows it, syncs with it in
   one click (*Sync now*), changes it or forgets it, and has the switch for Wi-Fi sync below.
3. **Mind the order.** A device's changes reach the others once the sync service has copied them:
   sync on the computer you worked on, let the folder catch up, then sync on the next one.

In the synced folder, ZettelApp writes to a hidden `.zettelapp-sync` folder, one log per device and
vault. Each device writes only its own log, so the sync service never has two devices editing the same
file. The pictures your notes show go in its `assets` folder, and each device copies in the ones it
lacks; pictures are named after their content, so a copy never replaces a different picture.

### Sync over Wi-Fi

*Tools ▸ Sync over Wi-Fi…* moves the same logs without any folder: the devices on one local network
deliver them to each other. A vault whose Wi-Fi sync is on announces itself on the network under a
hash of its vault id (the network learns no names) and finds the devices announcing the same hash.

Pairing happens once for each pair of devices: with the dialog open on both, one shows a nine-digit
code and the other types it. The code never travels: it proves the
two devices to each other while they agree on a random key, which someone listening on the network can't
work out. Both keep that key, and from then on they talk only over an encrypted connection that requires that key — an unpaired device
is answered with nothing. *Forget* ends a pairing.

After five wrong tries the code changes. If one of the two devices has an older ZettelApp, update it before
pairing. Devices marked *pair again* were paired by an older version, with a key that someone who was on
the network at that moment could have worked out: pair with them once more.

When the other device keeps another vault, one of the two is asked whether to join it: the phone,
or, between two computers or two phones, the one that typed the code. **Merge** brings its notes
into the other vault, **Replace** gives them up for the other's (a backup copy stays), and either
way it syncs with that vault from then on. *Not now* leaves both vaults as they were.

A round runs when the vault opens, again shortly after each edit, and from *Tools ▸ Sync Now over
Wi-Fi*: each side says how far it has read the other's logs and receives only what it lacks, then the
same merge as the synced folder's applies it. Devices relay: a note can reach the third device
through the second. The same *When a note changed on two devices* rule decides the winner, and the
same things travel and don't. Both ways at once are fine: if the vault folder itself sits in a synced
folder, the folder sync and the Wi-Fi sync move the same logs.

### When a note changed on two devices

The later edit of a note wins, on every device. If the edit that lost was made on this computer, it
isn't thrown away: it waits on the **Activity** page (Ctrl+6), under *Conflicts*, with a comparison
from your edit to theirs. *Keep Theirs* settles it; *Keep Mine* puts your edit back, and the next
round sends it to the other devices.

### What travels

- **Synced:** each note's title, text, tags, source link, picture, mind map and alarm; new notes;
  notes moved to the Trash or restored from it. Links and flashcards written in a note's text come
  with it.
- **Pictures:** through the synced folder, the pictures notes show travel with them. Over Wi-Fi they
  don't: copy them to the other devices' vaults' `assets` folders, or sync through a folder as well.
- **Not synced:** links added only in the *Links* panel and flashcards added only in the *Flashcards* tab;
  emptying the Trash; link types, the tag ontology and review history; your options.
