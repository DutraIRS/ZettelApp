# Roadmap

Planned work for ZettelApp. What has already shipped is in the [CHANGELOG](CHANGELOG.md).
Suggestions are welcome in [GitHub issues](https://github.com/DutraIRS/ZettelApp/issues).

**Companies can sponsor a specific roadmap item** through [Ko-fi](https://ko-fi.com/dutrairs) or by
getting in touch on [GitHub](https://github.com/DutraIRS/ZettelApp).

## Next

- ~~clicking or selecting some text on the edit panel, should center it on the view pannel. clicking or selecting some text on the view panel should center it on the edit panel~~ the focusing seems to be wrong. clicking multiple times on the same word on view panel makes the text panel flick (the second double-click should be a no op since that word is already focused). clicking in a word on the text panel not always seems to put in focus on the view panel the correct word. *(fixed: the text panel's scroll bar counts lines, and centring added pixels to it, so the text overshot and landed on a guess. Now the preview marks where each source line shows, a click finds the same word on the other side, the text centres by lines, and clicking the word already in focus does nothing)*




- ~~Local LLM support (Ollama / OpenAI-compatible API) for Ask your notes and link suggestions, operating offline alongside LSA: Expose a configurable base_url (defaulting to http://localhost:11434/v1 for Ollama) alongside a local provider preset, passing a placeholder string when the API key field is empty. Perform a short-timeout liveness check and query /v1/models to populate installed local models dynamically, falling back to LSA if the local daemon is unreachable. Route Ask your notes and link-suggestion prompts through the unified client while bounding retrieved note chunks to fit local context window limits.~~ (the Ollama preset is live: no key, placeholder auth, 3 s liveness check that fills the model box from `/v1/models`, and Ask bounds the note chunks to the provider's context; link suggestions keep running on LSA, as the offline fallback they already are)

- ~~**Review grades in the translated catalogues**: *Again / Hard / Good / Easy* (and any other review strings still untranslated) are missing from `resources/locales/*.json`, so they show English in every non-English interface — spotted in the Spanish presentation video. Fill them across all 10 locales and re-check the catalogues.~~ *(done: the grades never went through the catalogues; neither did the export formats and the AI effort levels. All three do now, and every language is being reviewed in full)*
- **Accessibility**: an audit with Narrator and Orca, and ~~a high-contrast theme~~ (the theme shipped: pure black under pure white, strong borders, one loud accent — Options ▸ App theme ▸ High contrast). we should have full accessibility to blind/low vision people. check the narrator *(in progress: names, reading order and roles are fixed; announcements, the keyboard, the Options ▸ Accessibility page and the docs are next — see "Accessibility: Narrator, Orca, low vision" below)*
- Sync between devices: synchronize a shared vault across open devices without conflicts by exchanging a deterministic, append-only operation log (using Hybrid Logical Clocks or ~~CRDTs~~) ~~either directly peer-to-peer over the same Wi-Fi network or via a user-synced folder~~ or self-hosted endpoint. For serverless local Wi-Fi sync, discover active vault instances automatically via mDNS/DNS-SD, authenticate peers through one-time device pairing over an encrypted local socket, and stream missing delta entries incrementally via version vectors so concurrent edits converge in real time without an online server. *(the synced-folder half shipped: Tools ▸ Sync with a Synced Folder… — one JSON-lines log per device inside the folder, HLC-stamped, greatest stamp per note wins, so concurrent edits converge to the same state everywhere; direct Wi-Fi with mDNS discovery and pairing is still to do)* we need to have sync between devices under the same wifi.

- ~~everytime the options window appears, it's never in a convenient place~~ *(done: Options opens where you left it, at the size you left it; the first time, centred on the main window and fitted to its screen)*
- **Document sync in the user guide**: *Tools ▸ Sync with a Synced Folder…* is in no doc page yet, and the FAQ
  (*Can I use it with OneDrive…?*) still only says to put the vault in a synced folder and close it on one
  computer first. Plan: a *Sync between devices* section in `docs/export-import.md`, linked from the FAQ answer,
  getting-started and privacy-and-security. Facts to cover (from `zettelapp/core/sync.py`):
  - Every device must start from a copy of the same vault: logs are keyed by vault id, so an archive imported into a new vault syncs separately.
  - Pick the same synced folder on every device, each round: it sends what changed here, then brings in the rest.
  - Each device writes only its own log, in a hidden `.zettelapp-sync` folder.
  - The later edit of a note wins everywhere. The one it replaced waits in *Activity ▸ Conflicts* (*Keep Mine / Keep Theirs*).
  - What travels: title, text, tags, source, picture reference, mind map, alarm, deletion. Links and flashcards written in the text come with it.
  - What doesn't: image files in `assets/`, links added only in the Links panel, flashcards added only in the Flashcards tab, link types, the tag ontology, review history.
- **Translate the Ollama doc changes**: the English docs now list Ollama as a provider (ai-assistant, faq,
  index, privacy-and-security, tutorial, README, PRIVACY, the landing page). The 10 translations in `docs/<lang>/` and
  `tools/site_content/landing/<lang>.html` still say Claude, OpenAI or Z.ai, and their FAQ still sends Ollama users
  through the OpenAI option, which works but is no longer the easy way. Do it in each language's next review pass,
  then rebuild the site (`tools/build_site.py`).
- **Finish the translation reviews**: one agent per language reads all of it (the app's catalogue,
  with the starter notes and the adventure; `docs/<lang>/` with the tutorial; the landing page) and
  fixes it, two at a time. Done: pt-BR, es, fr, de. The it and ru agents stopped at the usage limit
  before writing anything (resume them, or start them again); ja, zh-CN, ko and ar are still to do.
  Six catalogues (it, ja, ko, ru, zh_CN, ar) lack the 20 strings added this round (*Clear*, *Number
  of questions*, *Other*, *No tip*…), so `test_catalogs_are_complete_and_valid` fails until they
  are in. Fold in the Ollama doc changes above, then rebuild `website/` and commit it.
- **Dates in an English interface follow the system's language**: `i18n.install` calls
  `QLocale.setDefault` only for a language other than English, so an English interface on a
  Portuguese Windows writes "10 mai 2026". Set an English locale for English too.


### Change journal: edit history, MCP review, safe sync

One append-only journal of every change to the vault (who, when, the note as it was before) gives
the edit history, the review list for changes made through MCP (on by default, can be turned off in
Options) and sync that never loses an edit. Design: [docs/change-journal.md](docs/change-journal.md).

- [x] **Sync fixes**: a local edit made between rounds is exported before the round imports (it was
  lost when a peer had edited the same note), stamped from its edit time; links and inline flashcards
  written in the text are rebuilt when a note arrives by sync.
- [x] **The journal** (schema 8): a `changes` table written in the same transaction as each change,
  hooked into every `Vault` write path; the user's autosaves folded into editing sessions; retention
  (every version for 30 days, then daily, then weekly). A test proves no write path skips it.
- [x] **Per-note history** (*Edit ▸ Note History…*): versions, word diff, *Restore this version*.
- [x] **MCP review mode** (*Hold their changes for my approval*): pending changes instead of writes,
  reserved note ids, pending notes readable by the agent, a read-only `list_my_changes` tool (never
  an approve tool), docs.
- [x] **The Activity page**: *To approve* (grouped by session, approve / reject with a reason / edit
  before approving) and *History* (the vault's log, *Undo this batch*), with a count by the MCP
  switch.
- [x] **Sync conflicts**: *keep mine / keep theirs* where a round replaced an edit not yet sent.

### Accessibility: Narrator, Orca, low vision

An audit of every page and dialog (offscreen, through Qt's accessibility interfaces) found what a
screen reader can't name, what the keyboard can't reach and what low vision can't see. Qt hands the
same interfaces to Narrator (UI Automation) and Orca (AT-SPI), so one fix serves both.

- [x] **A name for every control**: icon-only buttons (the search fields' clear buttons, *More*,
  *Export mind map*, the window buttons, which read out an icon-font glyph), spin boxes, tables,
  the previews; a test walks every page and dialog and fails on a control without a name.
- [ ] **What Narrator reads**, checked on the real platform: the UI Automation tree of each page,
  dumped and read through, with fixes for whatever reads wrong. *Fixed*: panes are read in the
  order they show (QSplitter reversed them); the page rail reads as tabs and the view, scope and
  2D/3D buttons as radio buttons (they were check boxes: `widgets.read_as()`); a note in the list
  is named by its title, the rest of its row is its description. The tests check all three.
  *Still to do*: dump the tree again to confirm the last two on the real platform (the last run
  wrote no dump); whether Qt passes a description to UI Automation (no element showed a HelpText,
  not even buttons with a tooltip), or the note rows' details need another way; the side panel's
  link rows put the link type on a second line of their name; the note's title picture is an
  image with no name; the status bar's counts go stale.
- [ ] **Announcements**: what appears without taking focus is spoken (messages in the info bar,
  toasts, the mind map's selected idea, the review card's answer), through
  `QAccessibleAnnouncementEvent` (Qt 6.8+).
- [ ] **Keyboard**: no trap (Tab in the mind map adds an idea; a way out with Ctrl+Tab), a strong
  focus ring when moving by keyboard, in every theme; F6 / Shift+F6 to move between the note list,
  the note and the side panel, as in other Windows apps.
- [ ] **An *Accessibility* page in Options** (asked for). Today what helps is spread over *General*
  (the High contrast theme, the editor's text size, line and paragraph spacing). The page gathers
  what low vision and the keyboard need, each following the system until it is set:
  - *Interface size*: *Use system setting*, 100–200 %. It scales everything (text, icons, click
    targets) with Qt's scale factor (`QT_SCALE_FACTOR`, set in `app.main()` before the
    `QApplication`, as Anki's *User interface size* does), so nothing clips. Scaling only the
    text would: the stylesheet and the painted widgets give their sizes in points, and the page
    rail is 76 px wide. The system setting is Windows' *Text size*
    (`HKCU\Software\Microsoft\Accessibility` `TextScaleFactor`, 100–225). Applies at the next
    start, like the language. Check the frameless window's hit testing at 150 %.
  - *High contrast colours*: a switch tied to *App theme ▸ High contrast*. With the theme on *Use
    system setting*, the app follows the system's contrast preference
    (`QStyleHints.accessibility().contrastPreference()`, Qt 6.10+). Under a Windows contrast
    theme it takes that theme's own colours (`GetSysColor`), so *Desert* stays light and *Night
    sky* dark; the built-in High contrast is dark only.
  - *Tab moves to the next control*, also in the note text and the mind map (off by default: Tab
    indents and adds an idea, as now).
  - Behaviours, not options: motion follows the system (`motionPreference()`: the adventure's
    outline stops pulsing; the 3D spin and the diffusion run only when asked for anyway). Status
    messages are announced and stay at least as long as Windows' *Dismiss notifications after*.
  - Not needed: a colour-blind palette. The categorical palette is already validated for
    colour-vision deficiencies in both themes.
- [ ] **Docs**: an *Accessibility* section (screen readers, the keyboard, text size, contrast).

### Android

**In progress** (`android/`): a native Kotlin/Compose app runs ZettelApp's Python core on the
device through [Chaquopy](https://chaquo.com/chaquopy/), with the lessons of
[ANDROID_PORTING_NOTES.md](ANDROID_PORTING_NOTES.md) applied.

- [x] **Toolchain**: Chaquopy 17.2 with Python 3.13 (16 KB pages), AGP 8.10, SDK 36, numpy.
- [x] **The core runs without Qt or RapidFuzz** (preferences in a JSON file, the same fuzzy
  scores in pure Python); `tests/test_android_imports.py` keeps every shipped module importable.
- [x] **One JSON facade** (`zettelapp/mobile.py`) on the desktop's own logic: SM-2, rendering,
  suggestions, graph layout, link types, the tag ontology, insights.
- [x] **Material 3 screens in Compose**: notes open in a reading view (the core's Markdown in a
  locked-down WebView) and switch to an editor with undo, a format bar, `[[` completion, tags and
  pictures; links, backlinks, suggestions and flashcards in a sheet; the graph; review and quizzes;
  Insights; link types, the tag ontology, the trash and settings. A bar on phones, a rail and the
  list beside the open note on tablets; the desktop's theme modes plus wallpaper colours; the
  desktop's translations, right to left in Arabic; an adaptive and themed icon; a splash while
  Python starts; open screens restored after Android ends the app.
- [ ] **Translate the Android strings**: `tools/i18n.py` learns the Kotlin `tr()` and `trn()`
  calls (done on branch `android-i18n`, not merged) and the ~150 strings the desktop doesn't already
  have are translated in the ten catalogues, merged together so `test_i18n` stays green.
- [ ] **Start-up on a real phone**: 4–12 s on the software-rendered emulator (Python 1–4 s, the
  core's imports 0.6–2 s, opening the vault 0.3–1 s; the WebView's first page a few seconds more).
  Measure on an arm64 phone (`ZettelCore` in logcat logs each phase) and trim if it passes ~2 s:
  lazy imports in the core, a baseline profile for the Kotlin side.
- [ ] **Starter notes for touch**: the starter notes say *hold Ctrl and click*, *Ctrl+N*, *the side
  panel on the right*, *Help ▸ …*. Give `core.starter` a platform and Android variants of the notes
  whose text differs (tap a link, the links button, the menu), in every language.
- [ ] **Sync with the desktop through a synced folder**: Python can't open `content://` files, so
  the vault stays in the app's storage and syncs. The user picks a folder with the Storage Access
  Framework (Syncthing, Nextcloud, Drive…); Kotlin copies `.zettelapp-sync/*.zsync` into a staging
  folder, `core.sync.sync_folder` runs a round there and the device's own log is copied back. Rounds
  on start, on leaving the app and from a *Sync now* button; pictures travel in the same folder.
- [ ] **Import and export**: the vault as a Markdown zip and flashcards as `.apkg` (genanki is
  bundled) through *Save to…*, Markdown files and zips in through *Open…*, `.md` files opened from
  other apps as new notes.
- [ ] **Flashcards to AnkiDroid** through its content provider (permission asked when used), as
  the desktop sends them to AnkiConnect.
- [ ] ***Ask your notes***: the `anthropic` SDK has no Android wheel, so a small `urllib` client
  in `core.llm` for the Messages API and the OpenAI-compatible one (Ollama on the network); the key
  in the Android Keystore through `core.secrets`; the same privacy notice and context review.
- [ ] **Search and sort by meaning**: the LSA index already runs on the device; add the *meaning*
  and *distance* sorts and LSA as the semantic search signal. Neural embeddings wait for Android
  builds of onnxruntime and tokenizers.
- [ ] **A better editor**: Markdown colouring as you type (Compose foundation 1.8 styles in an
  output transformation), the desktop's list continuation and indent keys.
- [ ] **History and Activity**: each note's versions from the change journal, with the word diff
  and *Restore*, in the note's menu; the Activity page's history, and its sync conflicts once sync
  lands (MCP approvals stay desktop-only: the MCP server doesn't run on the phone).
- [ ] **Mind maps and math**: edit a note's mind map (shown, read-only, today); math in the
  reading view, rendered without letting notes run JavaScript.
- [ ] **A signed release**: a signing key kept out of the repository, R8 keep rules for Chaquopy
  and kotlinx.serialization, every `.so` checked for 16 KB alignment, a pass on an arm64 phone, the
  APK built by CI, and the Google Play listing (screenshots in each language; nothing collected).
  The website's Google Play button is ready, kept out of the site: once the listing is live, set
  `GOOGLE_PLAY_LISTED` in `tools/website.py` and rebuild the site.

<!-- from review-fixes, to place -->
## 10. Code structure (from the 24 November 2026 review)

The review's security and documentation findings are fixed. These are larger refactors, recorded
here instead of being rushed. Each step lands separately with the test suite green, and no
behaviour changes.

- [ ] **One platform interface** (needed before macOS, item 4). A `platform/` package with a
  `Platform` protocol: reveal in file manager, register links, notifications, credential store,
  paths, theme and accent. `windows.py`, `linux.py` and, later, `macos.py` implement it, and one is
  chosen at start-up. This replaces 72 `sys.platform`/`IS_WINDOWS` checks across 16 files, and
  `winintegration.py` stops being the Linux entry point too. Plan: introduce the protocol with
  today's code behind it, then move one concern at a time (paths, then reveal, notifications,
  links, keyring).
- [ ] **Split `Vault`** (1,184 lines, 89 methods) by concern, keeping `Vault` as a thin facade
  so callers don't change: schema and migrations, notes and trash, tags, links and link types,
  search, alarms, review data, images and backups. Each part gets its own test file.
- [ ] **Slim `MainWindow` and `OptionsDialog`**: move each Options page into its own class in
  `ui/options/`, and the main window's menu, tray, alarm and import/export handling into small
  controllers.
- [ ] **Long functions**: `editor.py` (the editor's set-up), `graph_page.py`, `graph3d.paintEvent`,
  `importer._import_markdown_files` and `mathrender.command` are split into named steps. 25
  functions exceed ruff's complexity limit of 10.
- [ ] **Stricter lint**: bugbear (B) is on as of this review. Next, line length (E501, 165 lines
  over 100 columns, mostly long strings to rewrap) and complexity (C901, at a limit that today's
  code passes, then lowered as the functions above are split).
