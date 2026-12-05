# ZettelApp videos

Two videos are generated here from the real app. Nothing is filmed by hand and no stock
material is used:

| Video | Storyboard | Length | Output |
|---|---|---|---|
| The intro: the app in a minute | [storyboard.py](storyboard.py) | ~1 min | `out/zettelapp-intro.mp4` (+ `-es`, `-fr`) |
| The feature tour: nine chapters | [features.py](features.py) | ~5 min | `out/zettelapp-features.mp4` |

Each video is built from:
- **Footage:** ZettelApp itself, driven offscreen on the demo vault and captured frame by
  frame at 2880×1800. The widget rectangles are recorded too, so the video can point at
  the tools.
- **Voice:** [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (Apache-2.0), run
  locally through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx). The voice is
  `af_heart` at 1.08× speed.
- **Music:** synthesized from scratch in [music.py](music.py), and as public domain as the
  rest of the repository. It follows the edit: the groove starts when the app appears, a
  riser and crash mark each chapter, and the music drops out for the end card.
- **Composition:** Qt draws every frame in [compose.py](compose.py): the camera moves,
  spotlights, pointer, chapter cards and captions. Frames go straight to ffmpeg.
- **Outputs:** an `.srt` subtitle file, a thumbnail, and for the tour a `.chapters.txt` with
  YouTube chapter timestamps.

## One-time setup

1. The app's own environment (`.venv` at the repository root) runs the capture and the
   composition.
2. ffmpeg must be on `PATH`.
3. The voice needs its own small environment, because Kokoro wants Python 3.12. Create it
   and download the model files into `videos/models/` (about 350 MB, ignored by git):

```sh
uv venv --python 3.12 videos/.venv
uv pip install --python videos/.venv/Scripts/python.exe kokoro-onnx soundfile
curl -L -o videos/models/kokoro-v1.0.onnx https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -L -o videos/models/voices-v1.0.bin  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

## Making the videos

The steps run from the repository root. `ZETTELAPP_VIDEO` picks the video: `intro` is the
default, `features` is the other.

```sh
# 1. Footage (app environment). The tour reuses the intro's shots and adds its own.
python videos/capture.py
python videos/capture_features.py

# 2. Narration (voice environment). Clips whose text hasn't changed are kept.
ZETTELAPP_VIDEO=features videos/.venv/Scripts/python.exe -I videos/narrate.py

# 3. Check moments as stills, then render (app environment)
ZETTELAPP_VIDEO=features python videos/compose.py --stills 12,95.5
ZETTELAPP_VIDEO=features python videos/compose.py --from 60 --to 75   # a clip: *-clip.mp4
ZETTELAPP_VIDEO=features python videos/compose.py                     # the whole video
```

- **Render time:** a full render of the tour takes six to nine minutes on the CPU (16 to
  23 frames a second).
- **NVENC:** it is used when the NVIDIA driver supports it (version 610 or later for the
  ffmpeg in use), and libx264 otherwise.
- **Music cache:** the music is cached in `build/music/` by its timing, so re-renders with
  the same narration skip the minute it takes to synthesize.
- **Partial renders:** `--from`/`--to` write to a `-clip` file and never replace the full video.

## Editing a video

A storyboard is a list of beats, and each beat is one narration line. The fields are
documented at the top of [storyboard.py](storyboard.py):
- `show`, `play` and `wipe` choose the captured frames on screen.
- `cam` moves the camera.
- `spots` puts labelled spotlights on widgets.
- `cursor` moves the pointer.
- `chips` adds badges.

Every time inside a beat is a fraction of the beat's length, so rewording a line moves its
actions with it. Frames are named `shot/mark` (marks are set in the capture scripts) or
`shot/#n` by number. Targets are the widget names the capture scripts record. A beat with
a `chapter` opens a chapter in the tour.

To see where each sentence falls inside its beat, read `build/voice/features/voice.json`.
Each clip's length is there; the beat's length is `lead + speech + gaps + tail`.

Words the voice gets wrong go in `PRONOUNCE`, as a spelling it reads right. Check a
spelling with:

```sh
videos/.venv/Scripts/python.exe -I -c "from kokoro_onnx import Kokoro; k = Kokoro('videos/models/kokoro-v1.0.onnx', 'videos/models/voices-v1.0.bin'); print(k.tokenizer.phonemize('Zettel-kahsten', 'en-us'))"
```

## Translations

The intro has Spanish and French versions, and a Portuguese one waits for a voice that
sounds natural. Set `ZETTELAPP_VIDEO_LOCALE` (`es`, `fr`, `pt`) for all three steps:
- **Capture:** the app runs in that language on a translated demo vault
  (`demo_vault_<locale>.py`).
- **Narration and subtitles:** these come from the storyboard's translation dictionaries.
- **Voice:** `ZETTELAPP_VIDEO_VOICE` and `ZETTELAPP_VIDEO_SPEED` try another voice. The
  output name then carries its tag.

## Safety

The capture scripts run the real app in a throwaway profile:
- Settings, data and the vault live in a temporary folder.
- Real paths on screen are replaced with generic ones.
- Notifications are muted.
- The keyring, the network and the MCP switch are never touched. The MCP switch is only
  drawn as on.
- `capture_features.py` copies the semantic search model from your profile, if you have
  it, and nothing else.
