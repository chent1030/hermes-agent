from cloud_api.models import Base
from cloud_api.database import create_session_factory
from cloud_api.services.auth import AuthService
from cloud_api.services.entitlements import EntitlementService
from cloud_api.services.marketplace import MarketplaceService
from cloud_api.services.sync import SyncService


def test_auth_service_registers_owner_without_http_layer(cloud_settings):
    engine, session_factory = create_session_factory(cloud_settings.database_url)
    Base.metadata.create_all(engine)
    try:
        with session_factory() as session:
            result = AuthService(session=session, settings=cloud_settings).register_owner(
                email="owner@example.com",
                password="secret-password",
                display_name="Owner",
                organization_name="Acme Team",
                organization_slug="acme",
            )

        assert result.user.email == "owner@example.com"
        assert result.organization.slug == "acme"
        assert result.membership.role == "owner"
        assert result.access_token
        assert result.refresh_token
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_sync_service_builds_contract_without_http_layer(cloud_settings):
    engine, session_factory = create_session_factory(cloud_settings.database_url)
    Base.metadata.create_all(engine)
    try:
        with session_factory() as session:
            auth_result = AuthService(session=session, settings=cloud_settings).register_owner(
                email="owner@example.com",
                password="secret-password",
                display_name="Owner",
                organization_name="Acme Team",
                organization_slug="acme",
            )
            org_id = auth_result.organization.id
            EntitlementService(session=session, settings=cloud_settings).create_model_entitlement(
                organization_id=org_id,
                provider="openai",
                model="gpt-5.2",
                enabled=True,
                metadata={},
            )
            EntitlementService(session=session, settings=cloud_settings).create_api_key_record(
                organization_id=org_id,
                provider="openai",
                label="team",
                plaintext="sk-test",
            )
            package = MarketplaceService(session=session).create_package(
                package_type="skill",
                name="repair-reader",
                publisher="rsy",
            )
            version = MarketplaceService(session=session).create_version(
                package_id=package.id,
                version="1.0.0",
                manifest={"entry": "SKILL.md"},
                checksum="sha256:test",
                signature="sig-test",
            )
            MarketplaceService(session=session).subscribe(organization_id=org_id, version_id=version.id)
            payload = SyncService(session=session).build_payload(organization_id=org_id)

        assert payload["organization"]["slug"] == "acme"
        assert payload["models"] == [{"provider": "openai", "model": "gpt-5.2", "enabled": True, "metadata": {}}]
        assert payload["api_keys"][0]["provider"] == "openai"
        assert "plaintext" not in payload["api_keys"][0]
        assert payload["skills"][0]["name"] == "repair-reader"
        assert payload["agents"] == []
        assert payload["config"]["version"] == 1
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
