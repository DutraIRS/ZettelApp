"""The website, built with Rational Web: pages, language menu, redirect script and links."""

import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import pytest
from rational.rendering import to_html

from tools import build_site, website


def test_csp_allows_the_language_script_but_nothing_else():
    assert "script-src 'self'" in website.CSP
    assert "'unsafe-inline'" not in website.CSP and "'unsafe-eval'" not in website.CSP


def test_heading_anchors_keep_accents_and_every_script_as_github_does():
    assert (
        build_site.slugify("Sincronização entre dispositivos") == "sincronização-entre-dispositivos"
    )
    assert build_site.slugify("Синхронизация между устройствами") == (
        "синхронизация-между-устройствами"  # й stays й
    )
    assert build_site.slugify("デバイス間の同期") == "デバイス間の同期"  # the voiced marks stay
    assert build_site.slugify("기기 간 동기화") == "기기-간-동기화"  # syllables, not loose jamo
    assert build_site.slugify("Ask your notes (AI)") == "ask-your-notes-ai"


def test_every_anchor_in_the_docs_points_at_a_heading():
    heading = re.compile(r"^#{1,6}\s+(.*?)\s*#*\s*$", re.M)
    link = re.compile(r"\]\(([^)\s]*?)#([^)\s]+)\)")
    broken = []
    for page in sorted(Path("docs").rglob("*.md")):
        for target, anchor in link.findall(page.read_text(encoding="utf-8")):
            dest = page.parent / target if target else page
            if target.startswith("http") or not dest.exists():
                continue
            text = re.sub(r"```.*?```", "", dest.read_text(encoding="utf-8"), flags=re.S)
            if anchor not in {build_site.slugify(h) for h in heading.findall(text)}:
                broken.append(f"{page} -> {target}#{anchor}")
    assert broken == []


def test_language_links_switch_the_same_page_and_fall_back_for_untranslated_pages():
    links = dict(
        (folder, href) for folder, _n, _c, href in website.language_links("", "docs", "faq")
    )
    assert links[""] == "faq.html"
    assert links["fr"] == "../fr/docs/faq.html"

    # mcp-reference.md has no translation: non-English links fall back to that language's
    # docs index.
    links = dict(
        (folder, href)
        for folder, _n, _c, href in website.language_links("", "docs", "mcp-reference")
    )
    assert links["fr"] == "../fr/docs/"

    # From inside a translated page, switching to another translated page stays on the same stem.
    links = dict(
        (folder, href) for folder, _n, _c, href in website.language_links("fr", "docs", "faq")
    )
    assert links[""] == "../../docs/faq.html"
    assert links["de"] == "../../de/docs/faq.html"


def test_language_switch_is_a_dropdown_with_every_language_and_marks_the_current_one():
    markup = to_html(website.language_switch("ar", "home", "Languages"))
    assert markup.startswith('<details class="lang-switch">')
    assert markup.count("<li>") == len(website.LANGS) + 1  # every language plus English
    assert 'href="../ar/" lang="ar" hreflang="ar" aria-current="true"' in markup


def test_lang_script_detects_browser_language_and_redirects_once(tmp_path, monkeypatch):
    monkeypatch.setattr(build_site, "ROOT", tmp_path)
    (tmp_path / "website" / "assets").mkdir(parents=True)
    target = build_site.write_lang_script()
    script = target.read_text(encoding="utf-8")
    assert "zettelapp-lang" in script
    for folder in website.LANGS:
        assert f'"{folder}"' in script
    # Every translated page stem is embedded so untranslated pages can fall back sensibly.
    for stem in website.TRANSLATED:
        assert f'"{stem}"' in script


