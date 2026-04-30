from __future__ import annotations

import json
from fastapi.testclient import TestClient
import pytest

from local_api.app import create_local_api_app
from local_api.auth import generate_localhost_token
from local_api.ports import choose_local_api_port
from local_api.server import run_local_api


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_generate_localhost_token_is_non_empty_and_unique():
    token_a = generate_localhost_token()
    token_b = generate_localhost_token()

    assert token_a
    assert token_b
    assert token_a != token_b


def test_choose_local_api_port_prefers_default(monkeypatch):
    monkeypatch.setattr("local_api.ports._can_bind_port", lambda host, port: port == 37700)

    assert choose_local_api_port() == 37700


def test_choose_local_api_port_falls_back_sequentially(monkeypatch):
    monkeypatch.setattr("local_api.ports._can_bind_port", lambda host, port: port == 37703)

    assert choose_local_api_port() == 37703


def test_choose_local_api_port_raises_when_all_ports_busy(monkeypatch):
    monkeypatch.setattr("local_api.ports._can_bind_port", lambda host, port: False)

    with pytest.raises(RuntimeError, match="37700-37710"):
        choose_local_api_port()


def test_status_requires_bearer_token(monkeypatch):
    token = "test-token"
    monkeypatch.setattr("local_api.app._get_local_api_version", lambda: ("0.0-test", "2026.01.01"))
    monkeypatch.setattr(
        "local_api.app._get_local_api_paths",
        lambda: {
            "hermes_home": "/tmp/hermes-home",
            "config_path": "/tmp/hermes-home/config.yaml",
            "env_path": "/tmp/hermes-home/.env",
        },
    )
    monkeypatch.setattr("local_api.app._count_sessions", lambda: 0)
    monkeypatch.setattr(
        "local_api.app._count_skills",
        lambda: {"skills_count": 0, "enabled_skills": 0, "disabled_skills": 0},
    )
    client = TestClient(create_local_api_app(localhost_token=token))
    client.app.state.bound_host = "127.0.0.1"
    client.app.state.bound_port = 37700

    assert client.get("/status").status_code == 401
    assert client.get("/status", headers=_auth_headers(token)).json() == {
        "status": "ok",
        "service": "hermes-local-api",
        "version": "0.0-test",
        "release_date": "2026.01.01",
        "hermes_home": "/tmp/hermes-home",
        "config_path": "/tmp/hermes-home/config.yaml",
        "env_path": "/tmp/hermes-home/.env",
        "bound_host": "127.0.0.1",
        "bound_port": 37700,
        "session_count": 0,
        "skills_count": 0,
        "enabled_skills": 0,
        "disabled_skills": 0,
        "transport": {"chat": "websocket"},
        "auth": {"type": "bearer"},
    }


def test_status_returns_provider_payload():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            status_provider=lambda: {"status": "degraded", "reason": "booting"},
        )
    )

    response = client.get("/status", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"status": "degraded", "reason": "booting"}


def test_local_api_serves_renderer_index_when_dist_is_configured(tmp_path):
    token = "test-token"
    dist = tmp_path / "web_dist"
    dist.mkdir()
    (dist / "index.html").write_text("<!doctype html><html><body><div id='root'>desktop</div></body></html>", encoding="utf-8")
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            renderer_dist_path=dist,
        )
    )

    response = client.get("/")
    assert response.status_code == 200
    assert "desktop" in response.text


def test_local_api_serves_renderer_assets_from_dist(tmp_path):
    token = "test-token"
    dist = tmp_path / "web_dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><html><body>ok</body></html>", encoding="utf-8")
    (assets / "app.js").write_text("console.log('desktop');", encoding="utf-8")
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            renderer_dist_path=dist,
        )
    )

    response = client.get("/assets/app.js")
    assert response.status_code == 200
    assert "desktop" in response.text


def test_config_returns_provider_payload():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            config_provider=lambda: {"model": "gpt-test", "personality": "desktop"},
        )
    )

    response = client.get("/config", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"model": "gpt-test", "personality": "desktop"}


def test_config_defaults_endpoint_returns_default_config():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/config/defaults", headers=_auth_headers(token))
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, dict)
    assert "_config_version" in payload


def test_config_schema_endpoint_returns_dashboard_shape():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/config/schema", headers=_auth_headers(token))
    assert response.status_code == 200
    payload = response.json()
    assert "fields" in payload
    assert "category_order" in payload
    assert "model" in payload["fields"]
    assert isinstance(payload["category_order"], list)


def test_config_raw_endpoints_round_trip_yaml(monkeypatch, tmp_path):
    token = "test-token"
    config_path = tmp_path / "config.yaml"
    config_path.write_text("model: gpt-test\n", encoding="utf-8")
    monkeypatch.setattr("local_api.app._get_raw_config_path", lambda: config_path, raising=False)
    client = TestClient(create_local_api_app(localhost_token=token))

    get_response = client.get("/config/raw", headers=_auth_headers(token))
    assert get_response.status_code == 200
    assert get_response.json() == {"yaml": "model: gpt-test\n"}

    put_response = client.put(
        "/config/raw",
        headers=_auth_headers(token),
        json={"yaml_text": "model: gpt-4.1\n"},
    )
    assert put_response.status_code == 200
    assert put_response.json() == {"ok": True}
    assert config_path.read_text(encoding="utf-8") == "model: gpt-4.1\n"


def test_update_config_accepts_provider_payload():
    token = "test-token"
    calls: dict[str, object] = {}

    def update_config(payload: dict[str, object]) -> dict[str, object]:
        calls["payload"] = payload
        return {"ok": True, "saved": True}

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            config_update_handler=update_config,
        )
    )

    response = client.put(
        "/config",
        headers=_auth_headers(token),
        json={"model": "gpt-test", "personality": "desktop"},
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True, "saved": True}
    assert calls["payload"] == {"model": "gpt-test", "personality": "desktop"}


def test_chat_websocket_rejects_missing_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/chat"):
            pass
    assert exc.value.code == 4401


def test_chat_websocket_accepts_query_token():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            chat_handler=lambda message: f"query:{message}",
        )
    )

    with client.websocket_connect(f"/chat?token={token}") as ws:
        ws.send_json({"message": "hello"})
        assert ws.receive_json() == {"type": "final", "content": "query:hello"}


