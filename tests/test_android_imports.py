"""The Python the Android app ships must import without the desktop-only wheels.

The APK leaves out PySide6 (the desktop interface), rapidfuzz, onnxruntime, tokenizers
and the Anthropic SDK, which have no Android builds; a core module importing one of them
at module level would crash the app at start-up. Each module is imported in a fresh
interpreter where those packages cannot be found.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MISSING_ON_ANDROID = ("PySide6", "rapidfuzz", "onnxruntime", "tokenizers", "anthropic")
# What android/app/build.gradle.kts leaves out of the APK.
DESKTOP_ONLY = {
    "zettelapp.app",
    "zettelapp.__main__",
    "zettelapp.winintegration",
    "zettelapp.platforms.windows",
    "zettelapp.platforms.windows_credentials",
    "zettelapp.platforms.linux",
    "zettelapp.platforms.linux_secrets",
    "zettelapp.mcp_main",
    "zettelapp.mcp_server",
    "zettelapp.mcp_switch",
}


def shipped_modules() -> list[str]:
    names = []
    for path in sorted((ROOT / "zettelapp").rglob("*.py")):
        rel = path.relative_to(ROOT).with_suffix("")
        if "ui" in rel.parts:
            continue
        name = ".".join(rel.parts).removesuffix(".__init__")
        if name not in DESKTOP_ONLY:
            names.append(name)
    return names


BLOCKER = f"""
import importlib.abc, sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in {MISSING_ON_ANDROID!r}:
            raise ModuleNotFoundError(f"No module named {{name!r}} (absent on Android)")
        return None
sys.meta_path.insert(0, Block())
"""


@pytest.mark.parametrize("module", shipped_modules())
def test_module_imports_without_desktop_wheels(module: str) -> None:
    code = BLOCKER + f"import {module}\n"
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr[-2000:]
