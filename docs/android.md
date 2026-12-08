# ZettelApp on Android

ZettelApp runs on Android through **Chaquopy**, which embeds Python inside a normal Android app:
native Kotlin/Compose screens drive the same core the desktop app uses — storage, models,
search, Markdown rendering, sync, import and export, and security. The desktop UI (PySide6) is not
shipped on Android; the phone has its own screens, which talk to the core through the small,
Qt-free [`zettelapp.mobile`](../zettelapp/mobile.py) facade. Both apps read the same translation
catalogs, so the phone speaks the same languages as the desktop.

## What it does

The phone has the desktop's features, worded and laid out for touch. What stays on the desktop is
listed further down.

**Notes**

- The **notes list** searches by relevance as the desktop does: full text, typo-tolerant titles
  and tags, the tag ontology, and closeness in meaning. It filters by tags, and sorts by last
  edit, creation, title, most links, closeness in meaning or fewest links away from the last note
  opened. **Touch and hold** a note to pick several, then duplicate them or move them to the
  Trash. The Trash restores notes or deletes them for good, several at a time too.
- The **editor** colours the Markdown as you type: headings, lists and checklists, `[[links]]`,
  tags, flashcard lines and clozes, formulas, code, quotes, bold and italics. Typing `[[` offers
  titles to link to. The toolbar formats text, indents lists, and inserts pictures, web links and
  formulas (with a preview). **Find and replace** works in the open note. A note also has a
  source link and a title picture.
- **Reading view** renders the note as the desktop does. Formulas (`$…$` and `$$…$$`) show as
  MathML, laid out by the WebView with JavaScript still off. `zettelapp/core/mathml.py` reads the
  LaTeX the desktop draws, and the bundled Noto Sans Math (SIL OFL) lets brackets, roots and big
  operators stretch.
- **Links and suggestions** (the button at the top of a note): links and backlinks with their
  types, which can be changed or reversed; suggested links to accept or dismiss, which learn from
  both answers; and the note's flashcards, which can be edited there.
- **Alarms**: *Alarm* in a note's menu sets a date and time; Android shows a notification then,
  even with the app closed, and tapping it opens the note.
- **Mind maps**: *Mind map* in a note's menu edits its map as an outline or as a drawn map, like
  the desktop's (pinch to zoom, drag to move, tap to pick an idea). Ideas can be added, renamed,
  moved, indented, linked to notes, undone and redone. *From links* builds a map from the note's
  links, *Turn ideas into notes* makes a linked note of each idea, and the map exports as a PNG or
  SVG picture or as a FreeMind file (FreeMind, Freeplane and XMind open it). On a keyboard the
  desktop map's keys work: Tab adds a child, Enter a sibling, F2 renames, Delete removes, the
  arrows move between ideas.
