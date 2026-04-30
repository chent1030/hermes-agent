from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select

from cloud_api.models import (
    ApiKeyRecord,
    MarketplacePackage,
    MarketplaceVersion,
    ModelEntitlement,
    Organization,
    RemoteConfig,
    Subscription,
)
from cloud_api.routers.tenants import get_principal

router = APIRouter(tags=["sync"])


@router.post("/sync")
def sync(request: Request) -> dict[str, object]:
    principal = get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        org = session.get(Organization, principal.organization_id)
        models = session.scalars(
            select(ModelEntitlement)
            .where(ModelEntitlement.organization_id == principal.organization_id)
            .order_by(ModelEntitlement.provider, ModelEntitlement.model)
        ).all()
        keys = session.scalars(
            select(ApiKeyRecord)
            .where(ApiKeyRecord.organization_id == principal.organization_id)
            .where(ApiKeyRecord.active.is_(True))
            .order_by(ApiKeyRecord.provider, ApiKeyRecord.label)
        ).all()
        subscriptions = session.execute(
            select(Subscription, MarketplaceVersion, MarketplacePackage)
            .join(MarketplaceVersion, MarketplaceVersion.id == Subscription.version_id)
            .join(MarketplacePackage, MarketplacePackage.id == MarketplaceVersion.package_id)
            .where(Subscription.organization_id == principal.organization_id)
            .where(Subscription.enabled.is_(True))
            .order_by(MarketplacePackage.name)
        ).all()
        remote_config = session.scalar(select(RemoteConfig).where(RemoteConfig.organization_id == principal.organization_id))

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
