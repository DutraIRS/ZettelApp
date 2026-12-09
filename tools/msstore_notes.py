"""Fill a Microsoft Store submission's "What's new" with the release's summary.

The release workflow runs it between `msstore publish --noCommit` and `msstore submission
publish`, on the JSON `msstore submission get` prints:

    python tools/msstore_notes.py submission.json website/version.json v1.6.2 updated.json

Each Store listing gets the version.json summary in its language (en-us falls back to en, and a
language without one to English), followed by a link to the GitHub release.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RELEASES = "https://github.com/DutraIRS/ZettelApp/releases/tag/"


def summary_for(language: str, summaries: dict[str, str]) -> str:
    """The summary for a Store language code such as en-us or pt-br."""
    by_code = {code.lower().replace("_", "-"): text for code, text in summaries.items()}
    language = language.lower()
    return by_code.get(language) or by_code.get(language.split("-")[0]) or by_code["en"]


def _key(mapping: dict, name: str, upper: bool) -> str:
    """*mapping*'s key for *name* in any casing; else *name* cased as its neighbours are.
    `msstore submission get` writes "Listings" and "ReleaseNotes"; the API itself writes
    "listings" and "releaseNotes"; `msstore submission update` reads either."""
    found = next((key for key in mapping if key.lower() == name.lower()), None)
    return found or (name[0].upper() + name[1:] if upper else name)


def with_release_notes(submission: dict, summaries: dict[str, str], tag: str) -> dict:
    """The submission with every listing's release notes set. A submission without listings
    is an error, rather than a release that keeps the last version's notes unnoticed: the
    message names the keys found, never their values (the workflow's log is public)."""
    listings_key = _key(submission, "listings", upper=False)
    listings = submission.get(listings_key)
    if not isinstance(listings, dict) or not listings:
        keys = ", ".join(sorted(submission))
        raise SystemExit(f"No listings in the submission; its keys: {keys}")
    upper = listings_key[0].isupper()
    for language, listing in listings.items():
        base = listing.setdefault(_key(listing, "baseListing", upper), {})
        notes = f"{summary_for(language, summaries)}\n\n{RELEASES}{tag}"
        base[_key(base, "releaseNotes", upper)] = notes
    return submission


def main(argv: list[str]) -> None:
    submission_path, version_path, tag, output_path = argv
    submission = json.loads(Path(submission_path).read_text(encoding="utf-8-sig"))
    summaries = json.loads(Path(version_path).read_text(encoding="utf-8"))["summary"]
    updated = with_release_notes(submission, summaries, tag)
    Path(output_path).write_text(json.dumps(updated, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
