# Porting a Python desktop app to Android: what Euterpes taught us

Notes distilled from porting Euterpes (PySide6 desktop app, Python core) to Android with
**Chaquopy**: native Kotlin and Jetpack Compose screens driving the same Python core.
Items marked *(verified)* were hit or measured on Euterpes; the rest is general Android
knowledge that bears on a port. Written for ZettelApp, which has its own `android/` folder.

## 1. The shape that worked

- **Do not port the GUI toolkit.** Qt for Python does not ship to Android in a form you want to
  maintain. Keep the *core* (model, parsing, engraving or indexing, search, import/export)
  free of Qt and run it on Android; write the screens again in Kotlin and Compose. *(verified)*
- **One Qt-free facade module** (Euterpes: `euterpes/mobile.py`) is the only thing Kotlin
  calls. Keep it small and boring: functions that take and return primitives, strings, JSON
  or `bytes`. Everything else stays behind it. *(verified)*
- **Enforce the boundary by tooling.** Run `mypy --strict` over the core, the services and the
  facade, and have a test that fails if anything in the core imports `PySide6`. A core that
  quietly imports Qt cannot run on the phone. *(verified; Euterpes' CI only ran mypy
  late, and it found a dozen errors)*
- **Return draw lists, not pixels.** Euterpes' engraver produces a display list (glyphs, lines,
  curves); Kotlin draws it on a Compose `Canvas`. The same list drives PDF, PNG and SVG
  export. For ZettelApp the analogue is: the graph layout is computed in Python and
  Kotlin only draws positions and edges.
- **Mutable module state in the facade is a smell.** Euterpes' `mobile.py` has ~10 `global`
  variables (the open score, layout cache, taps, tools…). It works because there is one
  activity, but it makes tests order-dependent and process death painful. Prefer one session
  object that Kotlin holds. *(verified)*

## 2. Chaquopy specifics

- Chaquopy embeds CPython in the APK; pure-Python code runs as is. Native wheels must be
  **built for Android**: Chaquopy's own index (`chaquo.com/pypi-<n>`) has numpy, scipy,
  pillow, lameenc and many more; anything else must be pure Python or built by you. Check
  <https://chaquo.com/pypi-13.1/> before depending on a package. *(verified)*
- **Dependencies that do not exist on Android** (Qt, `sounddevice`, `python-rtmidi`,
  PyInstaller) must be absent from the Android requirements. Keep a separate requirement
  list for the app and import platform libraries lazily. Audio output and MIDI go through
  Android APIs on the Kotlin side (`AudioTrack`, Android MIDI). *(verified)*
- **Version matrix is strict.** The Python version Chaquopy runs, the *build* Python on the
  development machine (`buildPython`) and the wheels' tags (`cp313`) must all agree. Chaquopy
  rejects a mismatch with an unhelpful pip error. Pip runs with `--only-binary`, so a package
  with no Android wheel fails the build instead of compiling. *(verified)*
- **Chaquopy 17+ is needed for 16 KB page support** (see Play, below); it works best with
  Python 3.13. Moving from Python 3.12 to 3.13 changed the wheels pulled (lameenc 1.7.0
  `cp313` `android_24`). Pin `lameenc` etc. to what the index has for that version, not the
  desktop's newest. *(verified)*
- Build Python for Chaquopy can be installed with `uv python install 3.13`; point
  `local.properties` or `-Peuterpes.buildPython=` at it. Keep `local.properties` out of git.
- **Kotlin calls Python through `PyObject`**: every call crosses the JNI boundary and
  converts arguments. Many small calls are slow; one call that returns a list or JSON is
  fast. Call Python off the main thread (coroutines, `Dispatchers.Default`); the first call
  after launch pays interpreter start-up (about a second or more), so start it in
  `Application.onCreate` or on a splash.
- Python on the phone is slower than on a laptop (Euterpes saw a large multiple on big
  scores). The *algorithms* matter more than the constant: see §4.
- App storage: use `filesDir` / `cacheDir`, hand them to Python as paths. There is no user
  home. User files go through the **Storage Access Framework** (`ACTION_OPEN_DOCUMENT`,
  `ACTION_CREATE_DOCUMENT`) as URIs; copy the bytes into app storage, give Python a path,
  copy results back out. Python cannot open a `content://` URI directly. *(verified)*

## 3. Compose and UI

