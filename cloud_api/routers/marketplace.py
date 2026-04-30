from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from cloud_api.dependencies import get_current_principal, get_session, http_error, require_owner
from cloud_api.errors import CloudAPIError
from cloud_api.schemas import PackageCreateRequest, VersionCreateRequest
from cloud_api.services.marketplace import MarketplaceService
from cloud_api.services.tenants import Principal

router = APIRouter(prefix="/marketplace", tags=["marketplace"])


@router.get("/packages")
def list_packages(
    _principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, list[dict[str, object]]]:
    return MarketplaceService(session=session).list_packages()


@router.post("/packages")
def create_package(
    payload: PackageCreateRequest,
    _principal: Annotated[Principal, Depends(require_owner)],
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, str]:
    package = MarketplaceService(session=session).create_package(
        package_type=payload.package_type,
        name=payload.name,
        publisher=payload.publisher,
    )
    return {"id": package.id, "package_type": package.package_type, "name": package.name, "publisher": package.publisher}


@router.post("/packages/{package_id}/versions")
def create_version(
    package_id: str,
    payload: VersionCreateRequest,
    _principal: Annotated[Principal, Depends(require_owner)],
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, str]:
    try:
        version = MarketplaceService(session=session).create_version(
            package_id=package_id,
            version=payload.version,
            manifest=payload.manifest,
            checksum=payload.checksum,
            signature=payload.signature,
        )
    except CloudAPIError as exc:
        raise http_error(exc) from exc
    return {"id": version.id, "version": version.version, "checksum": version.checksum}


@router.post("/versions/{version_id}/subscribe")
def subscribe(
    version_id: str,
    principal: Annotated[Principal, Depends(get_current_principal)],
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, object]:
    try:
        subscription = MarketplaceService(session=session).subscribe(
            organization_id=principal.organization_id,
            version_id=version_id,
        )
    except CloudAPIError as exc:
        raise http_error(exc) from exc
    return {"id": subscription.id, "version_id": version_id, "enabled": subscription.enabled}