- **History**: *History* in a note's menu lists its versions, each compared word by word with the
  one before, and *Restore this version* puts one back. **Activity** (in the notes list's menu) is
  the vault's history, by you, other devices or imports, with *Undo this batch* and the sync
  conflicts to settle.
- **Tags and concepts** shows the tag ontology as a graph and as a list to edit; **Link types**
  sets each type's colour, line style and tip.

**Seeing the whole**

- The **graph** lays notes out by force in 2D or 3D, with groups and their frontiers, labels,
  filters, a local graph around a note at the depth chosen, find, diffusion from a note, and
  *Save as image*. A note picked in the graph opens, centres the graph, or starts a quiz on its
  neighbourhood or an export of it with its linked notes.
- **Insights** counts notes, links, tags, words, flashcards and the cards due, charts notes per month, tags and link
  types (each chart also as a table), lists the topics found by clustering and the notes waiting
  for a link, and describes the network: parts, clustering, the degree distribution, and the
  notes that bridge or hold it together.

**Remembering**

- **Review** of due flashcards, cloze cards included, and **quizzes**: multiple choice, typed
  answers or naming notes, on the whole collection, a tag, or a note and the notes around it.
- **Send flashcards to AnkiDroid** adds new cards to AnkiDroid and updates the ones sent before.

**Asking**

- **Ask your notes** answers questions from the notes with an AI provider of your choice, and
  cites the notes it used. Keys are stored encrypted with a key in the Android Keystore, out of
  backups. An option puts an Ask button on the notes list.

**Vaults, sync and files**

- **Several vaults**: *Settings ▸ Vault* lists the vaults on the phone, opens another one, or
  makes a new one. A new vault starts with the same eleven **starter notes** as on the desktop,
  worded for touch.
- **Sync with the desktop** through a folder both keep synchronised (Syncthing, Nextcloud,
  Drive…): pick it in *Settings ▸ Sync*, and on the computer choose the same folder in *Tools ▸
  Sync with a Synced Folder…*. Rounds run when the app starts, when you leave it and from *Sync
  now*; pictures travel too. The first time, the phone joins the desktop's vault and asks what
  becomes of the notes it already has: merge them in, or replace them (a backup copy stays on the
  phone). The synced folder belongs to the vault it was chosen in.
- **Sync over Wi-Fi**, no folder needed: in *Settings ▸ Sync over Wi-Fi*, type the code the
  computer shows in *Tools ▸ Sync over Wi-Fi* (or type the phone's code there). The two devices
  pair once and keep each other's name. Paired devices sync by themselves when they come into
  reach and shortly after an edit, and tapping one in the list syncs with it now. Pictures don't
  travel over Wi-Fi yet; the synced folder carries them.
- **Import** ZettelApp archives, JSON, Markdown files and zips of them, Evernote exports, and
  whole **Markdown folders** such as an Obsidian vault or a Notion export. **Export** as a
  ZettelApp archive, Markdown files, a website, JSON, GraphML, DOT or an Anki deck, of the whole
  collection, a tag, or a note and its linked notes. **Daily backups** keep the number of copies chosen, and *Back up
  now* makes one at once.
- **Deep links**: `zettelapp://note/<id>` opens the matching note, so links on Anki cards work.

**The rest**

- **Settings** cover the theme (light, dark, black, high contrast, wallpaper colours, custom
  colours), language, text size and spacing, where notes open, the autosave delay, link mirroring,
  suggestion tuning, search ranking with learning from *Relevant result* marks, and more.
- **The Lost Prince of the Archive**, the desktop's short adventure through the features, is
  offered once on a new install and can be played again from *⋮ ▸ About ZettelApp*. It notices
  what you do, so there is never an "I did it" button.
- *⋮ ▸ About ZettelApp* also links to the documentation, updates and the issue tracker.
- **Storage**: vaults live in the app's private storage. (Scoped storage mounts the shared
  `Documents` folder but won't let SQLite lock a database there, so it isn't used.) Logs, backups
  and the app's settings follow the same layout the desktop uses, under the app's private
  directories.

### What stays on the desktop

- The **MCP server**, and approving the changes AI agents make through it.
- **Zotero** citations. `zotero://` links still open the Zotero app through an Android intent.
- The **semantic search model** (onnxruntime). On the phone, closeness in meaning comes from latent
  semantic analysis (LSA) of the notes instead.

## Building

The Gradle project lives in `android/`:

- Open the `android/` folder in Android Studio and let it sync, or run `./gradlew assembleDebug`
  from `android/` with a JDK 17 and the Android SDK (API 36) installed.
- The build bundles the repository's Python package (`zettelapp/…`) into the APK through
  Chaquopy, without the desktop interface, and pip-installs the core's dependencies that exist for
  Android: numpy (Chaquopy's own build), `markdown-it-py`, `PyYAML` and `genanki`. PySide6,
  rapidfuzz (the core falls back to its own string distances), onnxruntime and tokenizers are
  desktop-only.
- Chaquopy needs a build Python of the app's version (3.13). If the default Python is another
  version, name the right one in `android/local.properties` (`zettelapp.buildPython=…`).
- `./gradlew testDebugUnitTest` runs the Kotlin unit tests (`android/app/src/test/`) on the JVM.
- `adb install android/app/build/outputs/apk/debug/app-debug.apk` puts it on a device or
  emulator; `adb shell am start -a android.intent.action.VIEW -d "zettelapp://note/<id>"` tests
  a deep link.

## Where the code lives

| Piece | Location |
|---|---|
| Activity, deep links, start-up | `android/app/src/main/java/com/dutrairs/zettelapp/MainActivity.kt` |
| App state and the calls to the core | `android/app/src/main/java/com/dutrairs/zettelapp/ui/AppViewModel.kt` |
| Screens | `android/app/src/main/java/com/dutrairs/zettelapp/ui/` (`notes/`, `graph/`, `insights/`, `review/`, `ask/`, `settings/`) |
| Qt-free core facade the screens call | `zettelapp/mobile.py` |
| Editor colouring, list continuation, indentation | `ui/notes/MarkdownSyntax.kt` |
| Mind maps: editing, layout, drawing and export | `ui/notes/MindTree.kt`, `MindMapScreen.kt`, `MindMapDrawing.kt` |
| Alarms and their notifications | `android/app/src/main/java/com/dutrairs/zettelapp/core/Alarms.kt` |
| The adventure | `zettelapp/core/quest.py` (story and probes, shared with the desktop), `ui/Quest.kt` |
| Sync through a folder and over Wi-Fi | `core/SyncFolder.kt`, `core/WifiDiscovery.kt`, `ui/WifiSync.kt` |
| Translations for the Kotlin screens | `core/Tr.kt`, reading `zettelapp/resources/locales/` |
| Formulas as MathML | `zettelapp/core/mathml.py` (`tests/test_mathml.py`) |
| Intents, AnkiDroid, `zettelapp://` | `zettelapp/androidintegration.py` |
| Android path handling | `zettelapp/platforms/android.py` |
| Secrets fallback | `zettelapp/core/secrets.py` (the Android platform has no store) |
| Facade tests | `tests/test_mobile.py`, `tests/test_android_integration.py` |
| Kotlin unit tests | `android/app/src/test/` |
