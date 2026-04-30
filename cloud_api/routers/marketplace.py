from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from cloud_api.models import MarketplacePackage, MarketplaceVersion, Subscription
from cloud_api.routers.tenants import get_principal, require_owner
from cloud_api.schemas import PackageCreateRequest, VersionCreateRequest

router = APIRouter(prefix="/marketplace", tags=["marketplace"])


@router.get("/packages")
def list_packages(request: Request) -> dict[str, list[dict[str, object]]]:
    get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        packages = session.scalars(select(MarketplacePackage).order_by(MarketplacePackage.name)).all()
        result = []
        for package in packages:
            versions = session.scalars(
                select(MarketplaceVersion)
                .where(MarketplaceVersion.package_id == package.id)
                .where(MarketplaceVersion.release_status == "released")
                .order_by(MarketplaceVersion.version)
            ).all()
            result.append(
                {
                    "id": package.id,
                    "package_type": package.package_type,
                    "name": package.name,
                    "publisher": package.publisher,
                    "versions": [
                        {
                            "id": version.id,
                            "version": version.version,
                            "manifest": version.manifest,
                            "checksum": version.checksum,
                            "signature": version.signature,
                        }
                        for version in versions
                    ],
                }
            )
        return {"packages": result}


@router.post("/packages")
def create_package(payload: PackageCreateRequest, request: Request) -> dict[str, str]:
    principal = get_principal(request)
    require_owner(principal)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        package = MarketplacePackage(package_type=payload.package_type, name=payload.name, publisher=payload.publisher)
        session.add(package)
        session.commit()
        return {"id": package.id, "package_type": package.package_type, "name": package.name, "publisher": package.publisher}


@router.post("/packages/{package_id}/versions")
def create_version(package_id: str, payload: VersionCreateRequest, request: Request) -> dict[str, str]:
    principal = get_principal(request)
    require_owner(principal)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        package = session.get(MarketplacePackage, package_id)
        if package is None:
            raise HTTPException(status_code=404, detail="Package not found")
        version = MarketplaceVersion(
            package_id=package.id,
            version=payload.version,
            manifest=payload.manifest,
            checksum=payload.checksum,
            signature=payload.signature,
        )
        session.add(version)
        session.commit()
        return {"id": version.id, "version": version.version, "checksum": version.checksum}


@router.post("/versions/{version_id}/subscribe")
def subscribe(version_id: str, request: Request) -> dict[str, object]:
    principal = get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        version = session.get(MarketplaceVersion, version_id)
        if version is None:
            raise HTTPException(status_code=404, detail="Version not found")
        subscription = Subscription(organization_id=principal.organization_id, version_id=version.id, enabled=True)
        session.add(subscription)
        session.commit()
        return {"id": subscription.id, "version_id": version.id, "enabled": subscription.enabled}
