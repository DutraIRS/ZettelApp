"""Synthesize the narration with Kokoro-82M, one clip per sentence, on this computer.

Run with the video environment:  videos/.venv/Scripts/python videos/narrate.py
(set ZETTELAPP_VIDEO=features for the features review).
Needs videos/models/kokoro-v1.0.onnx and voices-v1.0.bin (see README.md).

Output: videos/build/voice/<beat>-<n>.wav (24 kHz mono) and voice.json with each clip's
text and length, which compose.py uses for the timeline and the subtitles. A clip whose
text, voice and speed have not changed is kept.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from pick import sb, voice_dir  # noqa: E402  (ZETTELAPP_VIDEO picks the storyboard)

OUT = voice_dir()
MODELS = HERE / "models"


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def spoken(text: str) -> str:
    for written, said in sb.PRONOUNCE.items():
        text = text.replace(written, said)
    return text


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    index_file = OUT / "voice.json"
    old = json.loads(index_file.read_text(encoding="utf-8")) if index_file.exists() else {}
    kokoro = None
    index: dict[str, list[dict]] = {}
    for beat in sb.BEATS:
        clips = []
        for n, sentence in enumerate(sentences(beat.say)):
            name = f"{beat.id}-{n}.wav"
            key = hashlib.sha1(f"{sb.VOICE}|{sb.SPEED}|{spoken(sentence)}".encode()).hexdigest()
            previous = next((c for c in old.get(beat.id, []) if c["file"] == name), None)
            if previous and previous.get("key") == key and (OUT / name).exists():
                clips.append(previous)
                continue
            if kokoro is None:
                kokoro = Kokoro(str(MODELS / "kokoro-v1.0.onnx"), str(MODELS / "voices-v1.0.bin"))
            audio, rate = kokoro.create(
                spoken(sentence), voice=sb.VOICE, speed=sb.SPEED, lang=sb.LANG
            )
            audio = np.asarray(audio, dtype=np.float32)
            sf.write(OUT / name, audio, rate, subtype="PCM_16")
            clips.append({"file": name, "text": sentence, "seconds": len(audio) / rate, "key": key})
            print(f"  {name}: {len(audio) / rate:.2f}s  {sentence}")
        index[beat.id] = clips
    index_file.write_text(json.dumps(index, indent=1), encoding="utf-8")
    total = sum(c["seconds"] for clips in index.values() for c in clips)
    print(f"Narration: {total:.1f}s of speech in {sum(map(len, index.values()))} clips")


if __name__ == "__main__":
    main()