def test_chat_websocket_returns_handler_result():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            chat_handler=lambda message: f"echo:{message}",
        )
    )

    with client.websocket_connect("/chat", headers=_auth_headers(token)) as ws:
        ws.send_json({"message": "hello"})
        assert ws.receive_json() == {"type": "final", "content": "echo:hello"}


def test_config_defaults_to_raw_config(monkeypatch):
    token = "test-token"
    monkeypatch.setattr("local_api.app._read_raw_config", lambda: {"provider": "openai"})
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/config", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"provider": "openai"}


def test_update_config_defaults_to_saving_raw_mapping(monkeypatch):
    token = "test-token"
    saved: dict[str, object] = {}

    def fake_save_config(config: dict[str, object]) -> None:
        saved["config"] = config

    monkeypatch.setattr("local_api.app._save_raw_config", fake_save_config)
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.put(
        "/config",
        headers=_auth_headers(token),
        json={"model": "gpt-test", "features": {"desktop": True}},
    )
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "saved": True,
        "config": {"model": "gpt-test", "features": {"desktop": True}},
    }
    assert saved["config"] == {"model": "gpt-test", "features": {"desktop": True}}


def test_update_config_accepts_wrapped_config_payload(monkeypatch):
    token = "test-token"
    saved: dict[str, object] = {}

    monkeypatch.setattr("local_api.app._save_raw_config", lambda config: saved.setdefault("config", config))
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.put(
        "/config",
        headers=_auth_headers(token),
        json={"config": {"model": "gpt-test"}},
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert saved["config"] == {"model": "gpt-test"}


def test_update_config_rejects_non_mapping_payload():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.put("/config", headers=_auth_headers(token), json=["bad"])
    assert response.status_code == 400
    assert response.json() == {"detail": "Config payload must be a JSON object"}


def test_chat_websocket_defaults_to_aiagent(monkeypatch):
    token = "test-token"
    monkeypatch.setattr("local_api.app._run_agent_chat", lambda message: f"agent:{message}")
    client = TestClient(create_local_api_app(localhost_token=token))

    with client.websocket_connect("/chat", headers=_auth_headers(token)) as ws:
        ws.send_json({"message": "ping"})
        assert ws.receive_json() == {"type": "final", "content": "agent:ping"}


def test_chat_websocket_streams_deltas_before_final():
    token = "test-token"

    def handler(message: str, stream_callback=None):
        assert message == "stream me"
        assert stream_callback is not None
        stream_callback("hello")
        stream_callback(" world")
        return "hello world"

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            chat_handler=handler,
        )
    )

    with client.websocket_connect("/chat", headers=_auth_headers(token)) as ws:
        ws.send_json({"message": "stream me"})
        assert ws.receive_json() == {"type": "delta", "content": "hello"}
        assert ws.receive_json() == {"type": "delta", "content": " world"}
        assert ws.receive_json() == {"type": "final", "content": "hello world"}


def test_chat_websocket_streams_reasoning_and_tool_events():
    token = "test-token"

    def handler(
        message: str,
        stream_callback=None,
        reasoning_callback=None,
        tool_start_callback=None,
        tool_complete_callback=None,
    ):
        assert message == "explain and tool"
        reasoning_callback("thinking...")
        tool_start_callback("call_1", "web_search", {"q": "hermes"})
        stream_callback("answer")
        tool_complete_callback("call_1", "web_search", {"q": "hermes"}, '{"ok": true}')
        return "answer"

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            chat_handler=handler,
        )
    )

    with client.websocket_connect("/chat", headers=_auth_headers(token)) as ws:
        ws.send_json({"message": "explain and tool"})
        assert ws.receive_json() == {"type": "reasoning", "content": "thinking..."}
        assert ws.receive_json() == {
            "type": "tool.started",
            "tool_call_id": "call_1",
            "name": "web_search",
            "arguments": {"q": "hermes"},
        }
        assert ws.receive_json() == {"type": "delta", "content": "answer"}
        assert ws.receive_json() == {
            "type": "tool.completed",
            "tool_call_id": "call_1",
            "name": "web_search",
            "arguments": {"q": "hermes"},
            "result": '{"ok": true}',
        }
        assert ws.receive_json() == {"type": "final", "content": "answer"}


def test_chat_websocket_passes_session_id_to_handler():
    token = "test-token"
    calls: dict[str, object] = {}

    def chat_handler(message: str, session_id: str | None = None, **_: object) -> str:
        calls["message"] = message
        calls["session_id"] = session_id
        return "session-bound"

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            chat_handler=chat_handler,
        )
    )

    with client.websocket_connect("/chat", headers=_auth_headers(token)) as ws:
        ws.send_json({"message": "hello", "session_id": "sess-desktop-1"})
        assert ws.receive_json() == {"type": "final", "content": "session-bound"}

    assert calls == {
        "message": "hello",
        "session_id": "sess-desktop-1",
    }


def test_run_local_api_uses_port_fallback_and_starts_uvicorn(monkeypatch):
    token = "test-token"
    calls: dict[str, object] = {}

    monkeypatch.setattr("local_api.server.choose_local_api_port", lambda host="127.0.0.1": 37704)

    def fake_run(app, host, port, log_level):
        calls["app"] = app
        calls["host"] = host
        calls["port"] = port
        calls["log_level"] = log_level

    monkeypatch.setattr("local_api.server.uvicorn.run", fake_run)

    selected_port = run_local_api(localhost_token=token)

    assert selected_port == 37704
    assert calls["host"] == "127.0.0.1"
    assert calls["port"] == 37704
    assert calls["log_level"] == "warning"
    assert calls["app"].state.bound_host == "127.0.0.1"
    assert calls["app"].state.bound_port == 37704


def test_run_local_api_honors_explicit_port(monkeypatch):
    token = "test-token"
    calls: dict[str, object] = {}

    monkeypatch.setattr(
        "local_api.server.choose_local_api_port",
        lambda host="127.0.0.1": pytest.fail("choose_local_api_port should not be used"),
    )

    def fake_run(app, host, port, log_level):
        calls["app"] = app
        calls["host"] = host
        calls["port"] = port
        calls["log_level"] = log_level

    monkeypatch.setattr("local_api.server.uvicorn.run", fake_run)

    selected_port = run_local_api(localhost_token=token, port=37705)

    assert selected_port == 37705
    assert calls["host"] == "127.0.0.1"
    assert calls["port"] == 37705
    assert calls["log_level"] == "warning"
    assert calls["app"].state.bound_host == "127.0.0.1"
    assert calls["app"].state.bound_port == 37705


