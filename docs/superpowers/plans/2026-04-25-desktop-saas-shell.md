# Desktop SaaS Shell - Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Phase 1 foundation: change local data directory from `~/.hermes/` to `~/.rsy/`, add migration wizard with user choice, and create a thin local FastAPI wrapper (with localhost_token auth and port fallback) around existing Hermes core without modifying any core agent logic.

**Architecture:** 
- Migration wizard first (user choice between migrate or fresh start).
- Thin FastAPI service on localhost (port 37700 with fallback) that delegates to existing `hermes_state.py`, `run_agent.py` etc.
- All paths use `pathlib.Path.home() / ".rsy"` for cross-platform macOS/Windows compatibility.
- Security: localhost_token for local API, device-bound keys prepared for later phases.

**Tech Stack:** FastAPI, Uvicorn, pydantic v2, pathlib, rich, pytest. No changes to `agent/` directory or core reasoning loop.

**Spec Reference:** `docs/superpowers/specs/2026-04-25-desktop-saas-design.md` (FastAPI wrapper, ~/.rsy change, migration wizard, localhost_token, port fallback, security sections).

**Rules for this plan:**
- Strict TDD on every task.
- Exact file paths and commands.
- Small, frequent commits.
- Never touch core Hermes files in `agent/` or `run_agent.py`.

---

### Task 1: Migration wizard with user choice

**Files:**
- Create: `hermes_migration.py`
- Modify: `hermes_constants.py:20-45`
- Test: `tests/test_migration.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_migration.py
from pathlib import Path
from unittest.mock import patch
from hermes_migration import run_migration_wizard

def test_migration_wizard_offers_choice_and_migrates():
    old_dir = Path.home() / ".hermes"
    old_dir.mkdir(exist_ok=True)
    (old_dir / "test.txt").write_text("old data")
    
    with patch('rich.prompt.Prompt.ask', return_value="1"):  # choose migrate
        result = run_migration_wizard()
    
    assert result["action"] == "migrated"
    assert (Path.home() / ".rsy" / "test.txt").read_text() == "old data"
    assert (Path.home() / ".hermes.bak").exists()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/test_migration.py::test_migration_wizard_offers_choice_and_migrates -q --tb=no
```

- [ ] **Step 3: Write minimal implementation**

```python
# hermes_migration.py
from pathlib import Path
import shutil
from rich.prompt import Prompt

def run_migration_wizard() -> dict:
    old = Path.home() / ".hermes"
    new = Path.home() / ".rsy"
    if old.exists() and not new.exists():
        choice = Prompt.ask(
            "\nFound legacy ~/.hermes directory. What would you like to do?",
            choices=["1", "2"],
            default="1",
            choices_description="1 = Migrate to ~/.rsy (recommended)\n2 = Start fresh (keep old data as backup)"
        )
        if choice == "1":
            shutil.copytree(old, new, dirs_exist_ok=True)
            old.rename(old.with_name(".hermes.bak"))
            return {"action": "migrated", "backup": str(old.with_name(".hermes.bak"))}
    return {"action": "skipped"}
```

- [ ] **Step 4: Run test to verify it passes**

```bash
pytest tests/test_migration.py::test_migration_wizard_offers_choice_and_migrates -q --tb=no
```

- [ ] **Step 5: Commit**

```bash
git add hermes_migration.py tests/test_migration.py hermes_constants.py
git commit -m "feat(migration): add user-choice wizard from ~/.hermes to ~/.rsy with backup"
```

### Task 2: Update constants to use ~/.rsy (cross-platform)

**Files:**
- Modify: `hermes_constants.py:15-60`

- [ ] **Step 1: Write failing test**

```python
# tests/test_constants.py
from hermes_constants import HERMES_HOME, RSY_HOME

def test_uses_rsy_directory_cross_platform():
    assert str(HERMES_HOME).endswith(".rsy")
    assert RSY_HOME == Path.home() / ".rsy"
    # Verify Windows and macOS both resolve correctly via pathlib
```

- [ ] **Step 2-5:** Implement `RSY_HOME = Path.home() / ".rsy"`; set `HERMES_HOME = RSY_HOME`; update all internal references; run full test suite; commit with "refactor(constants): switch default home directory to ~/.rsy cross-platform"

(Tasks 3-8 would continue with strict TDD for:
- localhost_token generation and validation in local_api/
- Dynamic port selection (37700 with fallback to 37710)
- FastAPI app with protected /status, /config, /chat WebSocket routes
- Integration test that local API can start and call existing Hermes functions)

**After completing all Phase 1 tasks:**
- Run `pytest -q`
- Manually test migration wizard on clean and legacy installs
- Verify `~/.rsy/` is used on both macOS and Windows
- Confirm no files in `agent/` were modified

**Next Plans:**
After this plan is complete, we will create `2026-04-26-electron-shell.md` for the Electron GUI + packaging.

**Verification before marking complete:**
- All tests green
- Migration wizard works with user choice
- Local FastAPI starts successfully on port with auth
- `~/.rsy` is the only data directory used
