"""The start-up update check: one small request, never an error, only plain versions."""

import io
import json
import re
import sys
import urllib.error

import pytest

from zettelapp.core import updates


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _serve(monkeypatch, body: bytes | Exception):
    seen = []

    def fake_urlopen(request, timeout):
        seen.append((request.full_url, request.get_header("User-agent"), timeout))
        if isinstance(body, Exception):
            raise body
        return _Response(body)

    monkeypatch.setattr(updates.urllib.request, "urlopen", fake_urlopen)
    return seen


def test_versions_compare_numerically():
    assert updates.parse_version("1.10.0") == (1, 10)
    assert updates.parse_version("1.2") == updates.parse_version("1.2.0")
    for bad in ("1.0.0-beta", "v1.0", "", "1..2", "<b>1.0</b>", None, 7):
        assert updates.parse_version(bad) is None
    assert updates.is_newer("1.10.0", "1.9.3")
    assert not updates.is_newer("1.0", "1.0.0")
    assert not updates.is_newer("0.9.9", "1.0.0")
    assert not updates.is_newer("nonsense", "1.0.0")


def test_reads_the_version_from_the_website(monkeypatch):
    seen = _serve(monkeypatch, json.dumps({"name": "ZettelApp", "version": "1.4.2"}).encode())
    assert updates.latest_release() == updates.Release("1.4.2")
    url, agent, timeout = seen[0]
    assert url == updates.VERSION_URL and url.startswith("https://")
    assert agent.startswith("ZettelApp/") and timeout <= 10


@pytest.mark.parametrize(
    "body",
    [
        urllib.error.URLError("offline"),
        TimeoutError(),
        OSError("blocked"),
        b"not json",
        b"[]",
        json.dumps({"version": "2.0.0-rc1"}).encode(),
        json.dumps({"version": 2}).encode(),
        json.dumps({"version": "9.9.9", "pad": "x" * updates.MAX_RESPONSE_BYTES}).encode(),
    ],
)
def test_any_failure_is_silent(monkeypatch, body):
    _serve(monkeypatch, body)
    assert updates.latest_release() is None
    assert updates.available_update() is None


def test_only_a_newer_version_is_an_update(monkeypatch):
    monkeypatch.setattr(updates, "latest_release", lambda key: updates.Release("999.0.0"))
    assert updates.available_update() == updates.Release("999.0.0")
    monkeypatch.setattr(updates, "latest_release", lambda key: updates.Release(updates.__version__))
    assert updates.available_update() is None


def _two_versions(monkeypatch, **listed):
    body = {"name": "ZettelApp", "version": "9.1.0", "summary": {"en": "Faster."}, **listed}
    _serve(monkeypatch, json.dumps(body).encode())


def test_windows_announces_the_microsoft_stores_version(monkeypatch):
    """Under "windows" the website lists the version the Microsoft Store offers, which it has
    hours to days after the release: Windows copies announce that one."""
    _two_versions(monkeypatch, windows="9.0.0")
    assert updates.latest_release("windows") == updates.Release("9.0.0")  # no sentence
    assert updates.latest_release() == updates.Release("9.1.0", "Faster.")  # Linux: as before
    assert updates.available_update("windows") == updates.Release("9.0.0")
    _two_versions(monkeypatch, windows="9.1.0")  # the Store has caught up
    assert updates.latest_release("windows") == updates.Release("9.1.0", "Faster.")
    _two_versions(monkeypatch, windows="9.1")  # the same version, however it is written
    assert updates.latest_release("windows") == updates.Release("9.1", "Faster.")
    _two_versions(monkeypatch, windows=updates.__version__)  # nothing newer in the Store yet
    assert updates.available_update("windows") is None
    assert updates.available_update() == updates.Release("9.1.0", "Faster.")


@pytest.mark.parametrize("windows", [None, 9, "9.1.0-rc1", "", ["9.1.0"], {"en": "9.1.0"}])
def test_no_store_version_no_notice_on_windows(monkeypatch, windows):
    """Left out when neither the Store nor the deployed website could be read, or invalid."""
    _two_versions(monkeypatch, **({} if windows is None else {"windows": windows}))
    assert updates.latest_release("windows") is None
    assert updates.available_update("windows") is None
    assert updates.available_update() == updates.Release("9.1.0", "Faster.")


def test_each_platform_names_the_version_it_offers():
    from zettelapp import platforms
    from zettelapp.platforms.android import Android
    from zettelapp.platforms.linux import Linux
    from zettelapp.platforms.windows import Windows

    assert Windows().release_key() == "windows"  # the Microsoft Store's
    assert Linux().release_key() == "version"  # its packages are out with the release
    assert Android().release_key() == platforms.Platform().release_key() == "version"


