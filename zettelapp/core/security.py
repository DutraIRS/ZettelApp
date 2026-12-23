"""Input validation used wherever untrusted data enters the app.

Untrusted data includes note text (it may come from imports), URLs typed by
the user, image files, archives, and messages from the zettelapp:// protocol
handler. Everything here fails closed: unknown input is rejected.
"""

from __future__ import annotations

import ntpath
import posixpath
import re
import sys
import unicodedata
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import TypeGuard
from urllib.parse import quote, unquote, urlsplit

from zettelapp import URL_SCHEME
from zettelapp.i18n import _

WEB_SCHEMES = frozenset({"http", "https", "mailto"})
MAX_URL_LENGTH = 2048
IS_POSIX = sys.platform != "win32"

# Matched whole: "$" would also accept a line break at the end.
NOTE_ID_RE = re.compile(r"[0-9]{14}(?:-[0-9]{1,4})?")
ASSET_NAME_RE = re.compile(r"[0-9a-f]{20}\.(?:png|jpg|gif|webp|bmp)")

MAX_IMAGE_BYTES = 25 * 1024 * 1024

_WINDOWS_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


class UnsafeInputError(ValueError):
    """Raised when input fails validation."""


def loopback_http(port: int, path: str = "") -> tuple[str, urllib.request.OpenerDirector]:
    """The URL http://127.0.0.1:<port><path> and an opener that never uses a proxy, so requests
    to a local app (Anki, Zotero) can't leave this computer. ValueError for an invalid port."""
    if not 1 <= int(port) <= 65535:
        raise ValueError("Invalid port")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return f"http://127.0.0.1:{int(port)}{path}", opener


def is_valid_note_id(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and bool(NOTE_ID_RE.fullmatch(value))


def is_valid_asset_name(value: object) -> bool:
    return isinstance(value, str) and bool(ASSET_NAME_RE.fullmatch(value))


def is_valid_device_id(value: object) -> TypeGuard[str]:
    """Whether *value* can be the id another device gives for itself: short, printable text."""
    return isinstance(value, str) and 0 < len(value) <= 128 and value.isprintable()


def is_safe_web_url(url: str) -> bool:
    """True for http(s) URLs with a host and for mailto: links."""
    if not isinstance(url, str) or not url or len(url) > MAX_URL_LENGTH:
        return False
    if _CONTROL_CHARS.search(url) or " " in url.strip():
        return False
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return False
    scheme = parts.scheme.lower()
    if scheme not in WEB_SCHEMES:
        return False
    if scheme in ("http", "https"):
        return bool(parts.hostname)
    return bool(parts.path)


ZOTERO_KEY_RE = re.compile(r"[A-Z0-9]{8}")
_ZOTERO_URL_RE = re.compile(
    r"^zotero://(?:select|open-pdf)/(?:library|groups/\d{1,12})/items/"
    r"[A-Z0-9]{8}(?:\?page=\d{1,5})?$"
)


def is_zotero_url(url: object) -> bool:
    """Only "select item" and "open PDF" links into Zotero are accepted."""
    return isinstance(url, str) and bool(_ZOTERO_URL_RE.match(url.strip()))


def is_openable_url(url: object) -> bool:
    """Links ZettelApp will hand to Windows: web pages, e-mail and Zotero items."""
    return isinstance(url, str) and (is_safe_web_url(url) or is_zotero_url(url))


_DRIVE_PATH_RE = re.compile(r"^[A-Za-z]:[\\/]")


def local_file_path(target: object) -> str | None:
    """The local path a file link points to (file:///C:/…, file:///home/…, or a
    plain absolute path), or None.

    Only absolute paths on a local disk are accepted. Network paths (UNC
    \\\\server\\share and file://server/… on Windows, //server/share on POSIX) and
    device paths (\\\\?\\…) are refused before anything touches the disk: just
    looking up a network path can offer the user's credentials to that server,
    so a crafted note could otherwise leak them.
    """
    if not isinstance(target, str) or len(target) > MAX_URL_LENGTH:
        return None
    text = target.strip()
    if _CONTROL_CHARS.search(text):
        return None  # before urlsplit, which silently drops tabs and line breaks
    if text[:5].lower() == "file:":
        text = _file_url_path(text)
        if text is None:
            return None
    if not IS_POSIX:
        if not _DRIVE_PATH_RE.match(text) or _CONTROL_CHARS.search(text):
            return None
        path = ntpath.normpath(text)  # a string operation: nothing is looked up
        return path if _DRIVE_PATH_RE.match(path) else None
    if _CONTROL_CHARS.search(text) or not text.startswith("/"):
        return None
    if text.startswith("//"):
        return None  # POSIX network paths may reach out to a server when looked up
    return posixpath.normpath(text)  # a string operation: nothing is looked up


def _file_url_path(text: str) -> str | None:
    """The path in a file: URL, not yet checked; None for a server's or one with a query."""
    parts = urlsplit(text)
    if parts.query or parts.fragment:
        return None
    if re.fullmatch(r"[A-Za-z]:", parts.netloc):  # file://C:/… (two slashes)
        return parts.netloc + unquote(parts.path)
    if parts.netloc.lower() in ("", "localhost"):
        text = unquote(parts.path)
        if re.match(r"^/[A-Za-z]:", text):
            text = text[1:]
        return text
    return None  # file://server/share: never looked up


def file_url(path: str) -> str:
    """The file:/// URL of a local path, e.g. file:///C:/My%20Files/report.pdf
    or file:///home/me/My%20Files/report.pdf."""
    if IS_POSIX:
        return "file://" + quote(path, safe="/:")
    return "file:///" + quote(path.replace("\\", "/"), safe="/:")


def normalize_source_url(text: str) -> str | None:
    """A note's source link: a web/mailto URL or a Zotero item link."""
    text = (text or "").strip()
    return text if is_zotero_url(text) else normalize_web_url(text)


def normalize_web_url(text: str) -> str | None:
    """Turn user input such as "example.com/page" into a safe URL, or None."""
    text = (text or "").strip()
    if not text:
        return None
    scheme = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*):(?!\d+(?:/|$))", text)
    if scheme and scheme.group(1).lower() not in WEB_SCHEMES:
        return None  # javascript:, file:, ms-settings: and other non-web schemes
    if "://" not in text and not text.lower().startswith("mailto:"):
        if "@" in text and "/" not in text:
            text = "mailto:" + text
        else:
            text = "https://" + text
    return text if is_safe_web_url(text) else None


