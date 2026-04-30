from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from cloud_api.config import CloudAPISettings
from cloud_api.dependencies import get_current_principal, get_session, get_settings, http_error, require_owner
from cloud_api.errors import CloudAPIError
from cloud_api.schemas import InviteMemberRequest, MembersResponse
from cloud_api.services.tenants import Principal, TenantService

router = APIRouter(prefix="/tenants", tags=["tenants"])


@router.get("/current/members", response_model=MembersResponse)
def list_members(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[CloudAPISettings, Depends(get_settings)],
) -> dict[str, list[dict[str, str]]]:
    members = TenantService(session=session, settings=settings).list_members(
        organization_id=principal.organization_id,
    )
    return {"members": members}


@router.post("/current/members")
def invite_member(
    payload: InviteMemberRequest,
    principal: Annotated[Principal, Depends(require_owner)],
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[CloudAPISettings, Depends(get_settings)],
) -> dict[str, object]:
    try:
        return TenantService(session=session, settings=settings).invite_member(
            organization_id=principal.organization_id,
            email=payload.email,
            display_name=payload.display_name,
            role=payload.role,
        )
    except CloudAPIError as exc:
        raise http_error(exc) from exc
