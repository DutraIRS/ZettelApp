"""The Microsoft Store release notes the release workflow writes."""

import json

from tools import msstore_notes as tool

SUMMARIES = {"en": "Fixes sync.", "pt_BR": "Corrige a sincronização.", "zh_CN": "修复同步。"}


def test_each_listing_gets_its_languages_summary():
    assert tool.summary_for("pt-br", SUMMARIES) == "Corrige a sincronização."
    assert tool.summary_for("zh-CN", SUMMARIES) == "修复同步。"
    assert tool.summary_for("en-us", SUMMARIES) == "Fixes sync."


def test_a_language_without_a_summary_gets_the_english_one():
    assert tool.summary_for("nl-nl", SUMMARIES) == "Fixes sync."


def test_the_notes_end_with_the_release_link_and_keep_the_rest(tmp_path):
    submission = {
        "applicationCategory": "Productivity",
        "listings": {
            "en-us": {"baseListing": {"title": "ZettelApp", "releaseNotes": "old"}},
            "pt-br": {"baseListing": {"title": "ZettelApp"}},
        },
    }
    paths = [tmp_path / name for name in ("submission.json", "version.json", "updated.json")]
    paths[0].write_text(json.dumps(submission), encoding="utf-8-sig")
    paths[1].write_text(json.dumps({"version": "1.6.2", "summary": SUMMARIES}), encoding="utf-8")
    tool.main([str(paths[0]), str(paths[1]), "v1.6.2", str(paths[2])])
    updated = json.loads(paths[2].read_text(encoding="utf-8"))
    link = "https://github.com/DutraIRS/ZettelApp/releases/tag/v1.6.2"
    assert updated["listings"]["en-us"]["baseListing"] == {
        "title": "ZettelApp",
        "releaseNotes": f"Fixes sync.\n\n{link}",
    }
    assert updated["listings"]["pt-br"]["baseListing"]["releaseNotes"].startswith("Corrige")
    assert updated["applicationCategory"] == "Productivity"
