# ZettelApp on Android

ZettelApp runs on Android through **Chaquopy**, which embeds Python inside a normal Android app:
a native Kotlin/Compose screen drives the same core the desktop app uses — storage, models,
Markdown rendering, Anki export and security. The desktop UI (PySide6) is not shipped on Android;
the phone gets its own screen that talks to the core through the small, Qt-free
[`zettelapp.mobile`](../zettelapp/mobile.py) facade.

## Status (alpha)

What works:

- **Notes list** with search over titles and a tag filter, **editing** and **creating** notes
  (title, text, tags), saved the same way the desktop app saves them (atomic writes, link resync,
  `#tags` and typed `[[links]]` in the text), a simple preview, and moving notes to the trash.
- **The editor** colours the Markdown as you type, the way the desktop's editor does: headings,
  list and checklist marks, `[[links]]`, tags, flashcard lines and clozes, formulas, code, quotes,
  bold and italics. Enter in a list starts the next item (the next number, an empty box) and an
  empty item ends the list; *Increase indent* and *Decrease indent* in the toolbar, or Tab and
  Shift+Tab on a keyboard, move lines a level in or out.
- **Mind maps**: *Mind map* in a note's menu edits its map as an outline — add ideas and sibling
  ideas, rename, delete, indent, move, link an idea to a note, undo and redo, and *Turn ideas into
  notes* as the desktop's *To notes* does. On a keyboard the desktop map's keys work: Tab adds a
  child, Enter a sibling, F2 renames, Delete removes, the arrows move between ideas.
- **Formulas** (`$…$` and `$$…$$`) show in the reading view as MathML, which the WebView lays out
  itself with JavaScript still off. `zettelapp/core/mathml.py` reads the LaTeX the desktop draws,
  and the bundled Noto Sans Math (SIL OFL) lets brackets, roots and big operators stretch.
- **History**: *History* in a note's menu lists its versions from the change journal, each
  compared word by word with the one before (removed words read `[-…-]`, added ones `{+…+}`), and
  *Restore this version* puts one back. **Activity** (in the notes list's menu) is the vault's
  history, by everyone or by you, other devices or imports, with *Undo this batch*, a copy as
  text, and the sync conflicts to settle. Approving an AI agent's changes stays on the desktop,
  where the MCP server runs.
- Under each note, its **links, backlinks and flashcards**.
- **Graph** (a ring layout grouped by tag, links in their type colours), **Insights** (counts, notes
  per month, top tags, links by type) and **Review** of due flashcards, cloze cards included.
- A new vault starts with the same ten **starter notes** as on the desktop, worded for touch
  (tap a link, the links button, the menus).
- **Sync with the desktop** through a folder both keep synchronised (Syncthing, Nextcloud,
  Drive…): pick it in *Settings ▸ Sync*, and on the computer choose the same folder in *Tools ▸
  Sync with a Synced Folder…*. Rounds run when the app starts, when you leave it and from *Sync
  now*; pictures travel too. The first time, the phone joins the desktop's vault and asks what
  becomes of the notes it already has: merge them in, or replace them (a backup copy stays on the
  phone). The starter notes nobody changed are left behind either way.
- **Sync over Wi-Fi**, no folder needed: in *Settings ▸ Sync over Wi-Fi*, type the code the
  computer shows in *Tools ▸ Sync over Wi-Fi* (or type the phone's code there). The two devices pair
  once and keep each other's name; the phone joins the computer's vault as above. Paired devices
  sync by themselves when they come into reach and shortly after an edit, and tapping one in the
  list syncs with it now, at the address it was last reached at when the network hides it
  (some block discovery: then type the computer's address, shown in its dialog). Pictures
  don't travel over Wi-Fi yet; the synced folder carries them.
- **Deep links**: `zettelapp://note/<id>` opens the matching note, so links on Anki cards work.
- **Storage**: the vault lives in the app's private storage. (Scoped storage mounts the shared
  `Documents` folder but won't let SQLite lock a database there, so it isn't used.) Logs, backups and
  the app's settings follow the same layout the desktop uses, under the app's private directories.
- **Secrets**: API keys are kept encrypted with a key in the Android Keystore, out of backups.
- **Anki and Zotero**: AnkiDroid availability checks and `zotero://` links go through Android
  intents (`zettelapp/androidintegration.py`).

Not yet on Android: a force-directed graph and the clustering (numpy), translations of the phone
screens, and signed store releases.

## Building

The Gradle project lives in `android/`:

- Open the `android/` folder in Android Studio and let it sync, or run
  `gradle assembleDebug` from `android/` with a JDK 17 and the Android SDK (API 35) installed.
- The build bundles the repository's Python package (`zettelapp/…`) into the APK through
  Chaquopy and pip-installs the pure-Python dependencies of the core (`markdown-it-py`,
  `PyYAML`, `genanki`). The heavy desktop wheels (PySide6, numpy, rapidfuzz, onnxruntime,
  tokenizers) are desktop-only and are not shipped on the phone.
- `gradle testDebugUnitTest` runs the Kotlin unit tests (`android/app/src/test/`) on the JVM.
- `adb install android/app/build/outputs/apk/debug/app-debug.apk` puts it on a device or
  emulator; `adb shell am start -a android.intent.action.VIEW -d "zettelapp://note/<id>"` tests
  a deep link.

## Where the code lives

| Piece | Location |
|---|---|
| Native screen and deep-link handling | `android/app/src/main/java/com/dutrairs/zettelapp/MainActivity.kt` |
| Qt-free core facade the screen calls | `zettelapp/mobile.py` |
| Editor colouring, list continuation, indentation | `android/app/src/main/java/com/dutrairs/zettelapp/ui/notes/MarkdownSyntax.kt` |
| Mind map editing | `android/app/src/main/java/com/dutrairs/zettelapp/ui/notes/MindTree.kt`, `MindMapScreen.kt` |
| History and Activity | `android/app/src/main/java/com/dutrairs/zettelapp/ui/notes/HistoryScreen.kt` |
| Formulas as MathML | `zettelapp/core/mathml.py` (`tests/test_mathml.py`) |
| Intents, AnkiDroid, `zettelapp://` | `zettelapp/androidintegration.py` |
| Android path handling | `zettelapp/platforms/android.py` |
| Secrets fallback | `zettelapp/core/secrets.py` (the Android platform has no store) |
| Facade tests | `tests/test_mobile.py`, `tests/test_android_integration.py` |
