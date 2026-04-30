from __future__ import annotations

from sqlalchemy.orm import Session

from cloud_api.errors import NotFoundError
from cloud_api.models import MarketplacePackage, MarketplaceVersion, Subscription
from cloud_api.repositories.marketplace import MarketplaceRepository


class MarketplaceService:
    def __init__(self, *, session: Session) -> None:
        self._session = session
        self._repo = MarketplaceRepository(session)

    def list_packages(self) -> dict[str, list[dict[str, object]]]:
        result = []
        for package in self._repo.list_packages():
            versions = self._repo.list_released_versions(package.id)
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

    def create_package(self, *, package_type: str, name: str, publisher: str) -> MarketplacePackage:
        package = MarketplacePackage(package_type=package_type, name=name, publisher=publisher)
        self._session.add(package)
        self._session.commit()
        return package

    def create_version(
        self,
        *,
        package_id: str,
        version: str,
        manifest: dict,
        checksum: str,
        signature: str,
    ) -> MarketplaceVersion:
        package = self._repo.get_package(package_id)
        if package is None:
            raise NotFoundError("Package not found")
        marketplace_version = MarketplaceVersion(
            package_id=package.id,
            version=version,
            manifest=manifest,
            checksum=checksum,
            signature=signature,
        )
        self._session.add(marketplace_version)
        self._session.commit()
        return marketplace_version

    def subscribe(self, *, organization_id: str, version_id: str) -> Subscription:
        version = self._repo.get_version(version_id)
        if version is None:
            raise NotFoundError("Version not found")
        subscription = Subscription(organization_id=organization_id, version_id=version.id, enabled=True)
        self._session.add(subscription)
        self._session.commit()
        return subscription
