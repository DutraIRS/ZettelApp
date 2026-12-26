"""The site build's question to the Microsoft Store: which version it offers. No test here
reaches the network: the catalogue's answers are fixtures and the fetch is stubbed."""

import io
import json
import urllib.error

import pytest

from tools import microsoft_store

PACKAGE = "DutraIRS.ZettelApp_{}_x64__2s62darmcm4g8"


def _catalog(*names: str) -> dict:
    """A display catalogue answer, trimmed to what is read, with one SKU per package name."""
    skus = [
        {"Sku": {"SkuId": f"{i:04}", "Properties": {"Packages": [{"PackageFullName": name}]}}}
        for i, name in enumerate(names, start=10)
    ]
    return {"Products": [{"ProductId": "9PB0HCDXF63D", "DisplaySkuAvailabilities": skus}]}


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def _serve(monkeypatch, answers: dict[str, object]):
    """Answer each URL with its JSON, bytes or exception; record what was asked."""
    seen = []

    def fake_urlopen(request, timeout):
        seen.append((request.full_url, request.get_header("User-agent"), timeout))
        answer = answers[request.full_url]
        if isinstance(answer, Exception):
            raise answer
        return _Response(answer if isinstance(answer, bytes) else json.dumps(answer).encode())

    monkeypatch.setattr(microsoft_store.urllib.request, "urlopen", fake_urlopen)
    return seen


STORE = microsoft_store.CATALOG_URL.format(product="9PB0HCDXF63D")
WEBSITE = "https://dutrairs.github.io/ZettelApp/version.json"


def test_the_store_id_and_the_website_come_from_the_app():
    from zettelapp import HOMEPAGE_URL, MS_STORE_URL

    assert microsoft_store.product_id() == "9PB0HCDXF63D"
    assert MS_STORE_URL.endswith("/" + microsoft_store.product_id())
    assert microsoft_store.website_version_url() == HOMEPAGE_URL + "version.json" == WEBSITE


def test_the_newest_zettelapp_package_numbered_as_the_app_is():
    assert microsoft_store.catalog_version(_catalog(PACKAGE.format("1.6.2.0"))) == "1.6.2"
    assert microsoft_store.catalog_version(_catalog(PACKAGE.format("1.7.0.0"))) == "1.7.0"
    two = _catalog(PACKAGE.format("1.6.2.0"), PACKAGE.format("1.10.0.0"))  # numerically
    assert microsoft_store.catalog_version(two) == "1.10.0"
    assert microsoft_store.catalog_version(_catalog(PACKAGE.format("2.0.0.3"))) == "2.0.0.3"
    # Several packages in one SKU, and other apps' packages, which don't count.
    answer = _catalog(PACKAGE.format("1.6.1.0"))
    packages = answer["Products"][0]["DisplaySkuAvailabilities"][0]["Sku"]["Properties"]
    packages["Packages"] += [
        {"PackageFullName": PACKAGE.format("1.6.2.0")},
        {"PackageFullName": "Microsoft.VCLibs.140.00_14.0.33519.0_x64__8wekyb3d8bbwe"},
        {"PackageFullName": "DutraIRS.ZettelAppBeta_9.0.0.0_x64__2s62darmcm4g8"},
    ]
    assert microsoft_store.catalog_version(answer) == "1.6.2"


@pytest.mark.parametrize(
    "answer",
    [
        None,
        [],
        "DutraIRS.ZettelApp_1.6.2.0_x64__2s62darmcm4g8",
        {},
        {"Products": []},
        {"Products": {"0": {}}},
        {"Products": [{"DisplaySkuAvailabilities": None}]},
        {"Products": [{"DisplaySkuAvailabilities": [{"Sku": None}]}]},
        {"Products": [{"DisplaySkuAvailabilities": [{"Sku": {"Properties": []}}]}]},
        _catalog(),
        _catalog("Microsoft.VCLibs.140.00_14.0.33519.0_x64__8wekyb3d8bbwe"),
        _catalog(PACKAGE.format("1.6.2")),  # three numbers: not an MSIX version
        _catalog(PACKAGE.format("1.6.2.0-beta")),
        _catalog(PACKAGE.format("1.6.10000.0")),  # more than the app reads
    ],
)
def test_an_answer_of_another_shape_has_no_version(answer):
    assert microsoft_store.catalog_version(answer) is None


def test_a_malformed_entry_doesnt_hide_the_others():
    answer = _catalog(PACKAGE.format("1.6.2.0"))
    answer["Products"][0]["DisplaySkuAvailabilities"] += [None, {"Sku": 5}, "x"]
    packages = answer["Products"][0]["DisplaySkuAvailabilities"][0]["Sku"]["Properties"]
    packages["Packages"] += [None, {"PackageFullName": 7}, {}]
    assert microsoft_store.catalog_version(answer) == "1.6.2"


