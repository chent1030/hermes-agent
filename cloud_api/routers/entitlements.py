from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import select

from cloud_api.models import ApiKeyRecord, ModelEntitlement
from cloud_api.routers.tenants import get_principal, require_owner
from cloud_api.schemas import ApiKeyCreateRequest, ModelEntitlementRequest, ModelEntitlementsResponse
from cloud_api.security import encrypt_api_key

router = APIRouter(prefix="/entitlements", tags=["entitlements"])


@router.get("/models", response_model=ModelEntitlementsResponse)
def list_models(request: Request) -> dict[str, list[dict[str, object]]]:
    principal = get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        rows = session.scalars(
            select(ModelEntitlement)
            .where(ModelEntitlement.organization_id == principal.organization_id)
            .order_by(ModelEntitlement.provider, ModelEntitlement.model)
        ).all()
        return {
            "models": [
                {"provider": row.provider, "model": row.model, "enabled": row.enabled, "metadata": row.extra}
                for row in rows
            ]
        }


@router.post("/models")
def create_model(payload: ModelEntitlementRequest, request: Request) -> dict[str, object]:
    principal = get_principal(request)
    require_owner(principal)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        row = ModelEntitlement(
            organization_id=principal.organization_id,
            provider=payload.provider,
            model=payload.model,
            enabled=payload.enabled,
            extra=payload.metadata,
        )
        session.add(row)
        session.commit()
        return {"provider": row.provider, "model": row.model, "enabled": row.enabled, "metadata": row.extra}


@router.post("/api-keys")
def create_api_key(payload: ApiKeyCreateRequest, request: Request) -> dict[str, object]:
    principal = get_principal(request)
    require_owner(principal)
    envelope = encrypt_api_key(payload.plaintext, secret=request.app.state.settings.key_encryption_secret)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        row = ApiKeyRecord(
            organization_id=principal.organization_id,
            provider=payload.provider,
            label=payload.label,
            ciphertext=envelope["ciphertext"],
            nonce=envelope["nonce"],
            key_version=envelope["key_version"],
            algorithm=envelope["algorithm"],
        )
        session.add(row)
        session.commit()
        return {
            "id": row.id,
            "provider": row.provider,
            "label": row.label,
            "ciphertext": row.ciphertext,
            "nonce": row.nonce,
            "key_version": row.key_version,
            "algorithm": row.algorithm,
            "active": row.active,
        }
