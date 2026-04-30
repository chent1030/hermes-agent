from tests.cloud_api.test_tenants import _register_owner


def test_owner_can_publish_package_version_and_subscribe(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    package = cloud_client.post(
        "/marketplace/packages",
        headers=headers,
        json={"package_type": "skill", "name": "repair-reader", "publisher": "rsy"},
    )
    assert package.status_code == 200
    package_id = package.json()["id"]

    version = cloud_client.post(
        f"/marketplace/packages/{package_id}/versions",
        headers=headers,
        json={
            "version": "1.0.0",
            "manifest": {"entry": "SKILL.md"},
            "checksum": "sha256:test",
            "signature": "sig-test",
        },
    )
    assert version.status_code == 200
    version_id = version.json()["id"]

    subscribe = cloud_client.post(f"/marketplace/versions/{version_id}/subscribe", headers=headers)
    assert subscribe.status_code == 200
    assert subscribe.json()["enabled"] is True


def test_marketplace_list_returns_released_versions(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}
    package_id = cloud_client.post(
        "/marketplace/packages",
        headers=headers,
        json={"package_type": "agent", "name": "advisor", "publisher": "rsy"},
    ).json()["id"]
    cloud_client.post(
        f"/marketplace/packages/{package_id}/versions",
        headers=headers,
        json={"version": "2.0.0", "manifest": {"entry": "agent.yaml"}, "checksum": "sha256:agent", "signature": "sig-agent"},
    )

    response = cloud_client.get("/marketplace/packages", headers=headers)

    assert response.status_code == 200
    assert response.json()["packages"][0]["name"] == "advisor"
    assert response.json()["packages"][0]["versions"][0]["version"] == "2.0.0"