def test_reads_the_store_without_credentials(monkeypatch):
    seen = _serve(monkeypatch, {STORE: _catalog(PACKAGE.format("1.6.2.0"))})
    assert microsoft_store.store_version() == "1.6.2"
    ((url, agent, timeout),) = seen
    assert (
        url.startswith("https://displaycatalog.mp.microsoft.com/") and "bigIds=9PB0HCDXF63D" in url
    )
    assert agent == "ZettelApp-website-build" and timeout <= 30


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.URLError("offline"),
        urllib.error.HTTPError(STORE, 503, "Service Unavailable", {}, None),
        TimeoutError(),
        b"<html>not json</html>",
        b"\xff\xfe",
        b" " * (microsoft_store.MAX_RESPONSE_BYTES + 1),
        {"Products": []},
    ],
)
def test_a_store_that_cant_be_read_is_none(monkeypatch, capsys, failure):
    _serve(monkeypatch, {STORE: failure})
    assert microsoft_store.store_version() is None
    assert capsys.readouterr().err  # said in the workflow's log, but never an error


def test_the_website_keeps_its_version_when_the_store_cant_be_read(monkeypatch):
    _serve(
        monkeypatch, {STORE: OSError("blocked"), WEBSITE: {"version": "1.7.0", "windows": "1.6.2"}}
    )
    assert microsoft_store.windows_version() == "1.6.2"
    seen = _serve(monkeypatch, {STORE: _catalog(PACKAGE.format("1.7.0.0")), WEBSITE: OSError()})
    assert microsoft_store.windows_version() == "1.7.0"
    assert [url for url, *_ in seen] == [STORE]  # the website isn't asked


@pytest.mark.parametrize(
    "website",
    [
        urllib.error.URLError("offline"),
        b"not json",
        {"version": "1.7.0"},  # deployed before "windows" existed
        {"version": "1.7.0", "windows": 1.6},
        {"version": "1.7.0", "windows": "<b>1.6.2</b>"},
        ["1.6.2"],
    ],
)
def test_without_the_store_or_the_website_there_is_no_windows_version(monkeypatch, website):
    _serve(monkeypatch, {STORE: urllib.error.URLError("offline"), WEBSITE: website})
    assert microsoft_store.website_version() is None
    assert microsoft_store.windows_version() is None


@pytest.mark.parametrize(
    "store, website, changed, settled",
    [
        # certified: the website is told, and the check goes on until the website has it
        (
            _catalog(PACKAGE.format("1.7.0.0")),
            {"version": "1.7.0", "windows": "1.6.2"},
            "true",
            "false",
        ),
        (
            _catalog(PACKAGE.format("1.7.0.0")),
            {"version": "1.7.0", "windows": "1.7.0"},
            "false",
            "true",
        ),
        (_catalog(PACKAGE.format("1.7.0.0")), {"version": "1.7.0"}, "true", "false"),
        (_catalog(PACKAGE.format("1.7.0.0")), OSError(), "true", "false"),
        (OSError(), {"version": "1.7.0", "windows": "1.6.2"}, "false", "false"),
        (OSError(), {"version": "1.7.0", "windows": "1.7.0"}, "false", "false"),
        ({"Products": []}, {"version": "1.7.0"}, "false", "false"),
        # not certified yet: the Store and the website agree on the version before
        (
            _catalog(PACKAGE.format("1.6.2.0")),
            {"version": "1.7.0", "windows": "1.6.2"},
            "false",
            "false",
        ),
        # a version raised on main but not released changes nothing: the website doesn't list it
        (
            _catalog(PACKAGE.format("1.6.2.0")),
            {"version": "1.6.2", "windows": "1.6.2"},
            "false",
            "true",
        ),
    ],
)
def test_the_hourly_check_says_whether_the_website_is_behind_and_when_to_stop(
    monkeypatch, capsys, store, website, changed, settled
):
    _serve(monkeypatch, {STORE: store, WEBSITE: website})
    assert microsoft_store.main(["--changed"]) == 0
    # for $GITHUB_OUTPUT
    assert capsys.readouterr().out == f"changed={changed}\nsettled={settled}\n"


def test_prints_the_stores_version(monkeypatch, capsys):
    _serve(monkeypatch, {STORE: _catalog(PACKAGE.format("1.6.2.0"))})
    assert microsoft_store.main([]) == 0
    assert capsys.readouterr().out == "1.6.2\n"
    _serve(monkeypatch, {STORE: OSError()})
    assert microsoft_store.main([]) == 0
    assert capsys.readouterr().out == "\n"
