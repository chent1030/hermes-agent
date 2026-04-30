from pathlib import Path
from unittest.mock import patch

from hermes_migration import run_migration_wizard


def test_migration_wizard_migrates_legacy_home(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    old_dir = tmp_path / ".hermes"
    old_dir.mkdir()
    (old_dir / "test.txt").write_text("old data", encoding="utf-8")

    with patch("hermes_migration.Prompt.ask", return_value="1"):
        result = run_migration_wizard()

    assert result["action"] == "migrated"
    assert result["backup"] == str(tmp_path / ".hermes.bak")
    assert (tmp_path / ".rsy" / "test.txt").read_text(encoding="utf-8") == "old data"
    assert not old_dir.exists()
    assert (tmp_path / ".hermes.bak" / "test.txt").read_text(encoding="utf-8") == "old data"


def test_migration_wizard_fresh_start_keeps_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    old_dir = tmp_path / ".hermes"
    old_dir.mkdir()
    (old_dir / "test.txt").write_text("old data", encoding="utf-8")

    with patch("hermes_migration.Prompt.ask", return_value="2"):
        result = run_migration_wizard()

    assert result["action"] == "fresh_start"
    assert result["backup"] == str(tmp_path / ".hermes.bak")
    assert (tmp_path / ".rsy").exists()
    assert list((tmp_path / ".rsy").iterdir()) == []
    assert not old_dir.exists()
    assert (tmp_path / ".hermes.bak" / "test.txt").read_text(encoding="utf-8") == "old data"
