from __future__ import annotations

from local_api.__main__ import build_arg_parser, main


def test_build_arg_parser_accepts_required_localhost_token():
    parser = build_arg_parser()
    args = parser.parse_args(["--token", "desktop-token"])

    assert args.token == "desktop-token"
    assert args.host == "127.0.0.1"
    assert args.port == 0
    assert args.renderer_dist is None


def test_main_passes_explicit_port_to_server(monkeypatch):
    calls: dict[str, object] = {}

    def fake_run_local_api(
        localhost_token: str,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
        log_level: str = "warning",
        renderer_dist_path: str | None = None,
    ) -> int:
        calls["localhost_token"] = localhost_token
        calls["host"] = host
        calls["port"] = port
        calls["log_level"] = log_level
        calls["renderer_dist_path"] = renderer_dist_path
        return 37705

    monkeypatch.setattr("local_api.__main__.run_local_api", fake_run_local_api)

    exit_code = main(["--token", "desktop-token", "--port", "37705", "--log-level", "info"])

    assert exit_code == 0
    assert calls == {
        "localhost_token": "desktop-token",
        "host": "127.0.0.1",
        "port": 37705,
        "log_level": "info",
        "renderer_dist_path": None,
    }
