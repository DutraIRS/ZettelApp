"""The version of ZettelApp the Microsoft Store offers, for the website's version.json.

On Windows, every copy's update notice sends people to the Microsoft Store (Windows.download_url),
which offers a new version only once Microsoft has certified it: hours to three business days
after the release. So the website workflow asks the Store which version it offers, and
version.json lists it under "windows", which the Windows copies announce (core.updates).

The Store's display catalogue answers without credentials, but it isn't a documented API: a
failure of any kind, of the network or of the answer's shape, is None and never stops a build.
Only the build asks the Store; installed copies still read version.json and nothing else.

Standard library only, so the workflow's hourly check runs it without installing anything:

    python tools/microsoft_store.py            print the Store's version (nothing if unknown)
    python tools/microsoft_store.py --changed  print changed=true or changed=false, whether it
                                               differs from the website's "windows", and
                                               settled=true or settled=false, whether the Store
                                               offers the version the website announces
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from collections.abc import Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG_URL = (
    "https://displaycatalog.mp.microsoft.com/v7.0/products"
    "?bigIds={product}&market=US&languages=en-us"
)
TIMEOUT_SECONDS = 20.0
MAX_RESPONSE_BYTES = 4 * 1024 * 1024
# The package's identity (packaging/build-msix.ps1), then its version: the app's and a fourth
# number, which the Store wants to be 0. The app reads up to four digits a number (core.updates).
_PACKAGE_RE = re.compile(r"^DutraIRS\.ZettelApp_(\d{1,4}(?:\.\d{1,4}){3})_")
_VERSION_RE = re.compile(r"^\d{1,4}(?:\.\d{1,4}){1,3}$")


def app_constant(name: str) -> str:
    """A string constant of zettelapp/__init__.py, read rather than imported: importing the
    app would set up its profile, and the hourly check has none of its dependencies."""
    text = (ROOT / "zettelapp" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(rf'^{name}\s*=\s*"([^"]+)"', text, re.M)
    if not match:
        raise SystemExit(f"No {name} in zettelapp/__init__.py")
    return match.group(1)


def product_id() -> str:
    """The app's Store ID, 9PB0HCDXF63D: the end of MS_STORE_URL."""
    return app_constant("MS_STORE_URL").rstrip("/").rsplit("/", 1)[-1]


def website_version_url() -> str:
    """The version.json installed copies read."""
    return app_constant("HOMEPAGE_URL") + "version.json"


def _get(value: object, key: str | int) -> object:
    """value[key], or None where the answer isn't shaped for it."""
    try:
        return value[key]
    except (LookupError, TypeError):
        return None


def _each(value: object) -> list:
    return value if isinstance(value, list) else []


def package_names(answer: object) -> Iterator[str]:
    """Every Products[0].DisplaySkuAvailabilities[].Sku.Properties.Packages[].PackageFullName
    in a catalogue answer, skipping whatever has another shape."""
    product = _get(_get(answer, "Products"), 0)
    for availability in _each(_get(product, "DisplaySkuAvailabilities")):
        properties = _get(_get(availability, "Sku"), "Properties")
        for package in _each(_get(properties, "Packages")):
            name = _get(package, "PackageFullName")
            if isinstance(name, str):
                yield name


def catalog_version(answer: object) -> str | None:
    """The newest ZettelApp package in a catalogue answer, numbered as the app is: "1.6.2" for
    DutraIRS.ZettelApp_1.6.2.0_x64__2s62darmcm4g8. None when the answer lists none."""
    found = []
    for name in package_names(answer):
        match = _PACKAGE_RE.match(name)
        if match:
            found.append(tuple(int(part) for part in match.group(1).split(".")))
    if not found:
        return None
    newest = max(found)
    return ".".join(str(part) for part in (newest[:3] if newest[3] == 0 else newest))


def fetch_json(url: str, timeout: float = TIMEOUT_SECONDS) -> object | None:
    """The JSON at *url*, or None (reported on stderr) if it can't be read."""
    request = urllib.request.Request(
        url, headers={"User-Agent": "ZettelApp-website-build", "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_RESPONSE_BYTES + 1)
        if len(data) > MAX_RESPONSE_BYTES:
            raise ValueError("answer too long")
        return json.loads(data.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001 - offline, blocked, malformed: never an error
        print(f"Couldn't read {url}: {exc.__class__.__name__}", file=sys.stderr)
        return None


def store_version() -> str | None:
    """The version the Microsoft Store offers now, or None if it can't be read."""
    answer = fetch_json(CATALOG_URL.format(product=product_id()))
    version = catalog_version(answer)
    if answer is not None and version is None:
        print("The Microsoft Store's answer lists no ZettelApp package", file=sys.stderr)
    return version


def listed_version(answer: object, key: str) -> str | None:
    """The version a version.json lists under *key*, or None if it lists none there."""
    version = _get(answer, key)
    return version if isinstance(version, str) and _VERSION_RE.match(version) else None


def website_version() -> str | None:
    """The "windows" version the website lists now, or None if it can't be read."""
    return listed_version(fetch_json(website_version_url()), "windows")


def windows_version() -> str | None:
    """version.json's "windows": the Store's version; the website's, when the Store can't be
    read; None, to leave it out, when neither can."""
    return store_version() or website_version()


def main(argv: list[str]) -> int:
    store = store_version()
    if "--changed" not in argv:
        print(store or "")
        return 0
    listing = fetch_json(website_version_url())
    website = listed_version(listing, "windows")
    released = listed_version(listing, "version")
    print(
        f"Microsoft Store: {store or 'unknown'}; website: {website or 'none'} for Windows, "
        f"{released or 'none'} released",
        file=sys.stderr,
    )
    # A Store that can't be read changes nothing: the build would keep the website's anyway.
    print(f"changed={'true' if store is not None and store != website else 'false'}")
    # The Store offers the release the website announces, and the website says so: nothing is
    # left to wait for, and the hourly check stops until the next release.
    settled = store is not None and store == website == released
    print(f"settled={'true' if settled else 'false'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
