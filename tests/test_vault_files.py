"""Images and backups (zettelapp/core/vault/files.py)."""

import pytest

from tests.conftest import tiny_png
from zettelapp.core.security import UnsafeInputError
from zettelapp.core.storage import Vault


def test_images_are_validated(vault):
    name = vault.add_image(tiny_png(), "pic.png")
    assert vault.asset_path(name).is_file()
    assert vault.add_image(tiny_png(), "again.png") == name  # content-addressed
    with pytest.raises(UnsafeInputError):
        vault.add_image(b"<svg onload='alert(1)'/>", "evil.svg")
    assert vault.asset_path("../zettel.db") is None


def test_backup(vault, tmp_path, sample):
    dest = tmp_path / "backups"
    for _ in range(3):
        vault.backup(dest, keep=2)
    copies = list(dest.glob("zettel-*.db"))
    assert 1 <= len(copies) <= 2
    restored = Vault.open(tmp_path / "check", create=True)
    restored.close()
