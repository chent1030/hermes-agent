"""Uvicorn launcher for the localhost-only desktop API."""

from __future__ import annotations

from local_api.app import create_local_api_app
from local_api.ports import choose_local_api_port

import uvicorn

_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def run_local_api(
    localhost_token: str,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    log_level: str = "warning",
    renderer_dist_path: str | None = None,
    **app_kwargs,
) -> int:
    """Start the local FastAPI service on an explicit or auto-selected loopback port."""
    if host not in _LOOPBACK_HOSTS:
        raise SystemExit(f"Refusing to bind local API to non-loopback host: {host}")

    selected_port = port if port > 0 else choose_local_api_port(host=host)
    app = create_local_api_app(
        localhost_token=localhost_token,
        renderer_dist_path=renderer_dist_path,
        **app_kwargs,
    )
    app.state.bound_host = host
    app.state.bound_port = selected_port
    uvicorn.run(app, host=host, port=selected_port, log_level=log_level)
    return selected_port
