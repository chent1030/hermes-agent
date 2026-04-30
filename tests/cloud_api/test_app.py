from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from cloud_api.app import create_cloud_api_app
from cloud_api.config import CloudAPISettings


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


def test_create_cloud_api_app_has_health_route(tmp_path):
    private_key, public_key = _test_rsa_pair()
    settings = CloudAPISettings(
        database_url=f"sqlite:///{tmp_path / 'cloud.db'}",
        jwt_private_key=private_key,
        jwt_public_key=public_key,
        key_encryption_secret="test-encryption-secret",
    )

    app = create_cloud_api_app(settings=settings)

    route_paths = {route.path for route in app.routes}
    assert "/health" in route_paths


def test_health_route_uses_database_session(cloud_client):
    response = cloud_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "hermes-cloud-api"}
