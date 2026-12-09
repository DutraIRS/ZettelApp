"""Checking the website for a newer version of ZettelApp.

One small HTTPS request for version.json on the app's website. Nothing about the user
or their notes is sent; failures of any kind are silent. What is read from it is a version
number and a sentence on what that version changed, shown as plain text: where to get it
is for each platform to say, and so is which of the versions listed there it offers (the
release's, or a store's that has it later: see Platform.release_key).
"""

from __future__ import annotations

import json
import logging
import re
import urllib.request
from dataclasses import dataclass

from zettelapp import HOMEPAGE_URL, __version__, i18n

log = logging.getLogger(__name__)

VERSION_URL = HOMEPAGE_URL + "version.json"
MAX_RESPONSE_BYTES = 16 * 1024
TIMEOUT_SECONDS = 8.0
MAX_SUMMARY = 200  # characters: one sentence, for a small card
_VERSION_RE = re.compile(r"^\d{1,4}(?:\.\d{1,4}){1,3}$")


def parse_version(text: object) -> tuple[int, ...] | None:
    """(1, 2, 0) for "1.2.0"; None for anything that isn't a plain release number."""
    if not isinstance(text, str) or not _VERSION_RE.match(text.strip()):
        return None
    parts = [int(p) for p in text.strip().split(".")]
    while len(parts) > 1 and parts[-1] == 0:  # 1.2 == 1.2.0
        parts.pop()
    return tuple(parts)


def is_newer(candidate: str, current: str = __version__) -> bool:
    new, old = parse_version(candidate), parse_version(current)
    return new is not None and old is not None and new > old


@dataclass(frozen=True)
class Release:
    version: str
    summary: str = ""  # what it changed, in the app's language; "" when the website says nothing


def _summary(value: object) -> str:
    """version.json's sentence in the app's language (in English where it has none), made
    safe to show: one line, without control characters, not too long."""
    if isinstance(value, dict):
        value = value.get(i18n.language()) or value.get("en")
    if not isinstance(value, str):
        return ""
    text = "".join(c for c in " ".join(value.split()) if c.isprintable())
    return text if len(text) <= MAX_SUMMARY else text[: MAX_SUMMARY - 1].rstrip() + "…"


def latest_release(key: str = "version", timeout: float = TIMEOUT_SECONDS) -> Release | None:
    """The newest release the website lists under *key*, or None if it can't be read or lists
    none there. "version" is the release's own; a store that offers it later has a key of its
    own ("windows", the Microsoft Store's). The sentence on what changed is about "version", so
    a release under another key has it only when it is that same version."""
    request = urllib.request.Request(
        VERSION_URL,
        headers={"User-Agent": f"ZettelApp/{__version__}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_RESPONSE_BYTES + 1)
        if len(data) > MAX_RESPONSE_BYTES:
            return None
        payload = json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - offline, blocked, malformed: never an error
        log.info("Update check skipped: %s", exc.__class__.__name__)
        return None
    version = payload.get(key) if isinstance(payload, dict) else None
    if not isinstance(version, str) or not parse_version(version):
        return None
    same = parse_version(version) == parse_version(payload.get("version"))
    return Release(version.strip(), _summary(payload.get("summary")) if same else "")


def available_update(key: str = "version") -> Release | None:
    """A newer release than this version under version.json's *key*, or None (also when the
    check fails)."""
    release = latest_release(key)
    return release if release is not None and is_newer(release.version) else None
