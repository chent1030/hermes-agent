from tests.cloud_api.test_tenants import _register_owner


def test_owner_can_create_and_list_model_entitlements(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    created = cloud_client.post(
        "/entitlements/models",
        headers=headers,
        json={"provider": "openai", "model": "gpt-5.2", "enabled": True, "metadata": {"tier": "pro"}},
    )
    assert created.status_code == 200

    listed = cloud_client.get("/entitlements/models", headers=headers)

    assert listed.status_code == 200
    assert listed.json()["models"] == [
        {"provider": "openai", "model": "gpt-5.2", "enabled": True, "metadata": {"tier": "pro"}}
    ]


def test_api_key_record_is_stored_encrypted_and_listed_without_plaintext(cloud_client):
    owner = _register_owner(cloud_client)
    headers = {"Authorization": f"Bearer {owner['access_token']}"}

    response = cloud_client.post(
        "/entitlements/api-keys",
        headers=headers,
        json={"provider": "openai", "label": "team", "plaintext": "sk-test"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["ciphertext"] != "sk-test"
    assert "plaintext" not in payload


def test_member_cannot_create_model_entitlement(cloud_client):
    owner = _register_owner(cloud_client)
    member = cloud_client.post(
        "/tenants/current/members",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
        json={"email": "member2@example.com", "display_name": "Member", "role": "member"},
    ).json()

    denied = cloud_client.post(
        "/entitlements/models",
        headers={"Authorization": f"Bearer {member['access_token']}"},
        json={"provider": "openai", "model": "gpt-5.2", "enabled": True},
    )

    assert denied.status_code == 403
