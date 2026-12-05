# Roadmap

Planned work for ZettelApp. What has already shipped is in the [CHANGELOG](CHANGELOG.md).
Suggestions are welcome in [GitHub issues](https://github.com/DutraIRS/ZettelApp/issues).

**Companies can sponsor a specific roadmap item** through [Ko-fi](https://ko-fi.com/dutrairs) or by
getting in touch on [GitHub](https://github.com/DutraIRS/ZettelApp).

## Next

- create a note called A. create another (note B) and link to note A. change the title of note A. note B no longer is linked to note A. this cannot be, we must also update the references to the new title. i suspect the same will happen with tags slugs, though i have not tested.
- using the same link type, in the same direction (for directed links), and between the same notes should achieve nothing. but include a check box in options to allow this duplication.
+- ~~unfinished tags (typed but not enter) are carried to a new note. it should be removed.~~
- what is the default grouping method in the graph view? why does the chosen k number doesnt affect it?
+- ~~tag ontology only appear under Tools? also put it in options.~~
- ![alt text](image-2.png) i cant have no arrow tip in the direct diretion? also, let's implement all arrow tips UML diagrams use.
- we need to think of a way of integrating the tag ontology into the other features, such as the graph view.
+- ~~when typing a tag name, the suggestions that appear should not take into account accents.~~
- "O marxismo encontra Bourdieu" has the tag 'livro', but when i uncheck this tag, it continues visible. why? i think it is because it has other tags that are still to be showed. let's make this rule more clear.
 is that right? ![alt text](image-1.png)
- ![alt text](image.png) center horizontally the checkboxes and add "All" and "None" options in the top. of course, clicking none unchecks all and clicking all unchecks none. if all is checked and any option is unchecked, all unchecks. if none is checked and any check is checked, none unchecks. do this both for link types and tags
- an option to allow in the graph view for one note to be shown as belonging to more than one cluster
- Local LLM support (Ollama / OpenAI-compatible API) for Ask your notes and link suggestions, operating offline alongside LSA: Expose a configurable base_url (defaulting to http://localhost:11434/v1 for Ollama) alongside a local provider preset, passing a placeholder string when the API key field is empty. Perform a short-timeout liveness check and query /v1/models to populate installed local models dynamically, falling back to LSA if the local daemon is unreachable. Route Ask your notes and link-suggestion prompts through the unified client while bounding retrieved note chunks to fit local context window limits.
- **Mind map to notes**: turn a mind map's ideas into linked notes in one step.
- **Accessibility**: an audit with Narrator and Orca, and a high-contrast theme.
- Sync between devices: synchronize a shared vault across open devices without conflicts by exchanging a deterministic, append-only operation log (using Hybrid Logical Clocks or CRDTs) either directly peer-to-peer over the same Wi-Fi network or via a user-synced folder or self-hosted endpoint. For serverless local Wi-Fi sync, discover active vault instances automatically via mDNS/DNS-SD, authenticate peers through one-time device pairing over an encrypted local socket, and stream missing delta entries incrementally via version vectors so concurrent edits converge in real time without an online server.
+- ~~selecting a text and pressing shift+8 should add * before and after the selection, instead of replacing the whole selected text by *. the same for _. selecting text and hitting tab should indent one level the selected text.~~ (shift+tab outdents too)
+- ~~alt+arrow up/down should move up/down the current line of text~~
- uma opção para que ações via mcp que não sejam apenas leitura entrem numa lista de conferência (pensar em como fazer essa tela). esse precheck deve ser desligável nas opções think of a git like or log-like structure to detail all history of edits like
`[timestamp] create note (id)`
`[timestamp] edit note (id) {+:"Text in the body of note", -:"removed text"}`
think better about how this should work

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