def test_run_local_api_rejects_non_loopback_host():
    with pytest.raises(SystemExit, match="Refusing to bind"):
        run_local_api(localhost_token="test-token", host="0.0.0.0")


def test_list_sessions_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.get("/session").status_code == 401


def test_list_sessions_returns_provider_data():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            session_list_provider=lambda limit=20, offset=0: {
                "sessions": [{"id": "s1", "title": "hello"}],
                "limit": limit,
                "offset": offset,
            },
        )
    )

    response = client.get("/session?limit=5&offset=2", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "sessions": [{"id": "s1", "title": "hello"}],
        "limit": 5,
        "offset": 2,
    }


def test_create_session_returns_new_session_id():
    token = "test-token"
    calls: dict[str, object] = {}

    def create_session(payload: dict[str, object]) -> dict[str, object]:
        calls["payload"] = payload
        return {"session_id": "sess-123", "source": "desktop"}

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            session_create_handler=create_session,
        )
    )

    response = client.post(
        "/session",
        headers=_auth_headers(token),
        json={"source": "desktop", "model": "gpt-test"},
    )
    assert response.status_code == 200
    assert response.json() == {"session_id": "sess-123", "source": "desktop"}
    assert calls["payload"] == {"source": "desktop", "model": "gpt-test"}


def test_dashboard_sessions_alias_returns_provider_data():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            session_list_provider=lambda limit=20, offset=0: {
                "sessions": [{"id": "s1", "title": "hello", "is_active": False}],
                "total": 1,
                "limit": limit,
                "offset": offset,
            },
        )
    )

    response = client.get("/sessions?limit=5&offset=2", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "sessions": [{"id": "s1", "title": "hello", "is_active": False}],
        "total": 1,
        "limit": 5,
        "offset": 2,
    }


def test_dashboard_sessions_messages_alias_uses_helper(monkeypatch):
    token = "test-token"
    monkeypatch.setattr(
        "local_api.app._get_session_messages",
        lambda session_id: {
            "session_id": session_id,
            "messages": [{"role": "user", "content": "hello"}],
        },
    )
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/sessions/sess-123/messages", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "session_id": "sess-123",
        "messages": [{"role": "user", "content": "hello"}],
    }


def test_dashboard_sessions_search_alias_uses_helper(monkeypatch):
    token = "test-token"
    monkeypatch.setattr(
        "local_api.app._search_sessions",
        lambda query, limit=20: {
            "results": [{"session_id": "sess-123", "snippet": ">>>hello<<< world"}],
        },
    )
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/sessions/search?q=hello", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "results": [{"session_id": "sess-123", "snippet": ">>>hello<<< world"}],
    }


def test_dashboard_sessions_delete_alias_uses_helper(monkeypatch):
    token = "test-token"
    calls: dict[str, object] = {}

    def fake_delete(session_id: str) -> dict[str, object]:
        calls["session_id"] = session_id
        return {"ok": True}

    monkeypatch.setattr("local_api.app._delete_session", fake_delete)
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.delete("/sessions/sess-123", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert calls["session_id"] == "sess-123"


def test_logs_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.get("/logs").status_code == 401


def test_logs_route_reads_filtered_lines(monkeypatch, tmp_path):
    token = "test-token"
    logs_dir = tmp_path / "logs"
    logs_dir.mkdir(parents=True)
    (logs_dir / "agent.log").write_text(
        "2026-04-29 10:00:00 INFO run_agent: boot ok\n"
        "2026-04-29 10:00:01 ERROR gateway.run: broken\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("hermes_constants.get_hermes_home", lambda: tmp_path)
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get(
        "/logs?file=agent&lines=20&level=ERROR&component=gateway",
        headers=_auth_headers(token),
    )
    assert response.status_code == 200
    assert response.json() == {
        "file": "agent",
        "lines": ["2026-04-29 10:00:01 ERROR gateway.run: broken\n"],
    }


def test_cron_routes_require_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.get("/cron/jobs").status_code == 401
    assert client.post("/cron/jobs").status_code == 401


def test_list_cron_jobs_route_uses_helper(monkeypatch):
    token = "test-token"
    monkeypatch.setattr(
        "local_api.app._list_cron_jobs",
        lambda: [{"id": "job-1", "prompt": "hello", "state": "scheduled"}],
    )
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/cron/jobs", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == [{"id": "job-1", "prompt": "hello", "state": "scheduled"}]


def test_create_cron_job_route_uses_helper(monkeypatch):
    token = "test-token"
    calls: dict[str, object] = {}

    def fake_create(payload: dict[str, object]) -> dict[str, object]:
        calls["payload"] = payload
        return {"id": "job-1", "prompt": "hello", "state": "scheduled"}

    monkeypatch.setattr("local_api.app._create_cron_job", fake_create)
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post(
        "/cron/jobs",
        headers=_auth_headers(token),
        json={"prompt": "hello", "schedule": "every 5m", "deliver": "local"},
    )
    assert response.status_code == 200
    assert response.json() == {"id": "job-1", "prompt": "hello", "state": "scheduled"}
    assert calls["payload"] == {
        "prompt": "hello",
        "schedule": "every 5m",
        "deliver": "local",
    }


@pytest.mark.parametrize(
    ("path", "helper_name"),
    [
        ("/cron/jobs/job-1/pause", "_pause_cron_job"),
        ("/cron/jobs/job-1/resume", "_resume_cron_job"),
        ("/cron/jobs/job-1/trigger", "_trigger_cron_job"),
    ],
)
def test_cron_mutation_routes_return_ok(monkeypatch, path: str, helper_name: str):
    token = "test-token"
    calls: dict[str, object] = {}

    def fake_helper(job_id: str) -> dict[str, object]:
        calls["job_id"] = job_id
        return {"ok": True}

    monkeypatch.setattr(f"local_api.app.{helper_name}", fake_helper)
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post(path, headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert calls["job_id"] == "job-1"


def test_delete_cron_job_route_returns_ok(monkeypatch):
    token = "test-token"
    calls: dict[str, object] = {}

    def fake_delete(job_id: str) -> dict[str, object]:
        calls["job_id"] = job_id
        return {"ok": True}

    monkeypatch.setattr("local_api.app._delete_cron_job", fake_delete)
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.delete("/cron/jobs/job-1", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert calls["job_id"] == "job-1"


def test_list_tools_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.get("/tools").status_code == 401


def test_list_toolsets_alias_returns_dashboard_shape():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            tool_list_provider=lambda platform="cli": {
                "platform": platform,
                "enabled_toolsets": ["web"],
                "tools": ["web_search"],
                "toolsets": [
                    {
                        "name": "web",
                        "label": "Web",
                        "description": "search the web",
                        "enabled": True,
                        "available": True,
                        "tools": ["web_search"],
                        "requirements": [],
                    }
                ],
            },
        )
    )

    response = client.get("/tools/toolsets", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == [
        {
            "name": "web",
            "label": "Web",
            "description": "search the web",
            "enabled": True,
            "available": True,
            "tools": ["web_search"],
            "requirements": [],
        }
    ]


def test_list_tools_returns_provider_data():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            tool_list_provider=lambda platform="cli": {
                "platform": platform,
                "enabled_toolsets": ["web"],
                "tools": ["web_search"],
                "toolsets": [
                    {
                        "name": "web",
                        "label": "Web",
                        "description": "search the web",
                        "enabled": True,
                        "available": True,
                        "tools": ["web_search"],
                        "requirements": [],
                    }
                ],
            },
        )
    )

    response = client.get("/tools?platform=cli", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "platform": "cli",
        "enabled_toolsets": ["web"],
        "tools": ["web_search"],
        "toolsets": [
            {
                "name": "web",
                "label": "Web",
                "description": "search the web",
                "enabled": True,
                "available": True,
                "tools": ["web_search"],
                "requirements": [],
            }
        ],
    }


def test_update_tools_accepts_enabled_toolsets_payload():
    token = "test-token"
    calls: dict[str, object] = {}

    def update_tools(payload: dict[str, object]) -> dict[str, object]:
        calls["payload"] = payload
        return {
            "platform": "cli",
            "enabled_toolsets": ["web", "memory"],
            "tools": ["memory", "web_search"],
            "toolsets": [],
        }

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            tool_update_handler=update_tools,
        )
    )

    response = client.post(
        "/tools",
        headers=_auth_headers(token),
        json={"platform": "cli", "enabled_toolsets": ["web", "memory"]},
    )
    assert response.status_code == 200
    assert response.json() == {
        "platform": "cli",
        "enabled_toolsets": ["web", "memory"],
        "tools": ["memory", "web_search"],
        "toolsets": [],
    }
    assert calls["payload"] == {"platform": "cli", "enabled_toolsets": ["web", "memory"]}


