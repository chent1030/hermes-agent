from pathlib import Path


def test_preload_exposes_desktop_runtime_contract():
    src = Path("desktop/preload.js").read_text(encoding="utf-8")

    assert "contextBridge.exposeInMainWorld" in src
    assert "__HERMES_DESKTOP__" in src
    assert "desktop:get-backend-info" in src


def test_renderer_has_desktop_runtime_helper():
    src = Path("web/src/lib/desktop.ts").read_text(encoding="utf-8")

    assert "getDesktopBackendInfo" in src
    assert "window.__HERMES_DESKTOP__" in src


def test_renderer_uses_hash_router_for_desktop_runtime():
    src = Path("web/src/main.tsx").read_text(encoding="utf-8")

    assert "HashRouter" in src
    assert "isDesktopRuntime()" in src


def test_vite_build_uses_relative_base_for_file_renderer():
    src = Path("web/vite.config.ts").read_text(encoding="utf-8")

    assert 'base: "./"' in src


def test_api_layer_supports_local_api_mode():
    src = Path("web/src/lib/api.ts").read_text(encoding="utf-8")

    assert "getSyncModels" in src
    assert "getDesktopBackendInfo" in src
    assert "Authorization" in src


def test_app_redirects_desktop_runtime_to_supported_page():
    src = Path("web/src/App.tsx").read_text(encoding="utf-8")

    assert "isDesktopRuntime" in src
    assert 'to="/chat"' in src or '"/chat"' in src


def test_desktop_app_keeps_sessions_route_available():
    src = Path("web/src/App.tsx").read_text(encoding="utf-8")

    assert '"/sessions": SessionsPage' in src
    assert '"/logs": LogsPage' in src
    assert '"/cron": CronPage' in src


def test_chat_page_has_desktop_runtime_branch():
    src = Path("web/src/pages/ChatPage.tsx").read_text(encoding="utf-8")

    assert "isDesktopRuntime" in src
    assert "getDesktopBackendInfo" in src
    assert "tool.completed" in src


def test_chat_page_supports_resuming_desktop_sessions():
    src = Path("web/src/pages/ChatPage.tsx").read_text(encoding="utf-8")

    assert 'searchParams.get("resume")' in src
    assert '"session_id": sessionId' in src or "session_id: sessionId" in src
