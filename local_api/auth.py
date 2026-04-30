"""Authentication helpers for the localhost-only desktop API."""

from __future__ import annotations

import hmac
import secrets


def generate_localhost_token() -> str:
    """Return a random bearer token for the local API session."""
    return secrets.token_urlsafe(32)


def is_valid_localhost_token(token: str | None, expected_token: str) -> bool:
    """Return True when *token* exactly matches the expected localhost token."""
    if not token:
        return False
    return hmac.compare_digest(token.encode(), expected_token.encode())


def is_valid_bearer_token(auth_header: str | None, expected_token: str) -> bool:
    """Return True when *auth_header* carries the expected bearer token."""
    if not auth_header or not auth_header.startswith("Bearer "):
        return False
    token = auth_header[7:].strip()
    return is_valid_localhost_token(token, expected_token)
