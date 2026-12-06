"""The schema and its migrations (zettelapp/core/vault/schema.py)."""

import pytest

from zettelapp.core.models import LinkType
from zettelapp.core.storage import SCHEMA_VERSION, Vault


def _rewind_to_schema_2(folder):
    import sqlite3

    conn = sqlite3.connect(folder / Vault.DB_NAME)
    conn.execute("ALTER TABLE link_types DROP COLUMN line_style")
    conn.execute("ALTER TABLE link_types DROP COLUMN arrow")
    conn.execute("UPDATE meta SET value = '2' WHERE key = 'schema_version'")
    conn.commit()
    conn.close()


def test_upgrade_from_schema_5_adds_start_tips_that_change_nothing(tmp_path):
    import sqlite3

    folder = tmp_path / "v5"
    v = Vault.open(folder)
    v.save_link_type(LinkType("", "Rhymes with", "Rhymes with", "#123456", directed=False))
    v.close()
    conn = sqlite3.connect(folder / Vault.DB_NAME)
    conn.execute("ALTER TABLE link_types DROP COLUMN start_arrow")
    conn.execute("UPDATE meta SET value = '5' WHERE key = 'schema_version'")
    conn.commit()
    conn.close()
    v = Vault.open(folder)
    try:
        types = v.link_type_map()
        assert {t.start_arrow for t in types.values()} == {"none"}
        assert types["rhymes_with"].tip is None  # undirected, still without tips
        assert types["supports"].tip == "triangle" and types["supports"].start_tip is None
        types["supports"].start_arrow = "circle"
        v.save_link_type(types["supports"])
        assert v.link_type_map()["supports"].start_tip == "circle"
    finally:
        v.close()


def test_upgrade_from_schema_2_keeps_how_links_looked(tmp_path):
    folder = tmp_path / "old"
    v = Vault.open(folder)
    v.save_link_type(LinkType("", "Inspired by", "Inspired", "#123456"))
    v.close()
    _rewind_to_schema_2(folder)
    v = Vault.open(folder)
    try:
        from zettelapp.core.storage import SCHEMA_VERSION

        assert v.get_meta("schema_version") == str(SCHEMA_VERSION)
        looks = {t.id: (t.line_style, t.arrow) for t in v.link_types()}
        # Schema 2 took the dash from the type's place in the list and drew open arrows.
        assert looks == {
            "related": ("solid", "open"),
            "supports": ("dashed", "open"),
            "contradicts": ("dotted", "open"),
            "extends": ("dash_dot", "open"),
            "example": ("dash_dot_dot", "open"),
            "part_of": ("solid", "open"),
            "cites": ("dashed", "open"),
            "inspired_by": ("dotted", "open"),
        }
    finally:
        v.close()


def test_failed_upgrade_leaves_the_vault_at_schema_2(tmp_path, monkeypatch):
    import sqlite3

    folder = tmp_path / "old"
    Vault.open(folder).close()
    _rewind_to_schema_2(folder)

    def fail(self, key, value):
        raise sqlite3.OperationalError("disk full")

    connections = []
    connect = sqlite3.connect

    class TrackedConnection(sqlite3.Connection):
        was_closed = False

        def close(self):
            self.was_closed = True
            super().close()

    def tracked_connect(*args, **kwargs):
        connection = connect(*args, factory=TrackedConnection, **kwargs)
        connections.append(connection)
        return connection

    monkeypatch.setattr(sqlite3, "connect", tracked_connect)
    monkeypatch.setattr(Vault, "_set_meta", fail)
    with pytest.raises(sqlite3.OperationalError):
        Vault.open(folder)
    assert connections[-1].was_closed
    monkeypatch.undo()
    conn = sqlite3.connect(folder / Vault.DB_NAME)
    columns = {r[1] for r in conn.execute("PRAGMA table_info(link_types)")}
    version = conn.execute("SELECT value FROM meta WHERE key = 'schema_version'").fetchone()[0]
    conn.close()
    assert version == "2" and not {"line_style", "arrow"} & columns  # all or nothing
    v = Vault.open(folder)  # the next start upgrades it
    assert v.link_type_map()["supports"].line_style == "dashed"
    v.close()


def test_upgrade_from_schema_1_derives_tags_from_text(tmp_path):
    import sqlite3

    folder = tmp_path / "old"
    v = Vault.open(folder)
    note = v.create_note("Old", "An old note about #history.", tags=["kept"])
    v.close()
    conn = sqlite3.connect(folder / Vault.DB_NAME)  # rewind to schema 1: no tags.source
    conn.execute("DELETE FROM tags WHERE source = 'inline'")
    conn.execute("ALTER TABLE tags DROP COLUMN source")
    conn.execute("UPDATE meta SET value = '1' WHERE key = 'schema_version'")
    conn.commit()
    conn.close()
    v = Vault.open(folder)
    try:
        assert v.get_meta("schema_version") == str(SCHEMA_VERSION)
        assert v.get_note(note.id).tags == ["history", "kept"]
        assert v.manual_tags(note.id) == ["kept"]
        assert v.search("tag:history") == [note.id]
    finally:
        v.close()