def test_list_tools_defaults_to_live_tool_registry(monkeypatch):
    token = "test-token"
    import hermes_cli.tools_config as tools_config_mod
    import model_tools as model_tools_mod
    import toolsets as toolsets_mod

    monkeypatch.setattr("local_api.app._read_raw_config", lambda: {"platform_toolsets": {"cli": ["web"]}})
    monkeypatch.setattr(tools_config_mod, "_get_platform_tools", lambda config, platform: {"web"})
    monkeypatch.setattr(
        tools_config_mod,
        "_get_effective_configurable_toolsets",
        lambda: [
            ("web", "Web", "search the web"),
            ("memory", "Memory", "store context"),
        ],
    )
    monkeypatch.setattr(
        model_tools_mod,
        "get_available_toolsets",
        lambda: {
            "web": {"available": True, "requirements": ["OPENAI_API_KEY"]},
            "memory": {"available": False, "requirements": []},
        },
    )
    monkeypatch.setattr(
        model_tools_mod,
        "get_tool_definitions",
        lambda enabled_toolsets=None, quiet_mode=False: [
            {"type": "function", "function": {"name": "web_search"}}
        ],
    )
    monkeypatch.setattr(
        toolsets_mod,
        "resolve_toolset",
        lambda name: ["web_search"] if name == "web" else ["memory"],
    )

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/tools", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "platform": "cli",
        "enabled_toolsets": ["web"],
        "tools": ["web_search"],
        "toolsets": [
            {
                "name": "web",
                "label": "Web",
                "description": "search the web",
                "enabled": True,
                "available": True,
                "tools": ["web_search"],
                "requirements": ["OPENAI_API_KEY"],
            },
            {
                "name": "memory",
                "label": "Memory",
                "description": "store context",
                "enabled": False,
                "available": False,
                "tools": ["memory"],
                "requirements": [],
            },
        ],
    }


def test_update_tools_defaults_to_saving_platform_toolsets(monkeypatch):
    token = "test-token"
    import hermes_cli.tools_config as tools_config_mod

    saved: dict[str, object] = {}

    monkeypatch.setattr("local_api.app._read_raw_config", lambda: {"platform_toolsets": {"cli": ["web"]}})
    monkeypatch.setattr(
        tools_config_mod,
        "_get_effective_configurable_toolsets",
        lambda: [
            ("web", "Web", "search the web"),
            ("memory", "Memory", "store context"),
        ],
    )
    monkeypatch.setattr(tools_config_mod, "_get_plugin_toolset_keys", lambda: set())

    def fake_save_platform_tools(config: dict[str, object], platform: str, enabled_toolset_keys: set[str]) -> None:
        saved["config"] = config
        saved["platform"] = platform
        saved["enabled_toolset_keys"] = enabled_toolset_keys

    monkeypatch.setattr(tools_config_mod, "_save_platform_tools", fake_save_platform_tools)
    monkeypatch.setattr(
        "local_api.app._list_tools",
        lambda platform="cli": {
            "platform": platform,
            "enabled_toolsets": ["memory"],
            "tools": ["memory"],
            "toolsets": [],
        },
    )

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post(
        "/tools",
        headers=_auth_headers(token),
        json={"platform": "cli", "enabled_toolsets": ["memory"]},
    )
    assert response.status_code == 200
    assert response.json() == {
        "platform": "cli",
        "enabled_toolsets": ["memory"],
        "tools": ["memory"],
        "toolsets": [],
    }
    assert saved["config"] == {"platform_toolsets": {"cli": ["web"]}}
    assert saved["platform"] == "cli"
    assert saved["enabled_toolset_keys"] == {"memory"}


def test_list_skills_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.get("/skills").status_code == 401


