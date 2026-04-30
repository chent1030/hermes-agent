from datetime import datetime, timezone

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import pytest

from cloud_api.security import (
    decrypt_api_key,
    encrypt_api_key,
    hash_password,
    issue_token,
    verify_password,
    verify_token,
)


def _rsa_pair() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    public_pem = key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return private_pem, public_pem


def test_hash_password_never_returns_plaintext():
    digest = hash_password("secret")

    assert digest != "secret"
    assert verify_password("secret", digest)
    assert not verify_password("wrong", digest)


def test_issue_and_verify_rs256_access_token():
    private_key, public_key = _rsa_pair()
    token = issue_token(
        private_key=private_key,
        subject="user-1",
        organization_id="org-1",
        role="owner",
        token_type="access",
        ttl_seconds=60,
    )

    claims = verify_token(token, public_key=public_key, expected_type="access")

    assert claims["sub"] == "user-1"
    assert claims["org"] == "org-1"
    assert claims["role"] == "owner"
    assert claims["typ"] == "access"
    assert datetime.fromtimestamp(claims["exp"], tz=timezone.utc) > datetime.now(timezone.utc)


def test_verify_token_rejects_wrong_type():
    private_key, public_key = _rsa_pair()
    token = issue_token(
        private_key=private_key,
        subject="user-1",
        organization_id="org-1",
        role="owner",
        token_type="refresh",
        ttl_seconds=60,
    )

    with pytest.raises(ValueError, match="token type"):
        verify_token(token, public_key=public_key, expected_type="access")


def test_api_key_encryption_round_trip_and_hides_plaintext():
    envelope = encrypt_api_key("sk-test", secret="32-byte-test-secret")

    assert envelope["ciphertext"] != "sk-test"
    assert envelope["algorithm"] == "fernet"
    assert decrypt_api_key(envelope, secret="32-byte-test-secret") == "sk-test"