- **Design for two classes of screen from the start**: tablet (rail and side panels as the
  desktop) and phone (one panel at a time, sections named in a row). Euterpes began on
  tablets and phones came after; retrofitting was the expensive part.
- **Arm-then-apply** worked better than drag-and-drop for a touch editor: a toolbar symbol
  stays pressed, a status line says what is armed, each tap applies. A long press names a
  symbol (touch has no hover tooltips).
- Touch gestures need a clear grammar: tap chooses; press-hold-drag draws a box; one finger
  pans when reading; two pinch; double tap zooms. Document it in the app.
- Respect **light/dark** and system font scale, but keep content that models paper (a
  score, a printed note) light in both themes if that is what the desktop does.
- The soft keyboard covers half a phone: hide chrome while a text box is open.
- Emulator layout checks catch most problems; real devices differ in gesture-navigation
  insets and cutouts. Handle `WindowInsets` explicitly under edge-to-edge (mandatory when
  targeting Android 15+).

## 4. Performance: what actually bit us *(verified)*

Large Euterpes pieces (a concerto, a symphony) took minutes to open on Android. The causes
were all algorithmic and invisible on a fast desktop:

| Cause | Fix |
|---|---|
| For each system, scan *all* events | Index events once (sorted), `bisect` to the slice |
| `bar_at(position)` / `change_at(position)` linear | `bisect` on a sorted starts list, linear fallback only for odd data |
| Sorting inside each drawer, per draw | Sort once per line, cache on the analysis object |
| Hit testing every ink item for each query | Column grid index (`INK_COLUMN`) |
| Re-laying out the whole score for a cursor move | Cache layout; move only the cursor |

Results on the desktop: concerto pages 36 s to 8 s; symphony follow view 66 s to 9.4 s.
General rules:

1. **Profile on desktop with a big input first**; `cProfile` finds quadratic behaviour there
   at no emulator cost. Fix it before porting more.
2. **Lay out lazily**: only lines in or near the viewport need draw items; keep a cheap
   height/position index for the rest.
3. **Cache by the thing that invalidates it** (score version, zoom bucket), not by time.
4. **Never block the UI thread on Python**; show progress and allow cancel.
5. Keep time budgets as tests (a big fixture must lay out under N seconds on the CI box).
6. Time on an **x86_64 emulator with hardware acceleration** as a relative guide, but a real
   mid-range ARM phone is slower than your emulator for pure Python. Assume 3 to 10 times
   slower than a laptop.

## 5. Build, signing and release

- **Gradle/AGP/SDK**: AGP 8.9.x supports `compileSdk 36`; Chaquopy 17.2 works with it. Play
  currently requires a recent `targetSdk` (Android 15 by Aug 2025; Android 16 for updates
  after the 2026 deadline) so budget for each yearly bump: behaviour changes (edge-to-edge,
  predictive back, foreground-service types, background restrictions) land with it.
- **16 KB page size**: Play requires native libraries aligned for 16 KB pages for apps that
  target Android 15+ (deadline Nov 2025 for new apps, extended to Feb 2027 for updates).
  Needs AGP 8.5.1+ (zip alignment) and **every `.so`** (including Python's and every wheel's)
  built with `p_align` 0x4000. Chaquopy 17+ ships compliant runtime; check wheels. Verify with
  `zipalign -c -P 16 -v 4 app.apk` and `llvm-readelf -l lib.so | grep LOAD` (alignment
  `0x4000`). Android Studio's *APK Analyzer* also flags it.
- **Debug vs release**: a debug APK is signed with the debug key and cannot be uploaded to
  Play. Play wants an **AAB** (`./gradlew bundleRelease`), signed with your *upload key*;
  with **Play App Signing** (default) Google holds the real app-signing key, so a lost upload
  key can be reset, but a lost key without Play App Signing means a dead app.
- **Keystore hygiene**: create it once (`keytool -genkeypair -v -keystore upload.jks
  -alias upload -keyalg RSA -keysize 2048 -validity 10000`), keep it **outside the repo**, load
  its path and passwords from a git-ignored `keystore.properties` or environment variables,
  and **back it up in two places**. Never commit it, never put passwords in
  `build.gradle.kts`.
- Release builds: enable R8/minify and **keep rules** for Chaquopy (`com.chaquo.python.**`)
  and anything reflected on. Test the release build, not just debug; shrinking breaks
  things debug never shows.
