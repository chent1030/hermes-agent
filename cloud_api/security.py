from __future__ import annotations

from datetime import datetime, timedelta, timezone
import base64
import hashlib
import hmac
import os
from typing import Any

from cryptography.fernet import Fernet
import jwt


def hash_password(password: str, *, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 200_000)
    return (
        "pbkdf2_sha256$200000$"
        + base64.urlsafe_b64encode(salt).decode("ascii")
        + "$"
        + base64.urlsafe_b64encode(digest).decode("ascii")
    )


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations, salt_b64, digest_b64 = password_hash.split("$", 3)
    except ValueError:
        return False
    if algorithm != "pbkdf2_sha256":
        return False
    salt = base64.urlsafe_b64decode(salt_b64.encode("ascii"))
    expected = base64.urlsafe_b64decode(digest_b64.encode("ascii"))
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    return hmac.compare_digest(actual, expected)


def issue_token(
    *,
    private_key: str,
    subject: str,
    organization_id: str,
    role: str,
    token_type: str,
    ttl_seconds: int,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject,
        "org": organization_id,
        "role": role,
        "typ": token_type,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl_seconds)).timestamp()),
    }
    return jwt.encode(payload, private_key, algorithm="RS256")


def verify_token(token: str, *, public_key: str, expected_type: str) -> dict[str, Any]:
    claims = jwt.decode(token, public_key, algorithms=["RS256"])
    if claims.get("typ") != expected_type:
        raise ValueError(f"Unexpected token type: {claims.get('typ')}")
    return claims


def _fernet(secret: str) -> Fernet:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_api_key(plaintext: str, *, secret: str, key_version: str = "v1") -> dict[str, str]:
    token = _fernet(secret).encrypt(plaintext.encode("utf-8")).decode("utf-8")
    return {
        "ciphertext": token,
        "nonce": "",
        "key_version": key_version,
        "algorithm": "fernet",
    }


def decrypt_api_key(envelope: dict[str, str], *, secret: str) -> str:
    return _fernet(secret).decrypt(envelope["ciphertext"].encode("utf-8")).decode("utf-8")