@pytest.mark.parametrize(
    "summary, shown",
    [
        ({"en": "Faster.", "de": "Schneller."}, "Schneller."),
        ({"en": "Faster."}, "Faster."),  # no sentence in this language
        ("Faster.", "Faster."),
        ("two\nlines\x00 and\ttabs", "two lines and tabs"),
        ("x" * 500, "x" * 199 + "…"),
        ({"de": 5}, ""),
        (["Faster."], ""),
        (None, ""),
    ],
)
def test_the_sentence_on_what_changed(monkeypatch, summary, shown):
    from zettelapp import i18n

    monkeypatch.setattr(i18n, "language", lambda: "de")
    body = {"name": "ZettelApp", "version": "9.0.0", "summary": summary}
    _serve(monkeypatch, json.dumps(body).encode())
    assert updates.latest_release() == updates.Release("9.0.0", shown)


def test_every_release_says_what_changed_in_every_language():
    from pathlib import Path

    from zettelapp import i18n

    path = Path(__file__).parents[1] / "tools" / "site_content" / "release_summary.json"
    summaries = json.loads(path.read_text(encoding="utf-8"))
    for by_language in summaries.values():
        assert set(by_language) == set(i18n.LANGUAGES)
        assert all(
            0 < len(s) <= updates.MAX_SUMMARY and "\n" not in s for s in by_language.values()
        )
    # from 1.6.1 on, a release without its sentence fails here
    assert updates.__version__ == "1.6.0" or updates.__version__ in summaries


def test_the_changelog_and_the_linux_package_name_this_version():
    from pathlib import Path

    root = Path(__file__).parents[1]
    metainfo = root / "packaging" / "io.github.dutrairs.zettelapp.metainfo.xml"
    for path, newest in (
        (root / "CHANGELOG.md", r"^## \[(\d[^\]]*)\] - (\S+)$"),
        (metainfo, r'<release version="([^"]+)" date="([^"]+)">'),
    ):
        found = re.findall(newest, path.read_text(encoding="utf-8"), re.M)
        assert found[0][0] == updates.__version__, path.name
        assert found == sorted(found, key=lambda release: release[1], reverse=True)


def test_every_windows_copy_is_sent_to_the_microsoft_store(tmp_path, monkeypatch):
    from zettelapp import MS_STORE_URL, platforms
    from zettelapp.platforms.windows import Windows
    from zettelapp.ui import update_notice

    monkeypatch.setattr(platforms, "_current", Windows())
    monkeypatch.setattr(sys, "executable", str(tmp_path / "ZettelApp.exe"))
    assert update_notice.download_url("1.4.0") == MS_STORE_URL  # the portable folder
    (tmp_path / "unins000.exe").touch()
    assert update_notice.download_url("1.4.0") == MS_STORE_URL  # installed by Setup.exe
    assert update_notice.download_url() == MS_STORE_URL  # Help > Check for Updates


def test_the_notice_offers_the_linux_package_in_use(tmp_path, monkeypatch):
    from zettelapp import HOMEPAGE_URL, SNAP_STORE_URL, platforms
    from zettelapp.platforms import linux
    from zettelapp.ui import update_notice

    monkeypatch.setattr(platforms, "_current", linux.Linux())
    release = "https://github.com/DutraIRS/ZettelApp/releases/download/v1.4.0/"
    monkeypatch.delenv("FLATPAK_ID", raising=False)
    monkeypatch.delenv("SNAP", raising=False)
    assert update_notice.download_url("1.4.0") == HOMEPAGE_URL  # run from source
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(linux, "DEB_INSTALL_DIR", tmp_path / "usr" / "lib" / "ZettelApp")
    monkeypatch.setattr(
        sys, "executable", str(tmp_path / "usr" / "lib" / "ZettelApp" / "zettelapp")
    )
    assert update_notice.download_url("1.4.0") == release + "ZettelApp-Linux-amd64.deb"
    assert update_notice.download_url("1.4.0-rc1").endswith("/v1.4.0-rc1/ZettelApp-Linux-amd64.deb")
    assert update_notice.download_url() == HOMEPAGE_URL  # no file to fetch unasked
    monkeypatch.setattr(sys, "executable", str(tmp_path / "My apps" / "zettelapp"))
    assert update_notice.download_url("1.4.0") == release + "ZettelApp-Linux-x86_64.tar.gz"
    monkeypatch.setenv("FLATPAK_ID", "io.github.dutrairs.zettelapp")  # the store updates it
    assert update_notice.download_url("1.4.0") == "appstream://io.github.dutrairs.zettelapp"
    monkeypatch.delenv("FLATPAK_ID")
    monkeypatch.setenv("SNAP", "/snap/zettelapp/1")
    assert update_notice.download_url("1.4.0") == SNAP_STORE_URL