def test_list_skills_returns_provider_data():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            skill_list_provider=lambda: {
                "skills": [
                    {
                        "name": "writing-plans",
                        "category": "productivity",
                        "description": "write implementation plans",
                        "enabled": True,
                    }
                ],
                "count": 1,
            },
        )
    )

    response = client.get("/skills", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "skills": [
            {
                "name": "writing-plans",
                "category": "productivity",
                "description": "write implementation plans",
                "enabled": True,
            }
        ],
        "count": 1,
    }


def test_toggle_skill_returns_provider_data():
    token = "test-token"
    calls: dict[str, object] = {}

    def toggle_skill(payload: dict[str, object]) -> dict[str, object]:
        calls["payload"] = payload
        return {"ok": True, "name": "writing-plans", "enabled": False}

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            skill_toggle_handler=toggle_skill,
        )
    )

    response = client.put(
        "/skills/toggle",
        headers=_auth_headers(token),
        json={"name": "writing-plans", "enabled": False},
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True, "name": "writing-plans", "enabled": False}
    assert calls["payload"] == {"name": "writing-plans", "enabled": False}


def test_install_skill_returns_provider_data():
    token = "test-token"
    calls: dict[str, object] = {}

    def install_skill(payload: dict[str, object]) -> dict[str, object]:
        calls["payload"] = payload
        return {"ok": True, "identifier": "official/productivity/writing-plans", "installed": "writing-plans"}

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            skill_install_handler=install_skill,
        )
    )

    response = client.post(
        "/skills/install",
        headers=_auth_headers(token),
        json={"identifier": "official/productivity/writing-plans", "category": "productivity"},
    )
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "identifier": "official/productivity/writing-plans",
        "installed": "writing-plans",
    }
    assert calls["payload"] == {
        "identifier": "official/productivity/writing-plans",
        "category": "productivity",
    }


def test_delete_skill_returns_provider_data():
    token = "test-token"
    calls: dict[str, object] = {}

    def delete_skill(name: str) -> dict[str, object]:
        calls["name"] = name
        return {"ok": True, "name": name, "deleted": True}

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            skill_delete_handler=delete_skill,
        )
    )

    response = client.delete("/skills/writing-plans", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"ok": True, "name": "writing-plans", "deleted": True}
    assert calls["name"] == "writing-plans"


def test_list_skills_defaults_to_installed_skills(monkeypatch):
    token = "test-token"
    import hermes_cli.skills_config as skills_config_mod
    import tools.skills_tool as skills_tool_mod

    monkeypatch.setattr("local_api.app._read_raw_config", lambda: {"skills": {"disabled": ["skill-b"]}})
    monkeypatch.setattr(skills_config_mod, "get_disabled_skills", lambda config, platform=None: {"skill-b"})
    monkeypatch.setattr(
        skills_tool_mod,
        "_find_all_skills",
        lambda skip_disabled=True: [
            {"name": "skill-a", "category": "general", "description": "A"},
            {"name": "skill-b", "category": "general", "description": "B"},
        ],
    )

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/skills", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "skills": [
            {"name": "skill-a", "category": "general", "description": "A", "enabled": True},
            {"name": "skill-b", "category": "general", "description": "B", "enabled": False},
        ],
        "count": 2,
    }


def test_toggle_skill_defaults_to_saving_disabled_skills(monkeypatch):
    token = "test-token"
    import hermes_cli.skills_config as skills_config_mod

    saved: dict[str, object] = {}

    monkeypatch.setattr("local_api.app._read_raw_config", lambda: {"skills": {"disabled": ["skill-b"]}})
    monkeypatch.setattr(skills_config_mod, "get_disabled_skills", lambda config, platform=None: {"skill-b"})

    def fake_save_disabled_skills(config: dict[str, object], disabled: set[str], platform=None) -> None:
        saved["config"] = config
        saved["disabled"] = disabled
        saved["platform"] = platform

    monkeypatch.setattr(skills_config_mod, "save_disabled_skills", fake_save_disabled_skills)

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.put(
        "/skills/toggle",
        headers=_auth_headers(token),
        json={"name": "skill-b", "enabled": True},
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True, "name": "skill-b", "enabled": True}
    assert saved["config"] == {"skills": {"disabled": ["skill-b"]}}
    assert saved["disabled"] == set()
    assert saved["platform"] is None


def test_sync_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.post("/sync").status_code == 401


def test_sync_returns_provider_payload():
    token = "test-token"
    calls: dict[str, object] = {}

    def sync_handler(payload: dict[str, object]) -> dict[str, object]:
        calls["payload"] = payload
        return {"ok": True, "status": "synced", "models": 3}

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            sync_handler=sync_handler,
        )
    )

    response = client.post(
        "/sync",
        headers=_auth_headers(token),
        json={"trigger": "manual"},
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True, "status": "synced", "models": 3}
    assert calls["payload"] == {"trigger": "manual"}


def test_sync_defaults_to_offline_placeholder(monkeypatch):
    token = "test-token"
    monkeypatch.setattr("local_api.app._now_iso", lambda: "2026-04-28T00:00:00+00:00")
    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post("/sync", headers=_auth_headers(token), json={"trigger": "manual"})
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "status": "not_configured",
        "mode": "offline",
        "synced": False,
        "trigger": "manual",
        "updated_at": "2026-04-28T00:00:00+00:00",
        "message": "Cloud sync is not configured yet in the local desktop API.",
    }


