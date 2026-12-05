# Roadmap

Planned work for ZettelApp. What has already shipped is in the [CHANGELOG](CHANGELOG.md).
Suggestions are welcome in [GitHub issues](https://github.com/DutraIRS/ZettelApp/issues).

**Companies can sponsor a specific roadmap item** through [Ko-fi](https://ko-fi.com/dutrairs) or by
getting in touch on [GitHub](https://github.com/DutraIRS/ZettelApp).

## Next

- [ ] **Dates in an English interface follow the system's language**: `i18n.install` calls
  `QLocale.setDefault` only for a language other than English, so an English interface on a
  Portuguese Windows writes "10 mai 2026". Set an English locale for English too.
- [ ] **Sync in the user guide**: *Tools ▸ Sync with a Synced Folder…* is in no doc page yet, and
  the FAQ (*Can I use it with OneDrive…?*) still only says to put the vault in a synced folder and
  close it on one computer first. A *Sync between devices* section in `docs/export-import.md`,
  linked from that FAQ answer, from getting-started and from privacy-and-security, covering (see
  `zettelapp/core/sync.py`):
  - Every device starts from a copy of the same vault: logs are keyed by vault id, so an archive
    imported into a new vault syncs separately.
  - Pick the same synced folder on every device, each round: it sends what changed here, then
    brings in the rest. Each device writes only its own log, in a hidden `.zettelapp-sync` folder.
  - The later edit of a note wins everywhere; the one it replaced waits in *Activity ▸ Conflicts*
    (*Keep Mine / Keep Theirs*).
  - What travels: title, text, tags, source, picture reference, mind map, alarm, deletion; links
    and flashcards written in the text come with it. What doesn't: image files in `assets/`,
    links added only in the Links panel, flashcards added only in the Flashcards tab, link types,
    the tag ontology, review history.
- [ ] **Translations**: one agent per language reads all of it (the app's catalogue, with the
  starter notes and the adventure; `docs/<lang>/` with the tutorial; the landing page) and fixes
  it, two at a time. Reviewed: pt-BR, es, fr, de. Still to review: it, ru, ja, zh-CN, ko, ar.
  Every language, reviewed or not, also needs:
  - the strings missing from its catalogue, so `test_catalogs_are_complete_and_valid` passes
    again: the 143 that only the Android app uses (all ten), and 20 desktop ones (*Clear*,
    *Number of questions*, *Other*, *No tip*…) in it, ja, ko, ru, zh_CN and ar;
  - the Ollama changes of the English docs (ai-assistant, faq, index, privacy-and-security,
    tutorial) and landing page: the translations still offer Claude, OpenAI or Z.ai, and their
    FAQ sends Ollama users through the OpenAI option, which works but is no longer the easy way.

  Then rebuild `website/` (`tools/build_site.py`) and commit it.

## Accessibility: Narrator, Orca, low vision

Blind and low-vision people should be able to use all of ZettelApp. An audit of every page and
dialog (offscreen, through Qt's accessibility interfaces) found what a screen reader couldn't
name, what the keyboard can't reach and what low vision can't see. Names, reading order and roles
are fixed, and a high-contrast theme shipped (see the changelog). Qt hands the same interfaces to
Narrator (UI Automation) and Orca (AT-SPI), so one fix serves both.

- [ ] **Narrator on the real platform**: dump the UI Automation tree again to confirm the roles
  (the page rail as tabs; the view, scope and 2D/3D buttons as radio buttons) and the note rows'
  names (the last run wrote no dump). Find out whether Qt passes a description to UI Automation
  (no element showed a HelpText, not even buttons with a tooltip), or whether the note rows'
  details need another way. Also to fix: the side panel's link rows put the link type on a second
  line of their name; the note's title picture is an image with no name; the status bar's counts
  go stale.
- [ ] **Announcements**: what appears without taking focus is spoken (messages in the info bar,
  toasts, the mind map's selected idea, the review card's answer), through
  `QAccessibleAnnouncementEvent` (Qt 6.8+).
- [ ] **Keyboard**: no trap (Tab in the mind map adds an idea; a way out with Ctrl+Tab), a strong
  focus ring when moving by keyboard, in every theme; F6 / Shift+F6 to move between the note list,
  the note and the side panel, as in other Windows apps.
- [ ] **An *Accessibility* page in Options**. Today what helps is spread over *General* (the High
  contrast theme, the editor's text size, line and paragraph spacing). The page gathers what low
  vision and the keyboard need, each following the system until it is set:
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

## Sync over Wi-Fi

Devices on the same network sync directly, with no synced folder and no server. Sync through a
synced folder shipped (*Tools ▸ Sync with a Synced Folder…*): each device appends its changes to
its own log, stamped with a hybrid logical clock, and the greatest stamp per note wins, so every
device converges on the same notes. Wi-Fi sync is a second way to move the same logs.

- [ ] **Discovery**: an open vault announces itself on the local network over mDNS/DNS-SD, under
  a hash of its vault id (the network learns no names), and finds the devices announcing the same
  vault.
- [ ] **Pairing**: once per pair of devices, a short code shown on one and typed on the other;
  each then keeps the other's key, and only paired devices are answered.
- [ ] **Exchange**: over an encrypted local connection, each side says how far it has read every
  device's log (a version vector) and receives only the entries it lacks. The merge is the
  folder sync's own, so both ways can be used together.
- [ ] **When**: a round when the vault opens, shortly after each edit and from *Sync now*; the
  status bar shows the devices in reach.

## Android

**In progress** (`android/`): a native Kotlin/Compose app runs ZettelApp's Python core on the
device through [Chaquopy](https://chaquo.com/chaquopy/), with the lessons of
[ANDROID_PORTING_NOTES.md](ANDROID_PORTING_NOTES.md) applied. In place: the toolchain (Chaquopy
17.2, Python 3.13, 16 KB pages), the core without Qt or RapidFuzz, one JSON facade
(`zettelapp/mobile.py`) on the desktop's own logic, and Material 3 screens for notes (reading
view and editor), links, the graph, review and quizzes, Insights, link types, the tag ontology,
the trash and settings, on phones and tablets, in the desktop's languages. Its strings are part of
the *Translations* item above.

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
  The website's Google Play button is ready but kept out of the site: once the listing is live,
  set `GOOGLE_PLAY_LISTED` in `tools/website.py` and rebuild the site.

## Code structure

Larger refactors from the 24 November 2026 review, recorded here instead of being rushed. Each
step lands separately with the test suite green and no change in behaviour.

- [ ] **One platform interface**: a `platform/` package with a `Platform` protocol (reveal in the
  file manager, register links, notifications, credential store, paths, theme and accent), which
  `windows.py` and `linux.py` implement and one of which is chosen at start-up. It replaces 62
  `sys.platform` / `IS_WINDOWS` checks across 16 files, `winintegration.py` stops being the Linux
  entry point too, and a macOS port would only add a module. Plan: introduce the protocol with
  today's code behind it, then move one concern at a time (paths, then reveal, notifications,
  links, keyring).
- [ ] **Split `Vault`** (`core/storage.py`: 2,244 lines, 122 methods) by concern, keeping `Vault`
  as a thin facade so callers don't change: schema and migrations, notes and trash, tags and the
  tag ontology, links and link types, search, alarms, review data, the change journal, images and
  backups. Each part gets its own test file.
- [ ] **Slim `MainWindow` and `OptionsDialog`** (1,749 and 1,607 lines): each Options page in its
  own class in `ui/options/`, and the main window's menus, tray, alarms and import/export in small
  controllers.
- [ ] **Long functions**: the editor's set-up, `graph_page.py`, `graph3d.paintEvent`,
  `importer._import_markdown_files` and `mathrender.command`, split into named steps; 31
  functions are over ruff's complexity limit of 10.
- [ ] **Stricter lint**: bugbear (B) is on. Next, line length (E501: 171 lines over 100 columns,
  mostly long strings to rewrap) and complexity (C901, first at a limit today's code passes, then
  lowered as the functions above are split).
