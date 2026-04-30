"""FastAPI app factory for the desktop localhost API."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import inspect
import json
import re
import time
from urllib import error as urllib_error
from urllib import request as urllib_request
import uuid
from pathlib import Path
from typing import Any, Awaitable, Callable

from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.websockets import WebSocketDisconnect, WebSocketState

from local_api.auth import is_valid_bearer_token, is_valid_localhost_token

StatusProvider = Callable[[], dict[str, Any]]
ConfigProvider = Callable[[], dict[str, Any]]
ConfigUpdateHandler = Callable[[dict[str, Any]], dict[str, Any]]
ChatHandler = Callable[..., str | dict[str, Any] | Awaitable[str | dict[str, Any]]]
SessionListProvider = Callable[[int, int], dict[str, Any]]
SessionCreateHandler = Callable[[dict[str, Any]], dict[str, Any]]
ToolListProvider = Callable[[str], dict[str, Any]]
ToolUpdateHandler = Callable[[dict[str, Any]], dict[str, Any]]
SkillListProvider = Callable[[], dict[str, Any]]
SkillToggleHandler = Callable[[dict[str, Any]], dict[str, Any]]
SkillInstallHandler = Callable[[dict[str, Any]], dict[str, Any]]
SkillDeleteHandler = Callable[[str], dict[str, Any]]
SyncHandler = Callable[[dict[str, Any]], dict[str, Any]]
SyncStatusProvider = Callable[[], dict[str, Any]]
SyncConfigProvider = Callable[[], dict[str, Any]]
SyncConfigUpdateHandler = Callable[[dict[str, Any]], dict[str, Any]]


async def _maybe_await(value: Any) -> Any:
    """Await *value* when it is awaitable."""
    if inspect.isawaitable(value):
        return await value
    return value


def _read_raw_config() -> dict[str, Any]:
    """Load the current Hermes config without forcing callers to import it."""
    from hermes_cli.config import read_raw_config

    return read_raw_config()


def _save_raw_config(config: dict[str, Any]) -> None:
    """Persist the raw Hermes config mapping."""
    from hermes_cli.config import save_config

    save_config(config)


def _get_raw_config_path() -> Path:
    """Return the raw Hermes config path."""
    from hermes_constants import get_config_path

    return get_config_path()


def _read_raw_config_yaml() -> str:
    """Return the raw config YAML text, or an empty string when missing."""
    path = _get_raw_config_path()
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def _write_raw_config_yaml(yaml_text: str) -> None:
    """Persist raw config YAML text to disk."""
    path = _get_raw_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml_text, encoding="utf-8")


def _get_dashboard_config_defaults() -> dict[str, Any]:
    """Return the dashboard config defaults shape for the desktop renderer."""
    from hermes_cli.config import DEFAULT_CONFIG

    return DEFAULT_CONFIG


def _get_dashboard_config_schema() -> dict[str, Any]:
    """Return the dashboard config schema payload for the desktop renderer."""
    from hermes_cli.web_server import CONFIG_SCHEMA, _CATEGORY_ORDER

    return {
        "fields": CONFIG_SCHEMA,
        "category_order": _CATEGORY_ORDER,
    }


def _get_cloud_config_path() -> Path:
    """Return the desktop cloud config path under HERMES_HOME/config."""
    from hermes_constants import get_hermes_home

    return get_hermes_home() / "config" / "cloud.json"


def _get_cloud_status_path() -> Path:
    """Return the persisted last-sync status path under HERMES_HOME/config."""
    from hermes_constants import get_hermes_home

    return get_hermes_home() / "config" / "cloud-sync-status.json"


def _get_cloud_models_cache_path() -> Path:
    """Return the cached synced models path."""
    from hermes_constants import get_hermes_home

    return get_hermes_home() / "config" / "cloud-models.json"


def _get_cloud_skills_cache_path() -> Path:
    """Return the cached synced skills path."""
    from hermes_constants import get_hermes_home

    return get_hermes_home() / "config" / "cloud-skills.json"


def _get_cloud_remote_config_cache_path() -> Path:
    """Return the cached synced remote config path."""
    from hermes_constants import get_hermes_home

    return get_hermes_home() / "config" / "cloud-remote-config.json"


def _read_cloud_config() -> dict[str, Any]:
    """Load persisted desktop cloud sync config."""
    path = _get_cloud_config_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _write_cloud_config(config: dict[str, Any]) -> None:
    """Persist desktop cloud sync config as JSON."""
    path = _get_cloud_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_sync_status() -> dict[str, Any]:
    """Load the last persisted cloud sync status."""
    path = _get_cloud_status_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _write_sync_status(status: dict[str, Any]) -> None:
    """Persist the last cloud sync status as JSON."""
    path = _get_cloud_status_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_json_file(path: Path, payload: dict[str, Any]) -> None:
    """Persist a JSON mapping with parent creation."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_json_file(path: Path) -> dict[str, Any]:
    """Read a JSON mapping from disk, returning an empty mapping on failure."""
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _now_iso() -> str:
    """Return a stable UTC timestamp for persisted sync state."""
    return datetime.now(timezone.utc).isoformat()


def _get_local_api_version() -> tuple[str, str]:
    """Return Hermes version metadata for the local API status payload."""
    from hermes_cli import __release_date__, __version__

    return __version__, __release_date__


def _get_local_api_paths() -> dict[str, str]:
    """Return the main on-disk paths relevant to the desktop shell."""
    from hermes_constants import get_config_path, get_env_path, get_hermes_home

    return {
        "hermes_home": str(get_hermes_home()),
        "config_path": str(get_config_path()),
        "env_path": str(get_env_path()),
    }


def _count_sessions() -> int:
    """Return the total number of stored sessions."""
    from hermes_state import SessionDB

    db = SessionDB()
    try:
        return db.session_count()
    finally:
        db.close()


def _count_skills() -> dict[str, int]:
    """Return installed/enabled/disabled skill counts for lightweight status."""
    from hermes_cli.skills_config import get_disabled_skills
    from tools.skills_tool import _find_all_skills

    config = _read_raw_config()
    disabled = get_disabled_skills(config)
    all_skills = _find_all_skills(skip_disabled=True)
    installed_names = {skill["name"] for skill in all_skills}
    disabled_installed = installed_names & disabled
    return {
        "skills_count": len(all_skills),
        "enabled_skills": len(installed_names - disabled_installed),
        "disabled_skills": len(disabled_installed),
    }


