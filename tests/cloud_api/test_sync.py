from tests.cloud_api.test_tenants import _register_owner


def test_sync_returns_tenant_scoped_desktop_contract(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    cloud_client.post(
        "/entitlements/models",
        headers=headers,
        json={"provider": "openai", "model": "gpt-5.2", "enabled": True},
    )
    cloud_client.post(
        "/entitlements/api-keys",
        headers=headers,
        json={"provider": "openai", "label": "team", "plaintext": "sk-test"},
    )
    package_id = cloud_client.post(
        "/marketplace/packages",
        headers=headers,
        json={"package_type": "skill", "name": "repair-reader", "publisher": "rsy"},
    ).json()["id"]
    version_id = cloud_client.post(
        f"/marketplace/packages/{package_id}/versions",
        headers=headers,
        json={"version": "1.0.0", "manifest": {"entry": "SKILL.md"}, "checksum": "sha256:test", "signature": "sig-test"},
    ).json()["id"]
    cloud_client.post(f"/marketplace/versions/{version_id}/subscribe", headers=headers)

    response = cloud_client.post("/sync", headers=headers, json={"desktop_version": "0.1.0"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["organization"]["slug"] == "acme"
    assert payload["models"] == [{"provider": "openai", "model": "gpt-5.2", "enabled": True, "metadata": {}}]
    assert payload["api_keys"][0]["provider"] == "openai"
    assert "plaintext" not in payload["api_keys"][0]
    assert payload["skills"][0]["name"] == "repair-reader"
    assert payload["agents"] == []
    assert payload["config"]["version"] == 1


def test_sync_requires_auth(cloud_client):
    response = cloud_client.post("/sync", json={})

    assert response.status_code == 401