- **APK size**: Python plus numpy plus wheels is tens of MB per ABI. Use `abiFilters`
  (`arm64-v8a` for phones; add `x86_64` only for emulators in debug) or let the AAB split
  per ABI so users download one.
- Play listing needs: privacy policy URL, Data Safety form, content rating, target
  audience, screenshots (phone, 7" and 10" tablet), app icon (512 px), feature graphic.
  New personal accounts must run a **closed test with at least 12 testers for 14 days**
  before production.
- CI: build the debug APK and run Kotlin unit tests on `ubuntu-latest` with JDK 21 and a
  Chaquopy-compatible Python; upload the APK as an artifact. A separate, manually triggered
  workflow can build the signed AAB from secrets.

## 6. Emulator and tooling on a small disk

- Put **everything big on another drive**: `GRADLE_USER_HOME`, the SDK, the AVD folder
  (`ANDROID_AVD_HOME`), `ANDROID_USER_HOME`, the uv Python. The Android SDK, system images
  and Gradle caches reach many GB and a C: drive fills quickly. *(verified)*
- Use **throwaway AVDs**; delete them when finished. Prefer an x86_64 image with
  hardware acceleration (WHPX/Hyper-V on Windows, HAXM is gone).
- `adb install -r`, `adb logcat -s python.stdout python.stderr` shows Python's print output
  and tracebacks under Chaquopy. `adb shell am start -n pkg/.MainActivity` to launch;
  `adb exec-out screencap -p > shot.png` for screenshots.
- Use a **git worktree** for the Android branch so the desktop branch and Android build trees
  never fight; Gradle `build/` and `.gradle` folders are git-ignored.

## 7. Behaviour that differs from a desktop

- **Process death**: Android kills background apps. Save the document on `onPause`/`onStop`
  and restore from disk, not from memory. Python module state is gone with the process.
- **No bin and no file manager**: deleting a library item deletes it; tell the user.
- **Back button / predictive back** must close dialogs, then panels, then go up, before
  leaving the app.
- **Audio**: low-latency playback uses `AudioTrack` (or Oboe); synthesize in Python in a
  worker, hand PCM to Kotlin in chunks. Handle audio focus (calls, other apps) and pause on
  headphone unplug.
- **Permissions**: ask at the moment of use (microphone for recording or tuner); explain
  why; handle denial. No broad storage permission: use SAF and the app's own directory.
- **Fonts**: bundle the fonts the core needs (music or text) as assets and give Python their
  paths; do not assume system fonts.
- **Locale**: Android's locale and the app's language setting are separate; decide which
  wins and test right-to-left if you ship Arabic.
- **Privacy**: no network from the core unless the user asks; state it in the store listing
  (matches the project promise that data stays on the device).

## 8. Process lessons

1. Land the **shared core first**, with tests, before any Kotlin: the facade's Python tests
   (`tests/test_mobile.py`) run in CI on the desktop and catch most regressions cheaply.
2. Keep one **ADR** per decision (why Chaquopy over alternatives, one core for every
   platform). Euterpes: ADR 7 and ADR 11.
3. Run **strict typing in CI from day one**; it is the cheapest enforcement of the facade
   boundary.
4. **Generated files** (translation message lists, golden display lists) should be
   regenerated by the build script before the tests compare them, not by hand; otherwise a
   line-number move in a source file fails a release build.
5. Keep the Android branch merged from the desktop branch often; long-lived divergence
   became a fast-forward chore. Euterpes' `android-port` is rebased onto each release.
6. Time-box device testing: do a **UI tour** (every screen, portrait and landscape, light
   and dark, phone and tablet) before each release, with a checklist file in the repo.

## 9. A checklist for ZettelApp

- [ ] Core has no `PySide6` import (add a test) and passes `mypy --strict`.
- [ ] One facade module; Kotlin never reaches around it.
- [ ] Android requirement list separate; every native package has an Android wheel.
- [ ] Python version, `buildPython`, and wheel tags agree (3.13 for Chaquopy 17).
- [ ] Heavy work off the main thread; a big-vault fixture opens within a time budget.
- [ ] Documents saved on pause; restored on start.
- [ ] Release signing from an off-repo keystore (backed up); AAB builds; R8 keep rules tested.
- [ ] 16 KB alignment verified on the final AAB's `.so` files; target SDK current.
- [ ] Store listing, privacy policy, Data Safety, and the closed-test requirement planned.
