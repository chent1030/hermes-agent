from __future__ import annotations

from sqlalchemy.orm import Session

from cloud_api.errors import NotFoundError
from cloud_api.repositories.entitlements import EntitlementRepository
from cloud_api.repositories.marketplace import MarketplaceRepository
from cloud_api.repositories.sync import SyncRepository
from cloud_api.repositories.tenants import TenantRepository


class SyncService:
    def __init__(self, *, session: Session) -> None:
        self._tenants = TenantRepository(session)
        self._entitlements = EntitlementRepository(session)
        self._marketplace = MarketplaceRepository(session)
        self._sync = SyncRepository(session)

    def build_payload(self, *, organization_id: str) -> dict[str, object]:
        org = self._tenants.get_organization(organization_id)
        if org is None:
            raise NotFoundError("Organization not found")
        models = self._entitlements.list_models(organization_id)
        keys = self._entitlements.list_active_api_keys(organization_id)
        subscriptions = self._marketplace.list_enabled_subscriptions(organization_id)
        remote_config = self._sync.get_remote_config(organization_id)

        skills = []
        agents = []
        for _subscription, version, package in subscriptions:
            item = {
                "name": package.name,
                "version": version.version,
                "manifest": version.manifest,
                "checksum": version.checksum,
                "signature": version.signature,
            }
            if package.package_type == "skill":
                skills.append(item)
            else:
                agents.append(item)

        return {
            "organization": {"id": org.id, "slug": org.slug, "name": org.name},
            "models": [
                {"provider": row.provider, "model": row.model, "enabled": row.enabled, "metadata": row.extra}
                for row in models
            ],
            "api_keys": [
                {
                    "provider": row.provider,
                    "label": row.label,
                    "ciphertext": row.ciphertext,
                    "nonce": row.nonce,
                    "key_version": row.key_version,
                    "algorithm": row.algorithm,
                }
                for row in keys
            ],
            "skills": skills,
            "agents": agents,
            "config": {
                "version": remote_config.version if remote_config else 1,
                "payload": remote_config.payload if remote_config else {},
            },
        }