def test_sync_persists_cloud_config_and_calls_remote(monkeypatch, tmp_path):
    token = "test-token"
    cloud_path = tmp_path / "config" / "cloud.json"
    status_path = tmp_path / "config" / "cloud-sync-status.json"
    models_cache_path = tmp_path / "config" / "cloud-models.json"
    skills_cache_path = tmp_path / "config" / "cloud-skills.json"
    config_cache_path = tmp_path / "config" / "cloud-remote-config.json"
    calls: dict[str, object] = {}

    monkeypatch.setattr("local_api.app._get_cloud_config_path", lambda: cloud_path)
    monkeypatch.setattr("local_api.app._get_cloud_status_path", lambda: status_path)
    monkeypatch.setattr("local_api.app._get_cloud_models_cache_path", lambda: models_cache_path)
    monkeypatch.setattr("local_api.app._get_cloud_skills_cache_path", lambda: skills_cache_path)
    monkeypatch.setattr("local_api.app._get_cloud_remote_config_cache_path", lambda: config_cache_path)
    monkeypatch.setattr("local_api.app._now_iso", lambda: "2026-04-28T00:00:00+00:00")
    monkeypatch.setattr("local_api.app._get_local_api_version", lambda: ("0.0-test", "2026.01.01"))

    def fake_remote_sync(*, sync_endpoint: str, jwt: str, payload: dict[str, object], timeout: float = 20.0) -> dict[str, object]:
        calls["sync_endpoint"] = sync_endpoint
        calls["jwt"] = jwt
        calls["payload"] = payload
        return {
            "models": ["gpt-1"],
            "skills": ["writing-plans"],
            "config": {"default_model": "gpt-1"},
        }

    monkeypatch.setattr("local_api.app._post_remote_sync", fake_remote_sync)

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post(
        "/sync",
        headers=_auth_headers(token),
        json={
            "trigger": "manual",
            "cloud_url": "https://rsy.example.com",
            "jwt": "jwt-token",
            "tenant_id": "tenant-1",
        },
    )
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "status": "synced",
        "mode": "remote",
        "synced": True,
        "trigger": "manual",
        "cloud_url": "https://rsy.example.com",
        "sync_endpoint": "https://rsy.example.com/sync",
        "tenant_id": "tenant-1",
        "auth_type": "jwt",
        "cloud_config_path": str(cloud_path),
        "updated_at": "2026-04-28T00:00:00+00:00",
        "remote": {
            "models": ["gpt-1"],
            "skills": ["writing-plans"],
            "config": {"default_model": "gpt-1"},
        },
        "cache_paths": {
            "models": str(models_cache_path),
            "skills": str(skills_cache_path),
            "config": str(config_cache_path),
        },
        "message": "Cloud sync completed.",
    }
    assert calls["sync_endpoint"] == "https://rsy.example.com/sync"
    assert calls["jwt"] == "jwt-token"
    assert calls["payload"] == {
        "trigger": "manual",
        "tenant_id": "tenant-1",
        "client": "hermes-local-api",
        "version": "0.0-test",
    }
    assert cloud_path.exists()
    assert cloud_path.read_text() == (
        '{\n'
        '  "cloud_url": "https://rsy.example.com",\n'
        '  "jwt": "jwt-token",\n'
        '  "tenant_id": "tenant-1"\n'
        '}'
    )
    assert status_path.exists()
    assert models_cache_path.exists()
    assert skills_cache_path.exists()
    assert config_cache_path.exists()
    assert json.loads(models_cache_path.read_text()) == {
        "models": ["gpt-1"],
        "updated_at": "2026-04-28T00:00:00+00:00",
        "source": "https://rsy.example.com/sync",
    }
    assert json.loads(skills_cache_path.read_text()) == {
        "skills": ["writing-plans"],
        "updated_at": "2026-04-28T00:00:00+00:00",
        "source": "https://rsy.example.com/sync",
    }
    assert json.loads(config_cache_path.read_text()) == {
        "config": {"default_model": "gpt-1"},
        "updated_at": "2026-04-28T00:00:00+00:00",
        "source": "https://rsy.example.com/sync",
    }


def test_sync_uses_existing_cloud_config_when_present(monkeypatch, tmp_path):
    token = "test-token"
    cloud_path = tmp_path / "config" / "cloud.json"
    status_path = tmp_path / "config" / "cloud-sync-status.json"
    cloud_path.parent.mkdir(parents=True, exist_ok=True)
    cloud_path.write_text(
        '{\n'
        '  "cloud_url": "https://persisted.example.com",\n'
        '  "jwt": "persisted-jwt",\n'
        '  "tenant_id": "tenant-persisted"\n'
        '}'
    )

    monkeypatch.setattr("local_api.app._get_cloud_config_path", lambda: cloud_path)
    monkeypatch.setattr("local_api.app._get_cloud_status_path", lambda: status_path)
    monkeypatch.setattr("local_api.app._now_iso", lambda: "2026-04-28T00:00:00+00:00")
    monkeypatch.setattr(
        "local_api.app._post_remote_sync",
        lambda **kwargs: {"models": ["persisted-model"], "skills": []},
    )

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post("/sync", headers=_auth_headers(token), json={"trigger": "startup"})
    assert response.status_code == 200
    assert response.json()["status"] == "synced"
    assert response.json()["cloud_url"] == "https://persisted.example.com"
    assert response.json()["sync_endpoint"] == "https://persisted.example.com/sync"
    assert response.json()["tenant_id"] == "tenant-persisted"


def test_sync_returns_failure_payload_and_persists_status(monkeypatch, tmp_path):
    token = "test-token"
    cloud_path = tmp_path / "config" / "cloud.json"
    status_path = tmp_path / "config" / "cloud-sync-status.json"

    monkeypatch.setattr("local_api.app._get_cloud_config_path", lambda: cloud_path)
    monkeypatch.setattr("local_api.app._get_cloud_status_path", lambda: status_path)
    monkeypatch.setattr("local_api.app._now_iso", lambda: "2026-04-28T00:00:00+00:00")
    monkeypatch.setattr("local_api.app._get_local_api_version", lambda: ("0.0-test", "2026.01.01"))

    def fail_remote_sync(**kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr("local_api.app._post_remote_sync", fail_remote_sync)

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post(
        "/sync",
        headers=_auth_headers(token),
        json={"cloud_url": "https://rsy.example.com", "jwt": "jwt-token"},
    )
    assert response.status_code == 200
    assert response.json() == {
        "ok": False,
        "status": "sync_failed",
        "mode": "remote",
        "synced": False,
        "trigger": "manual",
        "cloud_url": "https://rsy.example.com",
        "sync_endpoint": "https://rsy.example.com/sync",
        "tenant_id": "",
        "auth_type": "jwt",
        "cloud_config_path": str(cloud_path),
        "updated_at": "2026-04-28T00:00:00+00:00",
        "error": "network down",
        "message": "Cloud sync request failed.",
    }
    assert status_path.exists()


def test_sync_status_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.get("/sync/status").status_code == 401


def test_sync_status_returns_provider_payload():
    token = "test-token"
    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            sync_status_provider=lambda: {"ok": True, "status": "custom"},
        )
    )

    response = client.get("/sync/status", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"ok": True, "status": "custom"}


