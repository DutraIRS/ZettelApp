"""An import brings the search index and the [[Title]] links up to date once, at the end."""

from zettelapp.core.importer import import_path


def test_imported_notes_are_searchable_and_linked(vault, tmp_path):
    waiting = vault.create_note("Waiting", "See [[Apples]] and [[pears|those]].")
    assert vault.links_from(waiting.id) == []
    folder = tmp_path / "fruit"
    folder.mkdir()
    (folder / "Apples.md").write_text("Crisp, next to [[Pears]].", encoding="utf-8")
    (folder / "Pears.md").write_text("Juicy #orchard", encoding="utf-8")
    import_path(vault, folder)

    ids = {n.title: n.id for n in vault.all_notes()}
    assert {link.dst for link in vault.links_from(waiting.id)} == {ids["Apples"], ids["Pears"]}
    assert [link.dst for link in vault.links_from(ids["Apples"])] == [ids["Pears"]]
    assert vault.search("crisp") == [ids["Apples"]]
    assert vault.search("orchard") == [ids["Pears"]]
    assert vault.conn.execute("SELECT count(*) FROM notes_fts").fetchone()[0] == 3


def test_a_failed_import_leaves_nothing_behind(vault, tmp_path, monkeypatch):
    from zettelapp.core import importer

    def half_way(vault, path, anki=None):
        vault.create_note("Half", "[[Way]]")
        raise ValueError("broken")

    monkeypatch.setattr(importer, "_import_path", half_way)
    try:
        import_path(vault, tmp_path / "x.md")
    except ValueError:
        pass
    assert vault.all_notes() == [] and vault.search("half") == []
    vault.create_note("After", "writes are indexed as usual again")
    assert len(vault.search("usual")) == 1
