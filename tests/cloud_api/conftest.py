from __future__ import annotations

from collections.abc import Iterator

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
import pytest
from fastapi.testclient import TestClient

from cloud_api.app import create_cloud_api_app
from cloud_api.config import CloudAPISettings
from cloud_api.database import create_session_factory
from cloud_api.models import Base


def _test_rsa_pair() -> tuple[str, str]:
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


@pytest.fixture
def cloud_settings(tmp_path) -> CloudAPISettings:
    private_key, public_key = _test_rsa_pair()
    return CloudAPISettings(
        database_url=f"sqlite:///{tmp_path / 'cloud.db'}",
        jwt_private_key=private_key,
        jwt_public_key=public_key,
        key_encryption_secret="test-encryption-secret",
    )


@pytest.fixture
def cloud_client(cloud_settings: CloudAPISettings) -> Iterator[TestClient]:
    engine, session_factory = create_session_factory(cloud_settings.database_url)
    Base.metadata.create_all(engine)
    app = create_cloud_api_app(settings=cloud_settings, session_factory=session_factory)
    with TestClient(app) as client:
        yield client
    Base.metadata.drop_all(engine)
    engine.dispose()
