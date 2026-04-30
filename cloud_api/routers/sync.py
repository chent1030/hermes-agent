from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from cloud_api.dependencies import get_current_principal, get_session, http_error
from cloud_api.errors import CloudAPIError
from cloud_api.services.sync import SyncService
from cloud_api.services.tenants import Principal

router = APIRouter(tags=["sync"])


@router.post("/sync")
def sync(
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, object]:
    try:
        return SyncService(session=session).build_payload(organization_id=principal.organization_id)
    except CloudAPIError as exc:
        raise http_error(exc) from exc
