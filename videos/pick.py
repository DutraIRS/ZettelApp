"""Which video the tools work on, from ZETTELAPP_VIDEO: "intro" (the default, storyboard.py)
or "features" (features.py). Plain Python: imported by narrate.py in the TTS environment
and by compose.py in the app's.

    ZETTELAPP_VIDEO=features  python videos/compose.py
"""

from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

VIDEO = os.environ.get("ZETTELAPP_VIDEO", "intro")
sb = importlib.import_module("storyboard" if VIDEO == "intro" else VIDEO)


def voice_dir() -> Path:
    """The narration clips: build/voice for the English intro (as before), a folder per
    video and per translation otherwise."""
    base = HERE / "build" / "voice"
    if VIDEO != "intro":
        base = base / VIDEO
    return base if sb.LOCALE == "en" else base / sb.LOCALE


def shots_dir() -> Path:
    """The captured shots, shared by every video of one language."""
    base = HERE / "build" / "shots"
    return base if sb.LOCALE == "en" else base / sb.LOCALE


def name() -> str:
    """The output files' stem: zettelapp-intro, zettelapp-features-es, ..."""
    stem = f"zettelapp-{VIDEO}"
    if sb.LOCALE != "en":
        stem += f"-{sb.LOCALE}"
    if getattr(sb, "VOICE_TAG", ""):
        stem += f"-{sb.VOICE_TAG}"
    return stem
