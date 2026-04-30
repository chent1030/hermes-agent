"""Helpers for migrating legacy Hermes data into the desktop-shell layout."""

from __future__ import annotations

import shutil
from pathlib import Path

from rich.prompt import Prompt

from hermes_constants import (
    get_legacy_hermes_backup_home,
    get_legacy_hermes_home,
    get_rsy_home,
)


def _reserve_backup_path(preferred: Path) -> Path:
    """Pick a non-conflicting backup path next to the legacy home."""
    if not preferred.exists():
        return preferred

    suffix = 2
    while True:
        candidate = preferred.with_name(f"{preferred.name}.{suffix}")
        if not candidate.exists():
            return candidate
        suffix += 1


def run_migration_wizard() -> dict:
    """Offer a one-time migration from ``~/.hermes`` to ``~/.rsy``."""
    old_home = get_legacy_hermes_home()
    new_home = get_rsy_home()

    if not old_home.exists() or new_home.exists():
        return {"action": "skipped", "source": str(old_home), "target": str(new_home)}

    choice = Prompt.ask(
        (
            "Found legacy ~/.hermes data.\n"
            "1) Migrate data into ~/.rsy (recommended)\n"
            "2) Start fresh and keep ~/.hermes as a backup"
        ),
        choices=["1", "2"],
        default="1",
    )

    backup_home = _reserve_backup_path(get_legacy_hermes_backup_home())
    if choice == "1":
        shutil.copytree(old_home, new_home)
        old_home.rename(backup_home)
        return {
            "action": "migrated",
            "source": str(old_home),
            "target": str(new_home),
            "backup": str(backup_home),
        }

    old_home.rename(backup_home)
    new_home.mkdir(parents=True, exist_ok=True)
    return {
        "action": "fresh_start",
        "source": str(old_home),
        "target": str(new_home),
        "backup": str(backup_home),
    }
