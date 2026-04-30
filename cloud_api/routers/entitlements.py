from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from cloud_api.config import CloudAPISettings
from cloud_api.dependencies import get_current_principal, get_session, get_settings, require_owner
from cloud_api.schemas import ApiKeyCreateRequest, ModelEntitlementRequest, ModelEntitlementsResponse
from cloud_api.services.entitlements import EntitlementService
from cloud_api.services.tenants import Principal

router = APIRouter(prefix="/entitlements", tags=["entitlements"])


@router.get("/models", response_model=ModelEntitlementsResponse)
def list_models(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[CloudAPISettings, Depends(get_settings)],
) -> dict[str, list[dict[str, object]]]:
    models = EntitlementService(session=session, settings=settings).list_models(
        organization_id=principal.organization_id,
    )
    return {"models": models}


@router.post("/models")
def create_model(
    payload: ModelEntitlementRequest,
    principal: Annotated[Principal, Depends(require_owner)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[CloudAPISettings, Depends(get_settings)],
) -> dict[str, object]:
    return EntitlementService(session=session, settings=settings).create_model_entitlement(
        organization_id=principal.organization_id,
        provider=payload.provider,
        model=payload.model,
        enabled=payload.enabled,
        metadata=payload.metadata,
    )


@router.post("/api-keys")
def create_api_key(
    payload: ApiKeyCreateRequest,
    principal: Annotated[Principal, Depends(require_owner)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[CloudAPISettings, Depends(get_settings)],
) -> dict[str, object]:
    return EntitlementService(session=session, settings=settings).create_api_key_record(
        organization_id=principal.organization_id,
        provider=payload.provider,
        label=payload.label,
        plaintext=payload.plaintext,
    )
