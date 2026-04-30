from pathlib import Path
import json


def test_desktop_main_uses_module_entrypoint_and_token():
    src = Path("desktop/main.js").read_text(encoding="utf-8")

    assert "python" in src or "process.env.PYTHON" in src
    assert "-m" in src
    assert "local_api" in src
    assert "--token" in src
    assert "--renderer-dist" in src


def test_desktop_main_tracks_backend_port_and_shutdown():
    src = Path("desktop/main.js").read_text(encoding="utf-8")

    assert "backendPort" in src
    assert "backendToken" in src
    assert "before-quit" in src or "will-quit" in src
    assert ".kill(" in src
    assert "loadURL" in src


def test_desktop_main_waits_for_backend_ready_before_loading_renderer():
    src = Path("desktop/main.js").read_text(encoding="utf-8")

    assert "waitForBackendReady" in src
    assert 'path: "/status"' in src
    assert "Authorization" in src


def test_desktop_package_pins_electron_mirror_for_binary_download():
    payload = json.loads(Path("desktop/package.json").read_text(encoding="utf-8"))

    assert payload["config"]["electron_mirror"] == "https://npmmirror.com/mirrors/electron/"