def _first_visit(script: str, path: str, browser_languages: list[str]) -> list[str]:
    """The addresses lang.js sends a first-time visitor of *path* to (run with Node.js)."""
    harness = (
        "var calls = [];\n"
        # Node 21+ has a read-only navigator of its own (with the machine's languages).
        "Object.defineProperty(globalThis, 'navigator', { configurable: true, value:"
        f" {{ languages: {json.dumps(browser_languages)} }} }});\n"
        "globalThis.localStorage = { data: {}, getItem(k) { return k in this.data ? "
        "this.data[k] : null; },"
        " setItem(k, v) { this.data[k] = String(v); } };\n"
        f"globalThis.location = {{ pathname: {json.dumps(path)}, search: '', hash: '',"
        " replace(u) { calls.push(u); } };\n" + script + "\nconsole.log(JSON.stringify(calls));\n"
    )
    done = subprocess.run(
        ["node", "-"], input=harness, capture_output=True, text=True, timeout=30, check=True
    )
    return json.loads(done.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js to run the script")
def test_lang_script_sends_a_first_visit_to_the_same_page_in_the_browser_language(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(build_site, "ROOT", tmp_path)
    (tmp_path / "website" / "assets").mkdir(parents=True)
    script = build_site.write_lang_script().read_text(encoding="utf-8")
    site = "/ZettelApp"
    assert _first_visit(script, f"{site}/docs/faq.html", ["pt-BR", "en"]) == [
        f"{site}/pt-br/docs/faq.html"
    ]
    assert _first_visit(script, f"{site}/docs/mcp-reference.html", ["de"]) == [f"{site}/de/docs/"]
    assert _first_visit(script, f"{site}/", ["ja"]) == [f"{site}/ja/"]
    assert _first_visit(script, f"{site}/fr/docs/zotero.html", ["en-US"]) == [
        f"{site}/docs/zotero.html"
    ]
    assert _first_visit(script, f"{site}/docs/faq.html", ["en-GB"]) == []  # already English
    # A path starting with two slashes must not turn into a redirect to another site.
    hostile = _first_visit(script, "//evil.example/docs/faq.html", ["de"])
    assert hostile and not any(url.startswith("//") for url in hostile)


def test_build_writes_every_page_with_no_broken_local_links():
    written = build_site.build()
    assert written, "build() should write at least the English pages"
    assert (build_site.ROOT / "website" / "assets" / "lang.js").exists()

    site_dir = build_site.ROOT / "website"
    html_files = list(site_dir.rglob("*.html"))
    expected_docs = len(website.PAGES) + len(website.LANGS) * len(website.TRANSLATED)
    expected_landing = 1 + len(website.LANGS)
    assert len(html_files) == expected_docs + expected_landing
    for html_file in html_files:
        text = html_file.read_text(encoding="utf-8")
        for m in re.finditer(r'(?:href|src)="([^"]*)"', text):
            href = m.group(1)
            if not href or href.startswith("#"):
                continue
            parsed = urlparse(href)
            if parsed.scheme or href.startswith("mailto:"):
                continue
            if not parsed.path:
                continue
            target = (html_file.parent / parsed.path).resolve()
            if target.is_dir():
                target = target / "index.html"
            assert target.exists(), f"{html_file.relative_to(site_dir)} -> {href}"


def test_every_landing_page_has_the_csp_both_language_widgets_and_no_rational_extras():
    for folder in ["", *website.LANGS]:
        path = (
            Path(build_site.ROOT) / "website" / folder / "index.html"
            if folder
            else (Path(build_site.ROOT) / "website" / "index.html")
        )
        text = path.read_text(encoding="utf-8")
        assert "script-src 'self'" in text
        assert "assets/lang.js" in text
        assert '<details class="lang-switch">' in text and 'class="nav lang-row"' in text
        assert "Proudly developed with" in text
        # Static and self-styled: no theme stylesheet, inline style, runtime or 404 page.
        assert "_rational" not in text and "<style" not in text and "data-rw" not in text


def _downloads_shown(user_agent: str, platform: str = "", play: bool = False) -> list[str]:
    """Which download buttons download.js leaves visible, in order (run with Node.js)."""
    script = (build_site.ROOT / "website" / "assets" / "download.js").read_text(encoding="utf-8")
    harness = (
        "function el(name, attrs) { return { name: name, hidden: !!attrs.hidden,"
        " className: attrs.cls || '', pkg: attrs.pkg, children: attrs.children || [],"
        ' querySelector(s) { var p = s.match(/data-pkg="([a-z]+)"/)[1];'
        " return this.children.find(function (c) { return c.pkg === p; }); },"
        " insertBefore(a, b) { this.children.splice(this.children.indexOf(a), 1);"
        " this.children.splice(this.children.indexOf(b), 0, a); } }; }\n"
        "var win = el('windows', { children: [el('setup', {cls: 'button primary'})] });\n"
        "var lin = el('linux', { hidden: true, children: [el('deb', {cls: 'button "
        "primary', pkg: 'deb'}),"
        " el('tar', {cls: 'button secondary', pkg: 'tar'}), el('exe', {cls: 'button "
        "secondary'})] });\n"
        "var and = el('android', { hidden: true, children: [el('play', {cls: 'button "
        "primary'})] });\n"
        f"var listed = {json.dumps(play)};\n"
        "Object.defineProperty(globalThis, 'navigator', { configurable: true, value:"
        f" {{ userAgent: {json.dumps(user_agent)}, platform: {json.dumps(platform)} }} }});\n"
        "globalThis.document = { querySelectorAll(s) { if (s.indexOf('android') >= 0) "
        "return listed ? [and] : [];"
        " return s.indexOf('windows') >= 0 ? [win] : [lin]; } };\n"
        + script
        + "\nvar out = [and, win, lin].filter(function (b) { return !b.hidden; })[0];\n"
        "console.log(JSON.stringify(out.children.map(function (c) {"
        " return c.name + (c.className.indexOf('primary') >= 0 ? '*' : ''); })));\n"
    )
    done = subprocess.run(
        ["node", "-"], input=harness, capture_output=True, text=True, timeout=30, check=True
    )
    return json.loads(done.stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js to run the script")
def test_download_buttons_follow_the_visitors_system():
    windows = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Firefox/140.0"
    ubuntu = "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
    fedora = "Mozilla/5.0 (X11; Fedora; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
    android = "Mozilla/5.0 (Linux; Android 15; Pixel 9) Chrome/140.0 Mobile Safari/537.36"
    arm = "Mozilla/5.0 (X11; Linux aarch64; rv:140.0) Gecko/20100101 Firefox/140.0"
    assert _downloads_shown(windows, "Win32") == ["setup*"]
    assert _downloads_shown(ubuntu, "Linux x86_64") == ["deb*", "tar", "exe"]
    assert _downloads_shown(fedora, "Linux x86_64") == ["tar*", "deb", "exe"]
    assert _downloads_shown(android, "Linux armv8l") == ["setup*"]  # a build without Google Play
    assert _downloads_shown(android, "Linux armv8l", play=True) == ["play*"]
    assert _downloads_shown(windows, "Win32", play=True) == ["setup*"]
    assert _downloads_shown(ubuntu, "Linux x86_64", play=True) == ["deb*", "tar", "exe"]
    assert _downloads_shown(arm, "Linux aarch64") == ["setup*"]  # no ARM build: all releases


def test_landing_pages_link_the_linux_packages_by_their_fixed_names():
    for folder in ["", *website.LANGS]:
        page = build_site.ROOT / "website" / folder / "index.html"
        text = page.read_text(encoding="utf-8")
        assert text.count('data-os="linux" hidden') == 2, page
        assert "releases/latest/download/ZettelApp-Linux-amd64.deb" in text
        assert "releases/latest/download/ZettelApp-Linux-x86_64.tar.gz" in text
        assert "assets/download.js" in text


def test_google_play_buttons_are_in_the_site_only_while_the_app_is_listed():
    for folder in ["", *website.LANGS]:
        source = (website.CONTENT / "landing" / f"{folder or 'en'}.html").read_text(
            encoding="utf-8"
        )
        assert source.count('data-os="android" hidden') == 2, folder
        # The Android visitor's button twice, and one beside each of the four desktop blocks.
        assert source.count("details?id=com.dutrairs.zettelapp") == 6, folder
        listed = website.google_play(source, listed=True)
        assert listed.count('data-os="android" hidden') == 2 and "google-play" not in listed
        unlisted = website.google_play(source, listed=False)
        assert 'data-os="android"' not in unlisted and "play.google.com" not in unlisted
        assert unlisted.count('data-os="linux" hidden') == 2
    for folder in ["", *website.LANGS]:
        page = build_site.ROOT / "website" / folder / "index.html"
        text = page.read_text(encoding="utf-8")
        assert ("play.google.com" in text) == website.GOOGLE_PLAY_LISTED, page
    link = "on [Google\nPlay](https://play.google.com/store/apps/details?id=x)."
    assert website.google_play_links(link, listed=False) == "on Google\nPlay."
    assert website.google_play_links(link, listed=True) == link
    pages = (build_site.ROOT / "website").rglob("*.html")
    linked = any("play.google.com" in page.read_text(encoding="utf-8") for page in pages)
    assert linked == website.GOOGLE_PLAY_LISTED


def _version_json(root: Path) -> dict:
    return json.loads((root / "website" / "version.json").read_text(encoding="utf-8"))


def test_version_json_lists_the_microsoft_stores_version_for_windows(tmp_path, monkeypatch):
    monkeypatch.setattr(build_site, "ROOT", tmp_path)
    monkeypatch.setattr(build_site, "app_version", lambda: "1.6.2")
    (tmp_path / "website").mkdir()
    build_site.write_version_file("1.6.1")
    data = _version_json(tmp_path)
    assert (data["version"], data["windows"]) == ("1.6.2", "1.6.1")
    assert data["summary"]["en"]  # the sentence is about "version"
    build_site.write_version_file()
    assert "windows" not in _version_json(tmp_path)


def test_only_the_website_workflow_asks_the_microsoft_store(tmp_path, monkeypatch):
    """A local build makes no request and writes the committed version.json: the website
    workflow alone passes --microsoft-store."""
    committed = build_site.ROOT / "website" / "version.json"
    version = build_site.app_version()
    monkeypatch.setattr(build_site, "app_version", lambda: version)
    monkeypatch.setattr(build_site, "ROOT", tmp_path)
    monkeypatch.setattr(build_site, "build", lambda: [])
    (tmp_path / "website").mkdir()
    asked = []

    def store(answer):
        return lambda: asked.append(answer) or answer

    monkeypatch.setattr(build_site.microsoft_store, "windows_version", store("1.6.1"))
    assert build_site.main([]) == 0
    assert not asked and "windows" not in _version_json(tmp_path)
    assert _version_json(tmp_path) == json.loads(committed.read_text(encoding="utf-8"))
    assert build_site.main(["--microsoft-store"]) == 0
    assert asked == ["1.6.1"] and _version_json(tmp_path)["windows"] == "1.6.1"
    monkeypatch.setattr(build_site.microsoft_store, "windows_version", store(None))
    assert build_site.main(["--microsoft-store"]) == 0  # neither the Store nor the website
    assert "windows" not in _version_json(tmp_path)
