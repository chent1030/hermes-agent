"""CLI entrypoint for the desktop localhost API."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from local_api.server import run_local_api


def build_arg_parser() -> argparse.ArgumentParser:
    """Build the CLI parser for the desktop localhost API."""
    parser = argparse.ArgumentParser(description="Run Hermes local desktop API")
    parser.add_argument("--token", required=True, help="Bearer token for localhost API auth")
    parser.add_argument("--host", default="127.0.0.1", help="Loopback host to bind")
    parser.add_argument("--port", type=int, default=0, help="Explicit port (0 = auto-pick)")
    parser.add_argument("--log-level", default="warning", help="Uvicorn log level")
    parser.add_argument("--renderer-dist", default=None, help="Optional built renderer directory to serve over HTTP")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Parse CLI args and launch the local API server."""
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    run_local_api(
        args.token,
        host=args.host,
        port=args.port,
        log_level=args.log_level,
        renderer_dist_path=args.renderer_dist,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