def test_sync_status_returns_persisted_status(monkeypatch, tmp_path):
    token = "test-token"
    status_path = tmp_path / "config" / "cloud-sync-status.json"
    status_path.parent.mkdir(parents=True, exist_ok=True)
    status_path.write_text('{"ok": true, "status": "synced", "updated_at": "2026-04-28T00:00:00+00:00"}')

    monkeypatch.setattr("local_api.app._get_cloud_status_path", lambda: status_path)

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/sync/status", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "status": "synced",
        "updated_at": "2026-04-28T00:00:00+00:00",
    }


def test_sync_status_derives_ready_state_from_cloud_config(monkeypatch, tmp_path):
    token = "test-token"
    cloud_path = tmp_path / "config" / "cloud.json"
    cloud_path.parent.mkdir(parents=True, exist_ok=True)
    cloud_path.write_text(
        '{\n'
        '  "cloud_url": "https://persisted.example.com",\n'
        '  "jwt": "persisted-jwt",\n'
        '  "tenant_id": "tenant-persisted"\n'
        '}'
    )
    monkeypatch.setattr("local_api.app._get_cloud_config_path", lambda: cloud_path)
    monkeypatch.setattr("local_api.app._get_cloud_status_path", lambda: tmp_path / "config" / "cloud-sync-status.json")

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/sync/status", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "status": "ready",
        "mode": "remote",
        "synced": False,
        "cloud_url": "https://persisted.example.com",
        "sync_endpoint": "https://persisted.example.com/sync",
        "tenant_id": "tenant-persisted",
        "auth_type": "jwt",
        "cloud_config_path": str(cloud_path),
        "message": "Cloud sync is configured and ready.",
    }


def test_sync_models_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.get("/sync/models").status_code == 401


def test_sync_models_returns_cached_models_and_effective_selection(monkeypatch, tmp_path):
    token = "test-token"
    models_cache_path = tmp_path / "config" / "cloud-models.json"
    config_cache_path = tmp_path / "config" / "cloud-remote-config.json"
    models_cache_path.parent.mkdir(parents=True, exist_ok=True)
    models_cache_path.write_text(
        json.dumps(
            {
                "models": ["gpt-5.4", "gpt-5.5"],
                "updated_at": "2026-04-28T00:00:00+00:00",
                "source": "https://rsy.example.com/sync",
            }
        )
    )
    config_cache_path.write_text(
        json.dumps(
            {
                "config": {
                    "default_model": "gpt-5.5",
                    "provider": "openai",
                    "model_context_length": 256000,
                },
                "updated_at": "2026-04-28T00:00:00+00:00",
                "source": "https://rsy.example.com/sync",
            }
        )
    )
    monkeypatch.setattr("local_api.app._get_cloud_models_cache_path", lambda: models_cache_path)
    monkeypatch.setattr("local_api.app._get_cloud_remote_config_cache_path", lambda: config_cache_path)
    monkeypatch.setattr(
        "local_api.app._read_raw_config",
        lambda: {"model": {"default": "local-model", "provider": "anthropic"}},
    )

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.get("/sync/models", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "models": ["gpt-5.4", "gpt-5.5"],
        "remote_config": {
            "default_model": "gpt-5.5",
            "provider": "openai",
            "model_context_length": 256000,
        },
        "effective_model": {
            "model": "gpt-5.5",
            "provider": "openai",
            "base_url": "",
            "model_context_length": 256000,
        },
        "cache_paths": {
            "models": str(models_cache_path),
            "config": str(config_cache_path),
        },
        "cache_state": {
            "models": {
                "updated_at": "2026-04-28T00:00:00+00:00",
                "source": "https://rsy.example.com/sync",
            },
            "config": {
                "updated_at": "2026-04-28T00:00:00+00:00",
                "source": "https://rsy.example.com/sync",
            },
        },
    }


def test_sync_apply_skills_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.post("/sync/apply-skills").status_code == 401


def test_sync_apply_skills_defaults_to_dry_run_plan(monkeypatch, tmp_path):
    token = "test-token"
    skills_cache_path = tmp_path / "config" / "cloud-skills.json"
    skills_cache_path.parent.mkdir(parents=True, exist_ok=True)
    skills_cache_path.write_text(
        json.dumps(
            {
                "skills": [
                    "writing-plans",
                    {
                        "name": "frontend-design",
                        "identifier": "skills-sh/anthropics/skills/frontend-design",
                        "enabled": True,
                    },
                ],
                "updated_at": "2026-04-28T00:00:00+00:00",
                "source": "https://rsy.example.com/sync",
            }
        )
    )
    monkeypatch.setattr("local_api.app._get_cloud_skills_cache_path", lambda: skills_cache_path)
    monkeypatch.setattr(
        "local_api.app._list_skills",
        lambda: {"skills": [{"name": "frontend-design", "enabled": False}], "count": 1},
    )

    install_calls: list[dict[str, object]] = []
    toggle_calls: list[dict[str, object]] = []
    monkeypatch.setattr("local_api.app._install_skill", lambda payload: install_calls.append(payload) or {"ok": True})
    monkeypatch.setattr("local_api.app._toggle_skill", lambda payload: toggle_calls.append(payload) or {"ok": True})

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post("/sync/apply-skills", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "dry_run": True,
        "planned": [
            {
                "name": "writing-plans",
                "identifier": "writing-plans",
                "action": "install",
                "enabled": True,
            },
            {
                "name": "frontend-design",
                "identifier": "skills-sh/anthropics/skills/frontend-design",
                "action": "enable",
                "enabled": True,
            },
        ],
        "applied": [],
        "failed": [],
        "source": "https://rsy.example.com/sync",
        "updated_at": "2026-04-28T00:00:00+00:00",
        "cache_path": str(skills_cache_path),
    }
    assert install_calls == []
    assert toggle_calls == []


