"""Vault as a whole (zettelapp/core/storage.py): the facade over its parts, each tested in
tests/test_vault_*.py (the journal in tests/test_journal.py)."""

from zettelapp.core.storage import Vault


def test_storage_still_offers_what_other_modules_import_from_it():
    """Vault is put together from parts (zettelapp/core/vault/); what other modules import
    from storage.py stays importable from there."""
    from zettelapp.core import storage

    exported = {
        "HISTORY_ALL_DAYS",
        "HISTORY_DAILY_DAYS",
        "MAX_BODY",
        "MAX_TITLE",
        "SCHEMA_VERSION",
        "SESSION_MINUTES",
        "Vault",
        "VaultError",
        "_pack",
        "link_key",
        "split_query",
    }
    assert exported <= set(storage.__all__)
    assert all(hasattr(storage, name) for name in exported)


def test_no_two_parts_of_the_vault_define_the_same_name():
    """Vault inherits its parts: a name defined in two of them would hide one of the two."""
    owners: dict[str, str] = {}
    for cls in Vault.__mro__[:-1]:  # all but object
        for name in vars(cls):
            if not name.startswith("__"):
                assert name not in owners, f"{name} is in {owners[name]} and {cls.__name__}"
                owners[name] = cls.__name__