def _build_status_payload(*, bound_host: str | None = None, bound_port: int | None = None) -> dict[str, Any]:
    """Return a desktop-friendly status snapshot for the localhost API."""
    version, release_date = _get_local_api_version()
    payload = {
        "status": "ok",
        "service": "hermes-local-api",
        "version": version,
        "release_date": release_date,
        **_get_local_api_paths(),
        "bound_host": bound_host,
        "bound_port": bound_port,
        "session_count": 0,
        "skills_count": 0,
        "enabled_skills": 0,
        "disabled_skills": 0,
        "transport": {"chat": "websocket"},
        "auth": {"type": "bearer"},
    }
    try:
        payload["session_count"] = _count_sessions()
    except Exception:
        pass
    try:
        payload.update(_count_skills())
    except Exception:
        pass
    return payload


def _update_config(payload: dict[str, Any]) -> dict[str, Any]:
    """Persist config from a direct or wrapped JSON mapping."""
    if not isinstance(payload, dict):
        raise ValueError("Config payload must be a JSON object")

    config_payload = payload.get("config") if isinstance(payload.get("config"), dict) else payload
    if not isinstance(config_payload, dict):
        raise ValueError("Config payload must be a JSON object")

    normalized = dict(config_payload)
    _save_raw_config(normalized)
    return {"ok": True, "saved": True, "config": normalized}


def _update_raw_config_yaml(payload: dict[str, Any]) -> dict[str, Any]:
    """Persist raw config YAML from the desktop renderer."""
    yaml_text = payload.get("yaml_text")
    if not isinstance(yaml_text, str):
        raise ValueError("yaml_text must be a string")
    _write_raw_config_yaml(yaml_text)
    return {"ok": True}


def _get_sync_config() -> dict[str, Any]:
    """Return persisted cloud sync config plus its backing path."""
    return {
        **_read_cloud_config(),
        "cloud_config_path": str(_get_cloud_config_path()),
    }


def _update_sync_config(payload: dict[str, Any]) -> dict[str, Any]:
    """Persist cloud sync config."""
    if not isinstance(payload, dict):
        raise ValueError("Sync config payload must be a JSON object")
    normalized = {
        key: str(value).strip()
        for key, value in payload.items()
        if value is not None and str(value).strip()
    }
    _write_cloud_config(normalized)
    return {
        "ok": True,
        "saved": True,
        "config": normalized,
        "cloud_config_path": str(_get_cloud_config_path()),
    }


def _persist_sync_caches(*, sync_endpoint: str, remote: dict[str, Any], updated_at: str) -> dict[str, str]:
    """Persist selected remote sync payload slices into local cache files."""
    cache_paths: dict[str, str] = {}
    models = remote.get("models")
    if isinstance(models, list):
        path = _get_cloud_models_cache_path()
        _write_json_file(
            path,
            {"models": models, "updated_at": updated_at, "source": sync_endpoint},
        )
        cache_paths["models"] = str(path)

    skills = remote.get("skills")
    if isinstance(skills, list):
        path = _get_cloud_skills_cache_path()
        _write_json_file(
            path,
            {"skills": skills, "updated_at": updated_at, "source": sync_endpoint},
        )
        cache_paths["skills"] = str(path)

    config = remote.get("config")
    if isinstance(config, dict):
        path = _get_cloud_remote_config_cache_path()
        _write_json_file(
            path,
            {"config": config, "updated_at": updated_at, "source": sync_endpoint},
        )
        cache_paths["config"] = str(path)

    return cache_paths


def _run_agent_chat(
    message: str,
    session_id: str | None = None,
    stream_callback: Callable[[str | None], None] | None = None,
    reasoning_callback: Callable[[str | None], None] | None = None,
    tool_progress_callback: Callable[..., None] | None = None,
    tool_start_callback: Callable[..., None] | None = None,
    tool_complete_callback: Callable[..., None] | None = None,
) -> str:
    """Dispatch a one-shot chat request through the existing Hermes core."""
    from run_agent import AIAgent

    agent = AIAgent(
        session_id=session_id,
        platform="desktop",
        reasoning_callback=reasoning_callback,
        tool_progress_callback=tool_progress_callback,
        tool_start_callback=tool_start_callback,
        tool_complete_callback=tool_complete_callback,
        stream_delta_callback=stream_callback,
    )
    return agent.chat(message, stream_callback=stream_callback)


def _default_renderer_dist_path() -> Path:
    """Return the built web renderer directory for local desktop serving."""
    return Path(__file__).resolve().parent.parent / "hermes_cli" / "web_dist"


def _mount_renderer(app: FastAPI, renderer_dist_path: str | Path | None) -> None:
    """Serve the built React renderer over HTTP to avoid file:// white screens."""
    renderer_dist = Path(renderer_dist_path) if renderer_dist_path else _default_renderer_dist_path()
    if not renderer_dist.exists():
        @app.get("/{full_path:path}")
        async def no_frontend(full_path: str) -> JSONResponse:
            return JSONResponse(
                {"error": "Frontend not built. Run: npm --prefix web run build"},
                status_code=404,
            )

        return

    index_path = renderer_dist / "index.html"
    assets_dir = renderer_dist / "assets"

    def serve_index() -> HTMLResponse:
        return HTMLResponse(
            index_path.read_text(encoding="utf-8"),
            headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
        )

    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="desktop-assets")

    @app.get("/")
    async def desktop_root() -> HTMLResponse:
        return serve_index()

    @app.get("/{full_path:path}")
    async def serve_renderer(full_path: str):
        file_path = renderer_dist / full_path
        if (
            full_path
            and file_path.resolve().is_relative_to(renderer_dist.resolve())
            and file_path.exists()
            and file_path.is_file()
        ):
            return FileResponse(file_path)
        return serve_index()