def test_sync_apply_skills_installs_and_toggles_from_cache(monkeypatch, tmp_path):
    token = "test-token"
    skills_cache_path = tmp_path / "config" / "cloud-skills.json"
    skills_cache_path.parent.mkdir(parents=True, exist_ok=True)
    skills_cache_path.write_text(
        json.dumps(
            {
                "skills": [
                    {
                        "name": "writing-plans",
                        "identifier": "official/productivity/writing-plans",
                    },
                    {
                        "name": "frontend-design",
                        "identifier": "skills-sh/anthropics/skills/frontend-design",
                        "enabled": True,
                    },
                ]
            }
        )
    )
    monkeypatch.setattr("local_api.app._get_cloud_skills_cache_path", lambda: skills_cache_path)
    monkeypatch.setattr(
        "local_api.app._list_skills",
        lambda: {"skills": [{"name": "frontend-design", "enabled": False}], "count": 1},
    )

    install_calls: list[dict[str, object]] = []
    toggle_calls: list[dict[str, object]] = []

    def fake_install(payload: dict[str, object]) -> dict[str, object]:
        install_calls.append(payload)
        return {"ok": True, "installed": "writing-plans"}

    def fake_toggle(payload: dict[str, object]) -> dict[str, object]:
        toggle_calls.append(payload)
        return {"ok": True, "name": "frontend-design", "enabled": True}

    monkeypatch.setattr("local_api.app._install_skill", fake_install)
    monkeypatch.setattr("local_api.app._toggle_skill", fake_toggle)

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post(
        "/sync/apply-skills",
        headers=_auth_headers(token),
        json={"dry_run": False},
    )
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "dry_run": False,
        "planned": [
            {
                "name": "writing-plans",
                "identifier": "official/productivity/writing-plans",
                "action": "install",
                "enabled": True,
            },
            {
                "name": "frontend-design",
                "identifier": "skills-sh/anthropics/skills/frontend-design",
                "action": "enable",
                "enabled": True,
            },
        ],
        "applied": [
            {
                "name": "writing-plans",
                "identifier": "official/productivity/writing-plans",
                "action": "install",
                "enabled": True,
            },
            {
                "name": "frontend-design",
                "identifier": "skills-sh/anthropics/skills/frontend-design",
                "action": "enable",
                "enabled": True,
            },
        ],
        "failed": [],
        "source": "",
        "updated_at": "",
        "cache_path": str(skills_cache_path),
    }
    assert install_calls == [{"identifier": "official/productivity/writing-plans", "category": "", "force": False}]
    assert toggle_calls == [{"name": "frontend-design", "enabled": True}]


def test_sync_apply_config_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.post("/sync/apply-config").status_code == 401


def test_sync_apply_config_merges_cached_remote_config_and_saves_raw(monkeypatch, tmp_path):
    token = "test-token"
    config_cache_path = tmp_path / "config" / "cloud-remote-config.json"
    config_cache_path.parent.mkdir(parents=True, exist_ok=True)
    config_cache_path.write_text(
        json.dumps(
            {
                "config": {
                    "default_model": "gpt-5.5",
                    "provider": "openai",
                    "base_url": "https://api.openai.com/v1",
                    "api_mode": "responses",
                    "model_context_length": 256000,
                    "personality": "cloud",
                },
                "updated_at": "2026-04-28T00:00:00+00:00",
                "source": "https://rsy.example.com/sync",
            }
        )
    )
    saved: dict[str, object] = {}
    monkeypatch.setattr(
        "local_api.app._get_cloud_remote_config_cache_path",
        lambda: config_cache_path,
    )
    monkeypatch.setattr(
        "local_api.app._read_raw_config",
        lambda: {
            "model": {
                "default": "local-model",
                "provider": "anthropic",
                "base_url": "https://local.example.com/v1",
                "api_mode": "chat_completions",
                "context_length": 128000,
            },
            "personality": "local",
            "tools": {"web": True},
        },
    )
    monkeypatch.setattr(
        "local_api.app._save_raw_config",
        lambda config: saved.setdefault("config", config),
    )

    client = TestClient(create_local_api_app(localhost_token=token))

    response = client.post("/sync/apply-config", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {
        "ok": True,
        "applied": True,
        "applied_keys": ["model", "personality"],
        "remote_config": {
            "default_model": "gpt-5.5",
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "api_mode": "responses",
            "model_context_length": 256000,
            "personality": "cloud",
        },
        "config": {
            "model": {
                "default": "gpt-5.5",
                "provider": "openai",
                "base_url": "https://api.openai.com/v1",
                "api_mode": "responses",
                "context_length": 256000,
            },
            "personality": "cloud",
            "tools": {"web": True},
        },
        "cache_path": str(config_cache_path),
    }
    assert saved["config"] == {
        "model": {
            "default": "gpt-5.5",
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "api_mode": "responses",
            "context_length": 256000,
        },
        "personality": "cloud",
        "tools": {"web": True},
    }


def test_sync_config_requires_token():
    token = "test-token"
    client = TestClient(create_local_api_app(localhost_token=token))

    assert client.get("/sync/config").status_code == 401
    assert client.put("/sync/config", json={}).status_code == 401


def test_sync_config_returns_provider_payload():
    token = "test-token"
    calls: dict[str, object] = {}

    def update_sync_config(payload: dict[str, object]) -> dict[str, object]:
        calls["payload"] = payload
        return {"ok": True, "cloud_url": "https://custom.example.com"}

    client = TestClient(
        create_local_api_app(
            localhost_token=token,
            sync_config_provider=lambda: {"cloud_url": "https://read.example.com"},
            sync_config_update_handler=update_sync_config,
        )
    )

    response = client.get("/sync/config", headers=_auth_headers(token))
    assert response.status_code == 200
    assert response.json() == {"cloud_url": "https://read.example.com"}

    response = client.put(
        "/sync/config",
        headers=_auth_headers(token),
        json={"cloud_url": "https://custom.example.com"},
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True, "cloud_url": "https://custom.example.com"}
    assert calls["payload"] == {"cloud_url": "https://custom.example.com"}


def test_sync_config_defaults_to_read_and_write_cloud_json(monkeypatch, tmp_path):
    token = "test-token"
    cloud_path = tmp_path / "config" / "cloud.json"
    monkeypatch.setattr("local_api.app._get_cloud_config_path", lambda: cloud_path)

    client = TestClient(create_local_api_app(localhost_token=token))

    put_response = client.put(
        "/sync/config",
        headers=_auth_headers(token),
        json={"cloud_url": "https://rsy.example.com", "tenant_id": "tenant-1"},
    )
    assert put_response.status_code == 200
    assert put_response.json() == {
        "ok": True,
        "saved": True,
        "config": {
            "cloud_url": "https://rsy.example.com",
            "tenant_id": "tenant-1",
        },
        "cloud_config_path": str(cloud_path),
    }

    get_response = client.get("/sync/config", headers=_auth_headers(token))
    assert get_response.status_code == 200
    assert get_response.json() == {
        "cloud_url": "https://rsy.example.com",
        "tenant_id": "tenant-1",
        "cloud_config_path": str(cloud_path),
    }
