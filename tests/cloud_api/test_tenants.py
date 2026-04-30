def _register_owner(client):
    response = client.post(
        "/auth/register",
        json={
            "email": "owner@example.com",
            "password": "secret-password",
            "display_name": "Owner",
            "organization_name": "Acme Team",
            "organization_slug": "acme",
        },
    )
    assert response.status_code == 200
    return response.json()


def test_register_owner_creates_tenant_and_tokens(cloud_client):
    payload = _register_owner(cloud_client)

    assert payload["user"]["email"] == "owner@example.com"
    assert payload["organization"]["slug"] == "acme"
    assert payload["membership"]["role"] == "owner"
    assert payload["access_token"]
    assert payload["refresh_token"]


def test_owner_can_list_members(cloud_client):
    payload = _register_owner(cloud_client)

    response = cloud_client.get(
        "/tenants/current/members",
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )

    assert response.status_code == 200
    assert response.json()["members"][0]["email"] == "owner@example.com"


def test_member_cannot_invite_member(cloud_client):
    owner = _register_owner(cloud_client)
    invite = cloud_client.post(
        "/tenants/current/members",
        headers={"Authorization": f"Bearer {owner['access_token']}"},
        json={"email": "member@example.com", "display_name": "Member", "role": "member"},
    )
    assert invite.status_code == 200
    member_token = invite.json()["access_token"]

    denied = cloud_client.post(
        "/tenants/current/members",
        headers={"Authorization": f"Bearer {member_token}"},
        json={"email": "other@example.com", "display_name": "Other", "role": "member"},
    )

    assert denied.status_code == 403