def clip_bytes(text: str, max_bytes: int) -> str:
    """*text* cut to *max_bytes* of UTF-8, between two characters."""
    return text.encode("utf-8", "ignore")[:max_bytes].decode("utf-8", "ignore")


def safe_filename(name: str, default: str = "untitled", max_length: int = 80) -> str:
    """A file name that is valid on Windows, Linux and Android and cannot escape its
    directory."""
    name = unicodedata.normalize("NFC", name or "")
    name = _CONTROL_CHARS.sub("", name)
    name = re.sub(r'[<>:"/\\|?*]', "-", name)
    name = re.sub(r"\s+", " ", name).strip().strip(".")
    # Linux and Android count a name's 255 in bytes; 246 leaves room for what is added.
    name = clip_bytes(name[:max_length], 246).rstrip(" .")
    if not name or name.upper().split(".")[0] in _WINDOWS_RESERVED:
        name = default
    return name


_IMAGE_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"BM", "bmp"),
)


def sniff_image_type(data: bytes) -> str | None:
    """File extension for a supported raster image, judged by its content.

    SVG is deliberately unsupported: it is a document format that can carry
    scripts and external references.
    """
    for signature, ext in _IMAGE_SIGNATURES:
        if data.startswith(signature):
            return ext
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def parse_app_url(url: str) -> str | None:
    """Note id from a zettelapp://note/<id> URL; None for anything else."""
    if not isinstance(url, str) or len(url) > 200:
        return None
    try:
        parts = urlsplit(url.strip())
    except ValueError:
        return None
    if parts.scheme.lower() != URL_SCHEME or parts.netloc.lower() != "note":
        return None
    note_id = parts.path.strip("/")
    return note_id if is_valid_note_id(note_id) else None


def app_url(note_id: str) -> str:
    return f"{URL_SCHEME}://note/{note_id}"


# --- archives -------------------------------------------------------------

MAX_ARCHIVE_MEMBERS = 50_000
MAX_ARCHIVE_TOTAL_BYTES = 2 * 1024**3
MAX_ARCHIVE_MEMBER_BYTES = 32 * 1024**2
MAX_ARCHIVE_MANIFEST_BYTES = 300 * 1024**2  # it holds every note of a whole vault
MAX_COMPRESSION_RATIO = 200


def check_zip(zf: zipfile.ZipFile) -> None:
    """Reject archives with unsafe paths or decompression-bomb proportions."""
    members = zf.infolist()
    if len(members) > MAX_ARCHIVE_MEMBERS:
        raise UnsafeInputError(_("The archive contains too many files."))
    total = 0
    for info in members:
        safe_member_path(info.filename)
        if info.flag_bits & 0x1:
            raise UnsafeInputError(_("The archive is password-protected."))
        manifest = info.filename == "manifest.json"
        if info.file_size > (MAX_ARCHIVE_MANIFEST_BYTES if manifest else MAX_ARCHIVE_MEMBER_BYTES):
            raise UnsafeInputError(_("A file in the archive is too large to import."))
        total += info.file_size
        if info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
            raise UnsafeInputError(
                _("Suspicious compression ratio in {filename!r}.").format(filename=info.filename)
            )
    if total > MAX_ARCHIVE_TOTAL_BYTES:
        raise UnsafeInputError(_("The archive is too large to import."))


def safe_member_path(name: str) -> PurePosixPath:
    """Validate a relative archive path (no absolute paths, drives or '..')."""
    if not name or "\x00" in name:
        raise UnsafeInputError(_("Empty or invalid path in archive."))
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise UnsafeInputError(_("Unsafe path in archive: {name!r}").format(name=name))
    if re.match(r"[A-Za-z]:", path.parts[0]):  # a drive; "Re: plan.md" is only a name
        raise UnsafeInputError(_("Unsafe path in archive: {name!r}").format(name=name))
    return path


def resolve_inside(base: Path, relative: str) -> Path:
    """Resolve *relative* against *base*, refusing results outside *base*."""
    base = base.resolve()
    target = (base / relative).resolve()
    if target != base and base not in target.parents:
        raise UnsafeInputError(_("Path escapes its folder: {relative!r}").format(relative=relative))
    return target
