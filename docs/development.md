# Development

ZettelApp is written in Python with [Qt for Python (PySide6)](https://doc.qt.io/qtforpython-6/).

## Set up

You need Python 3.12 or later on Windows or Linux, and Git.

Windows:

```powershell
git clone https://github.com/DutraIRS/ZettelApp.git
cd ZettelApp
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python -m zettelapp
```

Linux:

```bash
git clone https://github.com/DutraIRS/ZettelApp.git
cd ZettelApp
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
python -m zettelapp
```

Run from a checkout, ZettelApp keeps its settings, logs, backups, caches and default vault in the
checkout's `.dev-profile/` folder (ignored by git), whatever the shell sets, so `python -m zettelapp`,
the tests and the tools never open, migrate or rewrite the vault and settings of a ZettelApp
installed on the same computer. To try a copy of a real vault, copy its folder and open the copy.

## Tests

```powershell
pytest   # Windows
```

On Linux, run the suite with Qt's offscreen platform:

```bash
QT_QPA_PLATFORM=offscreen pytest
```

The tests cover:

- the core library: storage, similarity measures, the Naive Bayes suggester, clustering, export and
  import, Anki, quizzes, Zotero, the LLM providers (no network) and the MCP server;
- the security checks;
- a smoke test of the main window, run offscreen.

They never touch your real preferences or keyring entries beyond a throwaway test key.

## Useful tools

| Command | What it does |
|---|---|
| `python tools/make_icon.py` | Redraws the app icon (`zettelapp/resources/icon.ico`, PNGs) and the website icons. |
| `python tools/screenshots.py` | Renders screenshots of the real app (light and dark) into `website/assets/screenshots/`, using a demo vault (`tools/demo_vault.py`) and temporary settings. |
| `python tools/build_site.py` | Builds the documentation pages of the website (`website/docs/`, and `website/<language>/` from `docs/<language>/`) from Markdown, the language script and `website/version.json` from the app version. `--microsoft-store` also asks the Microsoft Store which version it offers, for version.json's `"windows"` (`tools/microsoft_store.py`); only the website workflow passes it, so a local build makes no request. |
| `python tools/i18n.py extract` | Collects every interface string passed to `_()`, `n_()` and `N_()` into `zettelapp/resources/locales/messages.json` (a test fails when it is out of date). |
| `python tools/i18n.py check` | Reports missing, stale and broken entries in each translation catalogue. |

## Build the Windows app

```powershell
pwsh packaging/build.ps1
```

This produces:

- `dist/ZettelApp/`: the app folder (PyInstaller, one-folder mode) with `ZettelApp.exe` and the console
  MCP server `zettelapp-mcp.exe`;
- `dist/ZettelApp-Portable.zip`;
- `dist/ZettelApp-Setup.exe`, when [Inno Setup 6](https://jrsoftware.org/isinfo.php) is installed: a
  per-user installer (no administrator rights) with a language picker, Start menu shortcut, uninstaller
  and `zettelapp://` link registration;
- `dist/ZettelApp.msix`, when the Windows SDK is installed: the Microsoft Store package
  (`packaging/build-msix.ps1`; `-SkipMsix` leaves it out);
- `dist/SHA256SUMS.txt`.

### The Microsoft Store package (MSIX)

`packaging/build-msix.ps1` packs `dist/ZettelApp/` with MakeAppx: a full-trust desktop app with the
`zettelapp://` protocol and a `zettelapp-mcp.exe` execution alias in its manifest, logos drawn by
`packaging/make_msix_assets.py` and indexed by MakePri. The `.msix` is unsigned: Partner Center signs
it on upload. Its identity is the one Partner Center reserved for the app (*Product management ▸
Product identity*): `DutraIRS.ZettelApp`, publisher `CN=53099347-7B2E-461F-AD4A-B9F301A1269D`, the
script's defaults (Store ID 9PB0HCDXF63D). The release workflow keeps each version's `.msix` as a
workflow artifact (`microsoft-store-package`) to upload to Partner Center.

Inside the package, the app detects it (`platforms.current().packaged()`): it doesn't check for updates
(the Store updates it), Options doesn't offer to register `zettelapp://` links (the manifest does), and
the Claude Desktop setup points at the `zettelapp-mcp.exe` alias, since files inside `WindowsApps`
can't be started by their path.

Windows installs only signed packages, so the unsigned `.msix` can't be installed locally; the
Store's signed build is the one to install.

The executables carry Windows version information and the app icon. One-folder builds start faster and
trigger fewer antivirus false positives than single-file builds.

## Build the Linux app

```bash
bash packaging/build-linux.sh
```

This produces:

- `dist/ZettelApp/`: the app folder (PyInstaller, one-folder mode) with the desktop app `zettelapp` and
  the console MCP server `zettelapp-mcp`;
- `dist/ZettelApp-Linux-x86_64.tar.gz`: the same folder, portable archive;
- `dist/ZettelApp-Linux-amd64.deb`: the package for Debian-based distributions (needs `dpkg-deb`),
  which installs the folder under `/usr/lib/ZettelApp`, `zettelapp` and `zettelapp-mcp` on `PATH`, the
  application entry with the `zettelapp://` scheme handler, the AppStream metadata and the icon;
- `dist/SHA256SUMS-linux.txt`.

Both executables are self-tested offscreen as part of the build (the script fails otherwise). The
metadata is validated in CI: `desktop-file-validate`, `appstreamcli validate` and a YAML/XML parse of
the Flatpak manifest (`packaging/flatpak/`) and the Snap recipe (`packaging/snap/`). To build those:

```bash
flatpak-builder --force-clean --install-deps-from=flathub --install --user \
    build/flatpak packaging/flatpak/io.github.DutraIRS.ZettelApp.yml
snapcraft  # in packaging/snap/, or pass -d snapcraft.yaml; snap install --dangerous zettelapp_*.snap
```

## Build the Android app

The Android app runs the same Qt-free core through **Chaquopy**, which embeds Python inside a normal
Android app: native Kotlin/Compose screens drive storage, models, search, Markdown rendering, sync,
import and export, and security through the small [`zettelapp.mobile`](../zettelapp/mobile.py)
facade. The desktop UI (PySide6) isn't shipped on Android. Both apps read the same translation
catalogs. What the app does is in [ZettelApp on Android](android.md).

### Building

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

### Where the code lives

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

## Release

1. Update `__version__` in `zettelapp/__init__.py`, `CHANGELOG.md` and the `<releases>` of
   `packaging/io.github.dutrairs.zettelapp.metainfo.xml`, and add one sentence on what
   changed since the previous version, in every language, to `tools/site_content/release_summary.json`
   (the update notice shows it). Run `python tools/build_site.py` (it also writes `website/version.json`
   from `zettelapp.__version__` and that sentence, which installed copies read to learn about new
   versions) and commit the result. Merging this deploys nothing: the website workflow skips a
   version that has no public GitHub release, and the release workflow starts it once the release
   is public, which is what announces the version on Linux. Windows copies announce the version
   the Microsoft Store offers instead (`"windows"` in version.json), since their **Download** button
   opens the Store: a workflow of its own (`.github/workflows/store-check.yml`) asks the Store every
   hour and redeploys the site when its version changes, so the notice follows certification within
   about an hour. Each release turns that check on; it turns itself off once the Store's version,
   the website's `"windows"` and the website's `"version"` are the same.
2. Commit, then tag and push: `git tag v1.0.1; git push origin v1.0.1`.
3. GitHub Actions checks that the tag matches the app version, runs lint, formatting, the tests and the
    dependency audit, builds the app on Windows and Linux and drafts a GitHub release with
    `ZettelApp-Setup.exe`, `ZettelApp-Portable.zip`, the Linux `.deb` and portable `.tar.gz`, and a
    combined `SHA256SUMS.txt`. The website's download buttons always point to the latest release. A
    later job builds the Snap from the tagged commit, attaches it to the release and — when the
    repository secret `SNAPCRAFT_STORE_CREDENTIALS` is set — publishes it to the Snap Store. The
    last job (`announce`) makes the release public, with all its files at once, and deploys the
    website.
    The `msstore` job sends the signed MSIX to Partner Center as a new Microsoft Store submission,
    with the version's summary as its "What's new", when the secrets `PARTNER_CENTER_TENANT_ID`,
    `PARTNER_CENTER_SELLER_ID`, `PARTNER_CENTER_CLIENT_ID` and `PARTNER_CENTER_CLIENT_SECRET` are
    set; the Store certifies it within a few days. It replaces a submission still pending, so don't
    submit by hand while a release is in certification.
4. The same tag starts the Google Play workflow (`.github/workflows/play.yml`): it builds the signed
    Android bundle and releases it to the closed testing track, with the same summary as its release
    notes. It needs `ANDROID_UPLOAD_KEYSTORE_BASE64`, `ANDROID_UPLOAD_KEYSTORE_PASSWORD` and
    `PLAY_SERVICE_ACCOUNT_JSON`; run it by hand to send a bundle to another track.

A release needs a **code-signing certificate**, stored in the repository secrets
`WINDOWS_SIGNING_CERT_BASE64` and `WINDOWS_SIGNING_CERT_PASSWORD`. Without it the release job stops,
unless the repository variable `ALLOW_UNSIGNED_RELEASE` is set to `true` to approve an unsigned release
(see `.github/workflows/release.yml`).

The CI workflow (`.github/workflows/ci.yml`) runs each check as its own step: lint, formatting, the
dependency audit and a check that the generated website files are up to date (it fails when
any generated file under `website/` differs from what `tools/build_site.py` writes), then the tests
and a build of the packaged app with its self-test.

`packaging/build.ps1` finds Inno Setup on `PATH`, installed for the current user
(`%LOCALAPPDATA%\Programs\Inno Setup 6`) or for everyone.

The vault database has a **schema version** (currently 8: migrations add tag provenance, link styles, alarms,
the tag ontology, start arrows, duplicate links and the change journal; `core/vault/schema.py` lists them). Older vaults are upgraded automatically when opened.

The website (`website/`) is deployed to GitHub Pages by `.github/workflows/pages.yml` whenever `docs/` or
`website/` change on `main`, provided the version on `main` has its GitHub release; otherwise the
release workflow deploys it when it publishes that release.

## Project layout

```text
zettelapp/
  core/            Qt-free logic (tested without a GUI)
    storage.py     the vault (Vault): opening, transactions, change notifications; what callers import
    vault/         Vault's parts, one module per concern: schema.py (schema, migrations), notes.py
                   (notes, trash), tags.py (tags, tag ontology), links.py (links, link types),
                   search.py, alarms.py, review.py (cards, review state, suggestion feedback),
                   journal.py (change journal, proposals, undo, conflicts), files.py (images,
                   backups); base.py: what they share
    similarity.py  Levenshtein, Jaro-Winkler, Jaccard, TF-IDF and LSA
    suggest.py     Naive Bayes link suggester
    search.py      hybrid search for the note list; adaptive.py: learning from feedback
    embeddings.py  optional semantic search: model download, vectors, inference
    cluster.py     k-means, hierarchical clustering, silhouette, cluster keywords
    network.py     degree distribution, power-law fit, betweenness, PageRank, clustering
    graph.py       subgraphs and force-directed layout (2D/3D)
    render.py      safe Markdown rendering (notes, exports, Anki)
    export.py      export formats; importer.py: imports
    anki.py        .apkg export and AnkiConnect sync
    quiz.py        SM-2 scheduling and quiz generation
    zotero.py      Zotero local API client
    llm.py         AI providers (registry + adapters) and retrieval
    secrets.py     API keys in the system's keyring (see platforms/), else in memory
    security.py    validation of URLs, file names, images, archives
  ui/              PySide6 widgets: main window, editor, graph views, pages, dialogs, theme
    window/        parts of the main window: menus, alarms, export and import, semantic
                   search, updates, the MCP switch
    options/       Tools ▸ Options, one module per page
  resources/       icon, adventure illustrations, translation catalogues (locales/)
  i18n.py          interface languages: _(), n_(), plural rules, loading catalogues
  platforms/       what differs between systems, behind one interface (where files go,
                   showing one in the file manager, zettelapp:// links, alarm
                   notifications, the keyring, the desktop's fonts, accent colour and dark
                   style, the taskbar identity, window frames, where updates come from):
                   windows.py (and windows_credentials.py), linux.py (and linux_secrets.py),
                   android.py
  mcp_server.py    MCP server; mcp_main.py: its entry point (zettelapp-mcp.exe)
  app.py           startup, single instance, logging
  settings.py      preferences (QSettings)
tests/             pytest suite
tools/             icon, screenshots, demo vault, website builder, translation tools
packaging/         PyInstaller specs, version info, Inno Setup script, Windows and Linux build scripts,
                   .desktop entry, AppStream metainfo, Flatpak manifest, Snap recipe
docs/              this documentation (also published on the website)
website/           the GitHub Pages site
```

## Adding an AI provider

Add an entry to `PROVIDERS` in `zettelapp/core/llm.py`:

```python
"mistral": ProviderInfo(
    "mistral", "Mistral", OPENAI_COMPATIBLE, "https://api.mistral.ai/v1", "mistral-large-latest",
    ("mistral-large-latest",), "https://console.mistral.ai/api-keys"),
```

Providers that speak the OpenAI chat-completions protocol need nothing else. For a new protocol, write an
adapter class with `stream()` and `list_models()` and register it in `_ADAPTERS`. Keys are stored under
`ZettelApp/llm/<id>` automatically, and the Options page lists the new provider.