def _list_sessions(limit: int, offset: int) -> dict[str, Any]:
    """Return a thin local-API-friendly session listing."""
    from hermes_state import SessionDB

    db = SessionDB()
    try:
        sessions = db.list_sessions_rich(limit=limit, offset=offset)
        now = time.time()
        for session in sessions:
            session["is_active"] = (
                session.get("ended_at") is None
                and (now - session.get("last_active", session.get("started_at", 0))) < 300
            )
        return {
            "sessions": sessions,
            "total": db.session_count(),
            "limit": limit,
            "offset": offset,
        }
    finally:
        db.close()


def _get_session_messages(session_id: str) -> dict[str, Any]:
    """Return the stored messages for a session."""
    from hermes_state import SessionDB

    db = SessionDB()
    try:
        resolved = db.resolve_session_id(session_id)
        if not resolved:
            raise LookupError("Session not found")
        return {
            "session_id": resolved,
            "messages": db.get_messages(resolved),
        }
    finally:
        db.close()


def _delete_session(session_id: str) -> dict[str, Any]:
    """Delete a stored session."""
    from hermes_state import SessionDB

    db = SessionDB()
    try:
        if not db.delete_session(session_id):
            raise LookupError("Session not found")
        return {"ok": True}
    finally:
        db.close()


def _search_sessions(query: str, limit: int = 20) -> dict[str, Any]:
    """Run the same FTS session search shape the dashboard expects."""
    from hermes_state import SessionDB

    if not query or not query.strip():
        return {"results": []}

    db = SessionDB()
    try:
        terms: list[str] = []
        for token in re.findall(r'"[^"]*"|\S+', query.strip()):
            if token.startswith('"') or token.endswith("*"):
                terms.append(token)
            else:
                terms.append(f"{token}*")
        matches = db.search_messages(query=" ".join(terms), limit=limit)
        seen: dict[str, dict[str, Any]] = {}
        for match in matches:
            session_id = str(match.get("session_id") or "")
            if not session_id or session_id in seen:
                continue
            seen[session_id] = {
                "session_id": session_id,
                "snippet": match.get("snippet", ""),
                "role": match.get("role"),
                "source": match.get("source"),
                "model": match.get("model"),
                "session_started": match.get("session_started"),
            }
        return {"results": list(seen.values())}
    finally:
        db.close()


def _get_logs(
    *,
    file: str = "agent",
    lines: int = 100,
    level: str | None = None,
    component: str | None = None,
) -> dict[str, Any]:
    """Return filtered log lines in the dashboard/local-api shape."""
    from hermes_cli.logs import LOG_FILES, _read_tail
    from hermes_constants import get_hermes_home
    from hermes_logging import COMPONENT_PREFIXES

    log_name = LOG_FILES.get(file)
    if not log_name:
        raise ValueError(f"Unknown log file: {file}")

    log_path = get_hermes_home() / "logs" / log_name
    if not log_path.exists():
        return {"file": file, "lines": []}

    min_level = level if level and level.upper() != "ALL" else None
    if component and component.lower() != "all":
        component_prefixes = COMPONENT_PREFIXES.get(component.lower())
        if component_prefixes is None:
            raise ValueError(
                f"Unknown component: {component}. Available: {', '.join(sorted(COMPONENT_PREFIXES))}"
            )
    else:
        component_prefixes = None

    has_filters = bool(min_level or component_prefixes)
    return {
        "file": file,
        "lines": _read_tail(
            log_path,
            min(lines, 500),
            has_filters=has_filters,
            min_level=min_level,
            component_prefixes=component_prefixes,
        ),
    }


def _list_cron_jobs() -> list[dict[str, Any]]:
    """Return all cron jobs, including paused/disabled ones."""
    from cron.jobs import list_jobs

    return list_jobs(include_disabled=True)


