"""Search (zettelapp/core/vault/search.py)."""


def test_search_with_fts_and_tags(sample, vault):
    assert sample["b"].id in vault.search("forget")
    assert vault.search("tag:cooking") == [sample["d"].id]
    assert sample["d"].id not in vault.search("memory tag:learning")
    assert vault.search('"); DROP TABLE notes; --') == []
    assert vault.count_notes() == 5


def test_rebuilding_the_search_index_restores_it(vault):
    note = vault.create_note("Findable", "needle", tags=["tagged"])
    with vault.transaction():
        vault.conn.execute("DELETE FROM notes_fts")
    assert vault.search("needle") == []
    vault.rebuild_search_index()
    assert vault.search("needle") == vault.search("findable") == vault.search("tagged") == [note.id]


def test_search_finds_words_inside_chinese_japanese_and_korean_text(vault):
    chinese = vault.create_note("知识管理系统", "笔记")
    japanese = vault.create_note("メモ", "知識を整理するノート")
    korean = vault.create_note("연결된 노트를 작성", "내용")
    assert vault.search("管理") == [chinese.id]
    assert vault.search("整理") == [japanese.id]
    assert vault.search("노트") == [korean.id]
    tagged = vault.create_note("Tagged only", "text", tags=["数学"])
    assert vault.search("数学") == [tagged.id]
