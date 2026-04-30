"""Port selection for the desktop localhost API."""

from __future__ import annotations

import socket

DEFAULT_LOCAL_API_HOST = "127.0.0.1"
DEFAULT_LOCAL_API_PORT = 37700
DEFAULT_LOCAL_API_PORT_MAX = 37710


def _can_bind_port(host: str, port: int) -> bool:
    """Return True when *host:port* is currently available."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def choose_local_api_port(
    host: str = DEFAULT_LOCAL_API_HOST,
    start: int = DEFAULT_LOCAL_API_PORT,
    end: int = DEFAULT_LOCAL_API_PORT_MAX,
) -> int:
    """Pick the first free localhost API port in the configured range."""
    for port in range(start, end + 1):
        if _can_bind_port(host, port):
            return port
    raise RuntimeError(f"No free localhost API port in range {start}-{end}")