def _create_cron_job(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a cron job from the dashboard/local-api payload."""
    from cron.jobs import create_job

    return create_job(
        prompt=str(payload.get("prompt") or ""),
        schedule=str(payload.get("schedule") or ""),
        name=str(payload.get("name") or ""),
        deliver=str(payload.get("deliver") or "local"),
    )


def _pause_cron_job(job_id: str) -> dict[str, Any]:
    """Pause a cron job and return a small success payload."""
    from cron.jobs import pause_job

    job = pause_job(job_id)
    if not job:
        raise LookupError("Job not found")
    return {"ok": True}


def _resume_cron_job(job_id: str) -> dict[str, Any]:
    """Resume a cron job and return a small success payload."""
    from cron.jobs import resume_job

    job = resume_job(job_id)
    if not job:
        raise LookupError("Job not found")
    return {"ok": True}


def _trigger_cron_job(job_id: str) -> dict[str, Any]:
    """Trigger a cron job to run immediately."""
    from cron.jobs import trigger_job

    job = trigger_job(job_id)
    if not job:
        raise LookupError("Job not found")
    return {"ok": True}


def _delete_cron_job(job_id: str) -> dict[str, Any]:
    """Delete a cron job."""
    from cron.jobs import remove_job

    if not remove_job(job_id):
        raise LookupError("Job not found")
    return {"ok": True}


def _create_session(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a session record with minimal desktop metadata."""
    from hermes_state import SessionDB

    session_id = str(payload.get("session_id") or uuid.uuid4())
    source = str(payload.get("source") or "desktop")
    model = payload.get("model")
    model_config = payload.get("model_config")
    system_prompt = payload.get("system_prompt")
    user_id = payload.get("user_id")
    parent_session_id = payload.get("parent_session_id")

    db = SessionDB()
    try:
        db.create_session(
            session_id=session_id,
            source=source,
            model=model if isinstance(model, str) else None,
            model_config=model_config if isinstance(model_config, dict) else None,
            system_prompt=system_prompt if isinstance(system_prompt, str) else None,
            user_id=user_id if isinstance(user_id, str) else None,
            parent_session_id=parent_session_id if isinstance(parent_session_id, str) else None,
        )
    finally:
        db.close()

    return {"session_id": session_id, "source": source}


def _list_tools(platform: str = "cli") -> dict[str, Any]:
    """Return the current toolset selection for a platform."""
    from hermes_cli.tools_config import PLATFORMS, _get_effective_configurable_toolsets, _get_platform_tools
    from model_tools import get_available_toolsets, get_tool_definitions
    from toolsets import resolve_toolset

    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform: {platform}")

    raw_config = _read_raw_config()
    enabled_toolsets = sorted(_get_platform_tools(raw_config, platform))
    configurable_toolsets = _get_effective_configurable_toolsets()
    availability = get_available_toolsets()
    tool_names = sorted(
        definition["function"]["name"]
        for definition in get_tool_definitions(
            enabled_toolsets=enabled_toolsets,
            quiet_mode=True,
        )
    )

    toolsets: list[dict[str, Any]] = []
    for name, label, description in configurable_toolsets:
        meta = availability.get(name, {})
        toolsets.append(
            {
                "name": name,
                "label": label,
                "description": description,
                "enabled": name in enabled_toolsets,
                "available": bool(meta.get("available", True)),
                "tools": resolve_toolset(name),
                "requirements": sorted(meta.get("requirements", [])),
            }
        )

    return {
        "platform": platform,
        "enabled_toolsets": enabled_toolsets,
        "tools": tool_names,
        "toolsets": toolsets,
    }


def _update_tools(payload: dict[str, Any]) -> dict[str, Any]:
    """Persist enabled toolsets for a platform and return the refreshed view."""
    from hermes_cli.tools_config import (
        PLATFORMS,
        _get_effective_configurable_toolsets,
        _get_plugin_toolset_keys,
        _save_platform_tools,
    )

    platform = str(payload.get("platform") or "cli")
    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform: {platform}")

    enabled_toolsets = payload.get("enabled_toolsets")
    if not isinstance(enabled_toolsets, list):
        raise ValueError("enabled_toolsets must be a list")

    normalized_toolsets = [str(item).strip() for item in enabled_toolsets if str(item).strip()]
    valid_toolsets = {name for name, _, _ in _get_effective_configurable_toolsets()} | _get_plugin_toolset_keys()
    unknown_toolsets = sorted(name for name in normalized_toolsets if name not in valid_toolsets)
    if unknown_toolsets:
        raise ValueError(f"Unknown toolsets: {', '.join(unknown_toolsets)}")

    config = _read_raw_config()
    _save_platform_tools(config, platform, set(normalized_toolsets))
    return _list_tools(platform)


def _list_skills() -> dict[str, Any]:
    """Return installed skills with their enabled state."""
    from hermes_cli.skills_config import get_disabled_skills
    from tools.skills_tool import _find_all_skills

    config = _read_raw_config()
    disabled = get_disabled_skills(config)
    skills = []
    for skill in _find_all_skills(skip_disabled=True):
        skills.append(
            {
                **skill,
                "enabled": skill["name"] not in disabled,
            }
        )
    return {"skills": skills, "count": len(skills)}


def _toggle_skill(payload: dict[str, Any]) -> dict[str, Any]:
    """Enable or disable a skill in config."""
    from hermes_cli.skills_config import get_disabled_skills, save_disabled_skills

    name = str(payload.get("name") or "").strip()
    if not name:
        raise ValueError("name is required")
    enabled = payload.get("enabled")
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be a boolean")

    config = _read_raw_config()
    disabled = get_disabled_skills(config)
    if enabled:
        disabled.discard(name)
    else:
        disabled.add(name)
    save_disabled_skills(config, disabled)
    return {"ok": True, "name": name, "enabled": enabled}


def _install_skill(payload: dict[str, Any]) -> dict[str, Any]:
    """Install a skill through the existing skills hub workflow."""
    from hermes_cli.skills_hub import do_install, inspect_skill
    from tools.skills_hub import HubLockFile

    identifier = str(payload.get("identifier") or "").strip()
    if not identifier:
        raise ValueError("identifier is required")

    category = str(payload.get("category") or "").strip()
    force = bool(payload.get("force", False))

    class _SilentConsole:
        def print(self, *args: Any, **kwargs: Any) -> None:
            return

    meta = inspect_skill(identifier)
    expected_name = str((meta or {}).get("name") or identifier.rstrip("/").split("/")[-1]).strip()
    do_install(
        identifier,
        category=category,
        force=force,
        console=_SilentConsole(),
        skip_confirm=True,
        invalidate_cache=False,
    )

    installed = HubLockFile().get_installed(expected_name)
    if not installed:
        raise LookupError(f"Failed to install skill from '{identifier}'")

    return {
        "ok": True,
        "identifier": identifier,
        "installed": expected_name,
        "install_path": installed.get("install_path", ""),
    }


def _delete_skill(name: str) -> dict[str, Any]:
    """Uninstall a hub-installed skill."""
    from tools.skills_hub import uninstall_skill

    skill_name = str(name or "").strip()
    if not skill_name:
        raise ValueError("name is required")

    success, message = uninstall_skill(skill_name)
    if not success:
        raise LookupError(message)
    return {"ok": True, "name": skill_name, "deleted": True, "message": message}


def _run_sync(payload: dict[str, Any]) -> dict[str, Any]:
    """Run the local cloud sync flow against the configured remote endpoint."""
    trigger = str(payload.get("trigger") or "manual")
    persisted = _read_cloud_config()
    overrides = {
        "cloud_url": payload.get("cloud_url"),
        "jwt": payload.get("jwt"),
        "tenant_id": payload.get("tenant_id"),
    }
    normalized_overrides = {
        key: str(value).strip()
        for key, value in overrides.items()
        if isinstance(value, str) and value.strip()
    }
    if normalized_overrides:
        persisted.update(normalized_overrides)
        _write_cloud_config(persisted)

    cloud_url = str(persisted.get("cloud_url") or "").rstrip("/")
    jwt = str(persisted.get("jwt") or "").strip()
    tenant_id = str(persisted.get("tenant_id") or "").strip()
    if cloud_url and not jwt:
        result = {
            "ok": True,
            "status": "auth_missing",
            "mode": "offline",
            "synced": False,
            "trigger": trigger,
            "cloud_url": cloud_url,
            "tenant_id": tenant_id,
            "cloud_config_path": str(_get_cloud_config_path()),
            "updated_at": _now_iso(),
            "message": "Cloud sync target is configured, but no JWT is available yet.",
        }
        _write_sync_status(result)
        return result

    if not cloud_url:
        result = {
            "ok": True,
            "status": "not_configured",
            "mode": "offline",
            "synced": False,
            "trigger": trigger,
            "updated_at": _now_iso(),
            "message": "Cloud sync is not configured yet in the local desktop API.",
        }
        _write_sync_status(result)
        return result

    sync_endpoint = f"{cloud_url}/sync"
    updated_at = _now_iso()
    try:
        remote = _post_remote_sync(
            sync_endpoint=sync_endpoint,
            jwt=jwt,
            payload={
                "trigger": trigger,
                "tenant_id": tenant_id,
                "client": "hermes-local-api",
                "version": _get_local_api_version()[0],
            },
        )
    except Exception as exc:
        result = {
            "ok": False,
            "status": "sync_failed",
            "mode": "remote",
            "synced": False,
            "trigger": trigger,
            "cloud_url": cloud_url,
            "sync_endpoint": sync_endpoint,
            "tenant_id": tenant_id,
            "auth_type": "jwt",
            "cloud_config_path": str(_get_cloud_config_path()),
            "updated_at": updated_at,
            "error": str(exc),
            "message": "Cloud sync request failed.",
        }
        _write_sync_status(result)
        return result

    cache_paths = _persist_sync_caches(
        sync_endpoint=sync_endpoint,
        remote=remote,
        updated_at=updated_at,
    )
    result = {
        "ok": True,
        "status": "synced",
        "mode": "remote",
        "synced": True,
        "trigger": trigger,
        "cloud_url": cloud_url,
        "sync_endpoint": sync_endpoint,
        "tenant_id": tenant_id,
        "auth_type": "jwt",
        "cloud_config_path": str(_get_cloud_config_path()),
        "updated_at": updated_at,
        "remote": remote,
        "cache_paths": cache_paths,
        "message": "Cloud sync completed.",
    }
    _write_sync_status(result)
    return result


def _post_remote_sync(*, sync_endpoint: str, jwt: str, payload: dict[str, Any], timeout: float = 20.0) -> dict[str, Any]:
    """POST the sync request to the configured remote cloud endpoint."""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib_request.Request(
        sync_endpoint,
        data=body,
        headers={
            "Authorization": f"Bearer {jwt}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib_request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            data = json.loads(raw) if raw else {}
    except urllib_error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Remote sync failed with HTTP {exc.code}: {detail or exc.reason}") from exc
    except urllib_error.URLError as exc:
        raise RuntimeError(f"Remote sync connection failed: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("Remote sync returned invalid JSON") from exc

    if not isinstance(data, dict):
        raise RuntimeError("Remote sync returned a non-object payload")
    return data


def _get_sync_status() -> dict[str, Any]:
    """Return the last sync status, or a derived readiness view when absent."""
    persisted = _read_sync_status()
    if persisted:
        return persisted

    cloud = _read_cloud_config()
    cloud_url = str(cloud.get("cloud_url") or "").rstrip("/")
    jwt = str(cloud.get("jwt") or "").strip()
    tenant_id = str(cloud.get("tenant_id") or "").strip()
    if not cloud_url:
        return {
            "ok": True,
            "status": "not_configured",
            "mode": "offline",
            "synced": False,
            "message": "Cloud sync is not configured yet in the local desktop API.",
        }
    if not jwt:
        return {
            "ok": True,
            "status": "auth_missing",
            "mode": "offline",
            "synced": False,
            "cloud_url": cloud_url,
            "tenant_id": tenant_id,
            "cloud_config_path": str(_get_cloud_config_path()),
            "message": "Cloud sync target is configured, but no JWT is available yet.",
        }
    return {
        "ok": True,
        "status": "ready",
        "mode": "remote",
        "synced": False,
        "cloud_url": cloud_url,
        "sync_endpoint": f"{cloud_url}/sync",
        "tenant_id": tenant_id,
        "auth_type": "jwt",
        "cloud_config_path": str(_get_cloud_config_path()),
        "message": "Cloud sync is configured and ready.",
    }


def _extract_model_selection(config: dict[str, Any]) -> dict[str, Any]:
    """Extract a desktop-friendly model selection view from a config mapping."""
    model_value = config.get("model")
    model_name = ""
    provider = ""
    base_url = ""
    model_context_length = 0

    if isinstance(model_value, dict):
        model_name = str(
            model_value.get("default")
            or model_value.get("name")
            or model_value.get("model")
            or ""
        ).strip()
        provider = str(model_value.get("provider") or "").strip()
        base_url = str(model_value.get("base_url") or "").strip()
        context_length = model_value.get("context_length")
        if isinstance(context_length, int) and context_length > 0:
            model_context_length = context_length
    elif isinstance(model_value, str):
        model_name = model_value.strip()

    if not model_name:
        model_name = str(config.get("default_model") or "").strip()
    if not provider:
        provider = str(config.get("provider") or "").strip()
    if not base_url:
        base_url = str(config.get("base_url") or "").strip()

    config_context_length = config.get("model_context_length")
    if isinstance(config_context_length, int) and config_context_length > 0:
        model_context_length = config_context_length

    return {
        "model": model_name,
        "provider": provider,
        "base_url": base_url,
        "model_context_length": model_context_length,
    }


def _get_sync_models() -> dict[str, Any]:
    """Return synced model cache plus an effective selection for the desktop shell."""
    models_path = _get_cloud_models_cache_path()
    remote_config_path = _get_cloud_remote_config_cache_path()
    models_cache = _read_json_file(models_path)
    remote_config_cache = _read_json_file(remote_config_path)
    local_selection = _extract_model_selection(_read_raw_config())
    remote_config = remote_config_cache.get("config")
    remote_selection = _extract_model_selection(remote_config) if isinstance(remote_config, dict) else {}

    effective_model = {
        "model": str(remote_selection.get("model") or local_selection.get("model") or "").strip(),
        "provider": str(remote_selection.get("provider") or local_selection.get("provider") or "").strip(),
        "base_url": str(remote_selection.get("base_url") or local_selection.get("base_url") or "").strip(),
        "model_context_length": 0,
    }

    remote_context_length = remote_selection.get("model_context_length")
    local_context_length = local_selection.get("model_context_length")
    if isinstance(remote_context_length, int) and remote_context_length > 0:
        effective_model["model_context_length"] = remote_context_length
    elif isinstance(local_context_length, int) and local_context_length > 0:
        effective_model["model_context_length"] = local_context_length

    models = models_cache.get("models")
    return {
        "ok": True,
        "models": models if isinstance(models, list) else [],
        "remote_config": remote_config if isinstance(remote_config, dict) else {},
        "effective_model": effective_model,
        "cache_paths": {
            "models": str(models_path),
            "config": str(remote_config_path),
        },
        "cache_state": {
            "models": {
                "updated_at": models_cache.get("updated_at", ""),
                "source": models_cache.get("source", ""),
            },
            "config": {
                "updated_at": remote_config_cache.get("updated_at", ""),
                "source": remote_config_cache.get("source", ""),
            },
        },
    }


def _normalize_synced_skill_entry(entry: Any) -> dict[str, Any]:
    """Normalize one synced skill entry from cloud cache into a stable shape."""
    if isinstance(entry, str):
        identifier = entry.strip()
        return {
            "name": identifier.rsplit("/", 1)[-1],
            "identifier": identifier,
            "enabled": True,
            "category": "",
            "force": False,
        }

    if not isinstance(entry, dict):
        return {}

    identifier = str(
        entry.get("identifier")
        or entry.get("id")
        or entry.get("source")
        or entry.get("name")
        or ""
    ).strip()
    if not identifier:
        return {}

    name = str(entry.get("name") or identifier.rsplit("/", 1)[-1]).strip()
    enabled = entry.get("enabled")
    return {
        "name": name,
        "identifier": identifier,
        "enabled": enabled if isinstance(enabled, bool) else True,
        "category": str(entry.get("category") or "").strip(),
        "force": bool(entry.get("force", False)),
    }


def _get_sync_skill_plan() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build the synced skill apply plan against current local skill state."""
    cache_path = _get_cloud_skills_cache_path()
    cached = _read_json_file(cache_path)
    current = _list_skills()
    installed = {
        str(skill.get("name") or "").strip(): bool(skill.get("enabled", True))
        for skill in current.get("skills", [])
        if isinstance(skill, dict) and str(skill.get("name") or "").strip()
    }

    planned: list[dict[str, Any]] = []
    for entry in cached.get("skills", []):
        normalized = _normalize_synced_skill_entry(entry)
        if not normalized:
            continue

        name = normalized["name"]
        desired_enabled = normalized["enabled"]
        if name not in installed:
            action = "install"
        elif installed[name] != desired_enabled:
            action = "enable" if desired_enabled else "disable"
        else:
            action = "noop"

        planned.append(
            {
                "name": name,
                "identifier": normalized["identifier"],
                "action": action,
                "enabled": desired_enabled,
            }
        )

    return planned, cached


def _apply_sync_skills(payload: dict[str, Any]) -> dict[str, Any]:
    """Apply or preview synced skills from the cloud cache."""
    dry_run = payload.get("dry_run", True)
    if not isinstance(dry_run, bool):
        raise ValueError("dry_run must be a boolean")

    planned, cached = _get_sync_skill_plan()
    applied: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []

    if not dry_run:
        for item in planned:
            action = item["action"]
            try:
                if action == "install":
                    _install_skill(
                        {
                            "identifier": item["identifier"],
                            "category": "",
                            "force": False,
                        }
                    )
                    applied.append(dict(item))
                elif action in {"enable", "disable"}:
                    _toggle_skill({"name": item["name"], "enabled": item["enabled"]})
                    applied.append(dict(item))
            except Exception as exc:
                failed.append({**item, "error": str(exc)})

    return {
        "ok": not failed,
        "dry_run": dry_run,
        "planned": [item for item in planned if item["action"] != "noop"],
        "applied": applied,
        "failed": failed,
        "source": str(cached.get("source") or ""),
        "updated_at": str(cached.get("updated_at") or ""),
        "cache_path": str(_get_cloud_skills_cache_path()),
    }


def _merge_remote_config_into_raw_config(
    current: dict[str, Any],
    remote: dict[str, Any],
) -> tuple[dict[str, Any], list[str]]:
    """Merge synced remote config into the current raw Hermes config."""
    merged = dict(current)
    applied_keys: list[str] = []

    model_name = str(remote.get("default_model") or remote.get("model") or "").strip()
    provider = str(remote.get("provider") or "").strip()
    base_url = str(remote.get("base_url") or "").strip()
    api_mode = str(remote.get("api_mode") or "").strip()
    model_context_length = remote.get("model_context_length")
    has_model_payload = bool(model_name or provider or base_url or api_mode or model_context_length is not None)

    if has_model_payload:
        current_model = merged.get("model")
        if isinstance(current_model, dict):
            next_model = dict(current_model)
        elif isinstance(current_model, str) and current_model.strip():
            next_model = {"default": current_model.strip()}
        else:
            next_model = {}

        if model_name:
            next_model["default"] = model_name
        if provider:
            next_model["provider"] = provider
        if base_url:
            next_model["base_url"] = base_url
        if api_mode:
            next_model["api_mode"] = api_mode
        if isinstance(model_context_length, int) and model_context_length > 0:
            next_model["context_length"] = model_context_length

        merged["model"] = next_model
        applied_keys.append("model")

    handled_keys = {
        "default_model",
        "model",
        "provider",
        "base_url",
        "api_mode",
        "model_context_length",
    }
    for key, value in remote.items():
        if key in handled_keys:
            continue
        merged[key] = value
        applied_keys.append(key)

    return merged, applied_keys


def _apply_sync_config() -> dict[str, Any]:
    """Apply cached remote config into the local raw Hermes config."""
    cache_path = _get_cloud_remote_config_cache_path()
    cached = _read_json_file(cache_path)
    remote_config = cached.get("config")
    if not isinstance(remote_config, dict) or not remote_config:
        return {
            "ok": False,
            "applied": False,
            "applied_keys": [],
            "remote_config": {},
            "config": _read_raw_config(),
            "cache_path": str(cache_path),
            "message": "No synced remote config is cached yet.",
        }

    merged, applied_keys = _merge_remote_config_into_raw_config(_read_raw_config(), remote_config)
    _save_raw_config(merged)
    return {
        "ok": True,
        "applied": True,
        "applied_keys": applied_keys,
        "remote_config": remote_config,
        "config": merged,
        "cache_path": str(cache_path),
    }


def _call_chat_handler(
    handler: ChatHandler,
    message: str,
    session_id: str | None,
    stream_callback: Callable[[str | None], None],
    reasoning_callback: Callable[[str | None], None],
    tool_progress_callback: Callable[..., None],
    tool_start_callback: Callable[..., None],
    tool_complete_callback: Callable[..., None],
) -> str | dict[str, Any] | Awaitable[str | dict[str, Any]]:
    """Invoke a chat handler, passing a stream callback when supported."""
    try:
        signature = inspect.signature(handler)
    except (TypeError, ValueError):
        signature = None

    if signature:
        params = signature.parameters
        kwargs: dict[str, Any] = {}
        if "session_id" in params:
            kwargs["session_id"] = session_id
        if "stream_callback" in params:
            kwargs["stream_callback"] = stream_callback
        if "reasoning_callback" in params:
            kwargs["reasoning_callback"] = reasoning_callback
        if "tool_progress_callback" in params:
            kwargs["tool_progress_callback"] = tool_progress_callback
        if "tool_start_callback" in params:
            kwargs["tool_start_callback"] = tool_start_callback
        if "tool_complete_callback" in params:
            kwargs["tool_complete_callback"] = tool_complete_callback
        if kwargs:
            return handler(message, **kwargs)

    if session_id is not None and signature and "session_id" in signature.parameters:
        return handler(message, session_id=session_id)
    return handler(message)


def create_local_api_app(
    localhost_token: str,
    renderer_dist_path: str | Path | None = None,
    status_provider: StatusProvider | None = None,
    config_provider: ConfigProvider | None = None,
    config_update_handler: ConfigUpdateHandler | None = None,
    chat_handler: ChatHandler | None = None,
    session_list_provider: SessionListProvider | None = None,
    session_create_handler: SessionCreateHandler | None = None,
    tool_list_provider: ToolListProvider | None = None,
    tool_update_handler: ToolUpdateHandler | None = None,
    skill_list_provider: SkillListProvider | None = None,
    skill_toggle_handler: SkillToggleHandler | None = None,
    skill_install_handler: SkillInstallHandler | None = None,
    skill_delete_handler: SkillDeleteHandler | None = None,
    sync_handler: SyncHandler | None = None,
    sync_status_provider: SyncStatusProvider | None = None,
    sync_config_provider: SyncConfigProvider | None = None,
    sync_config_update_handler: SyncConfigUpdateHandler | None = None,
) -> FastAPI:
    """Create the thin localhost FastAPI wrapper for the desktop shell."""
    app = FastAPI(title="Hermes Local API", version="0.1.0")

    def _require_token(request: Request) -> None:
        if not is_valid_bearer_token(
            request.headers.get("Authorization"),
            localhost_token,
        ):
            raise HTTPException(status_code=401, detail="Unauthorized")

    async def _require_ws_token(ws: WebSocket) -> None:
        auth_header = ws.headers.get("Authorization")
        query_token = ws.query_params.get("token")
        if is_valid_bearer_token(auth_header, localhost_token) or is_valid_localhost_token(query_token, localhost_token):
            return
        await ws.close(code=4401)
        return

    @app.get("/status")
    async def status(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = (
            status_provider()
            if status_provider
            else _build_status_payload(
                bound_host=getattr(app.state, "bound_host", None),
                bound_port=getattr(app.state, "bound_port", None),
            )
        )
        return payload

    @app.get("/config")
    async def config(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = config_provider() if config_provider else _read_raw_config()
        return payload

    @app.get("/config/defaults")
    async def config_defaults(request: Request) -> dict[str, Any]:
        _require_token(request)
        return _get_dashboard_config_defaults()

    @app.get("/config/schema")
    async def config_schema(request: Request) -> dict[str, Any]:
        _require_token(request)
        return _get_dashboard_config_schema()

    @app.put("/config")
    async def update_config(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json()
        handler = config_update_handler or _update_config
        try:
            return handler(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/config/raw")
    async def config_raw(request: Request) -> dict[str, Any]:
        _require_token(request)
        return {"yaml": _read_raw_config_yaml()}

    @app.put("/config/raw")
    async def update_config_raw(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json()
        try:
            return _update_raw_config_yaml(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/session")
    async def list_sessions(request: Request, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        _require_token(request)
        provider = session_list_provider or _list_sessions
        return provider(limit, offset)

    @app.post("/session")
    async def create_session(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json()
        handler = session_create_handler or _create_session
        return handler(payload)

    @app.get("/sessions")
    async def list_sessions_alias(request: Request, limit: int = 20, offset: int = 0) -> dict[str, Any]:
        _require_token(request)
        provider = session_list_provider or _list_sessions
        return provider(limit, offset)

    @app.get("/sessions/search")
    async def search_sessions(request: Request, q: str = "", limit: int = 20) -> dict[str, Any]:
        _require_token(request)
        try:
            return _search_sessions(q, limit=limit)
        except Exception as exc:
            raise HTTPException(status_code=500, detail="Search failed") from exc

    @app.get("/sessions/{session_id}/messages")
    async def get_session_messages(request: Request, session_id: str) -> dict[str, Any]:
        _require_token(request)
        try:
            return _get_session_messages(session_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.delete("/sessions/{session_id}")
    async def delete_session(request: Request, session_id: str) -> dict[str, Any]:
        _require_token(request)
        try:
            return _delete_session(session_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/logs")
    async def get_logs(
        request: Request,
        file: str = "agent",
        lines: int = 100,
        level: str | None = None,
        component: str | None = None,
    ) -> dict[str, Any]:
        _require_token(request)
        try:
            return _get_logs(file=file, lines=lines, level=level, component=component)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/cron/jobs")
    async def list_cron_jobs(request: Request) -> list[dict[str, Any]]:
        _require_token(request)
        return _list_cron_jobs()

    @app.post("/cron/jobs")
    async def create_cron_job(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json()
        try:
            return _create_cron_job(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/cron/jobs/{job_id}/pause")
    async def pause_cron_job(request: Request, job_id: str) -> dict[str, Any]:
        _require_token(request)
        try:
            return _pause_cron_job(job_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/cron/jobs/{job_id}/resume")
    async def resume_cron_job(request: Request, job_id: str) -> dict[str, Any]:
        _require_token(request)
        try:
            return _resume_cron_job(job_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/cron/jobs/{job_id}/trigger")
    async def trigger_cron_job(request: Request, job_id: str) -> dict[str, Any]:
        _require_token(request)
        try:
            return _trigger_cron_job(job_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.delete("/cron/jobs/{job_id}")
    async def delete_cron_job(request: Request, job_id: str) -> dict[str, Any]:
        _require_token(request)
        try:
            return _delete_cron_job(job_id)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/tools")
    async def list_tools(request: Request, platform: str = "cli") -> dict[str, Any]:
        _require_token(request)
        provider = tool_list_provider or _list_tools
        try:
            return provider(platform)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/tools/toolsets")
    async def list_toolsets(request: Request, platform: str = "cli") -> list[dict[str, Any]]:
        _require_token(request)
        provider = tool_list_provider or _list_tools
        try:
            payload = provider(platform)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        toolsets = payload.get("toolsets") if isinstance(payload, dict) else None
        return toolsets if isinstance(toolsets, list) else []

    @app.post("/tools")
    async def update_tools(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json()
        handler = tool_update_handler or _update_tools
        try:
            return handler(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/skills")
    async def list_skills(request: Request) -> dict[str, Any]:
        _require_token(request)
        provider = skill_list_provider or _list_skills
        return provider()

    @app.put("/skills/toggle")
    async def toggle_skill(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json()
        handler = skill_toggle_handler or _toggle_skill
        try:
            return handler(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/skills/install")
    async def install_skill(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json()
        handler = skill_install_handler or _install_skill
        try:
            return handler(payload)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.delete("/skills/{name}")
    async def delete_skill(request: Request, name: str) -> dict[str, Any]:
        _require_token(request)
        handler = skill_delete_handler or _delete_skill
        try:
            return handler(name)
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/sync")
    async def sync(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
        handler = sync_handler or _run_sync
        return handler(payload if isinstance(payload, dict) else {})

    @app.get("/sync/status")
    async def sync_status(request: Request) -> dict[str, Any]:
        _require_token(request)
        provider = sync_status_provider or _get_sync_status
        return provider()

    @app.get("/sync/models")
    async def sync_models(request: Request) -> dict[str, Any]:
        _require_token(request)
        return _get_sync_models()

    @app.post("/sync/apply-skills")
    async def sync_apply_skills(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
        try:
            return _apply_sync_skills(payload if isinstance(payload, dict) else {})
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/sync/apply-config")
    async def sync_apply_config(request: Request) -> dict[str, Any]:
        _require_token(request)
        return _apply_sync_config()

    @app.get("/sync/config")
    async def sync_config(request: Request) -> dict[str, Any]:
        _require_token(request)
        provider = sync_config_provider or _get_sync_config
        return provider()

    @app.put("/sync/config")
    async def update_sync_config(request: Request) -> dict[str, Any]:
        _require_token(request)
        payload = await request.json()
        handler = sync_config_update_handler or _update_sync_config
        try:
            return handler(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.websocket("/chat")
    async def chat(ws: WebSocket) -> None:
        await _require_ws_token(ws)
        if ws.application_state == WebSocketState.DISCONNECTED:
            return
        await ws.accept()

        while True:
            try:
                payload = await ws.receive_json()
            except WebSocketDisconnect:
                break
            message = str(payload.get("message", ""))
            session_id = payload.get("session_id")
            if session_id is not None:
                session_id = str(session_id)

            queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
            loop = asyncio.get_running_loop()

            def _on_stream_delta(text: str | None) -> None:
                if not text:
                    return
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    {"type": "delta", "content": text},
                )

            def _on_reasoning_delta(text: str | None) -> None:
                if not text:
                    return
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    {"type": "reasoning", "content": text},
                )

            def _on_tool_progress(event_type: str, function_name: str = None, preview: str = None, function_args: dict = None, **kwargs) -> None:
                if not event_type:
                    return
                if event_type == "tool.started":
                    return
                payload = {
                    "type": event_type,
                    "name": function_name or "",
                    "preview": preview or "",
                    "arguments": function_args or {},
                }
                loop.call_soon_threadsafe(queue.put_nowait, payload)

            def _on_tool_start(tool_call_id: str, function_name: str, function_args: dict) -> None:
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    {
                        "type": "tool.started",
                        "tool_call_id": tool_call_id,
                        "name": function_name,
                        "arguments": function_args or {},
                    },
                )

            def _on_tool_complete(tool_call_id: str, function_name: str, function_args: dict, function_result: str) -> None:
                loop.call_soon_threadsafe(
                    queue.put_nowait,
                    {
                        "type": "tool.completed",
                        "tool_call_id": tool_call_id,
                        "name": function_name,
                        "arguments": function_args or {},
                        "result": function_result,
                    },
                )

            def _run_handler_sync() -> Any:
                handler = chat_handler or _run_agent_chat
                return _call_chat_handler(
                    handler,
                    message,
                    session_id,
                    _on_stream_delta,
                    _on_reasoning_delta,
                    _on_tool_progress,
                    _on_tool_start,
                    _on_tool_complete,
                )

            async def _produce() -> None:
                try:
                    result = await asyncio.to_thread(_run_handler_sync)
                    result = await _maybe_await(result)
                except Exception as exc:
                    await queue.put({"type": "error", "content": str(exc)})
                    return

                if isinstance(result, dict):
                    await queue.put(result)
                else:
                    await queue.put({"type": "final", "content": result})

            producer = asyncio.create_task(_produce())
            while True:
                item = await queue.get()
                await ws.send_json(item)
                if item.get("type") in {"final", "error"}:
                    break
            await producer

    _mount_renderer(app, renderer_dist_path)

    return app
