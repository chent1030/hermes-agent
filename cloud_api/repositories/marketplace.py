from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from cloud_api.models import MarketplacePackage, MarketplaceVersion, Subscription


class MarketplaceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_packages(self) -> list[MarketplacePackage]:
        return list(self._session.scalars(select(MarketplacePackage).order_by(MarketplacePackage.name)).all())

    def list_released_versions(self, package_id: str) -> list[MarketplaceVersion]:
        return list(
            self._session.scalars(
                select(MarketplaceVersion)
                .where(MarketplaceVersion.package_id == package_id)
                .where(MarketplaceVersion.release_status == "released")
                .order_by(MarketplaceVersion.version)
            ).all()
        )

    def get_package(self, package_id: str) -> MarketplacePackage | None:
        return self._session.get(MarketplacePackage, package_id)

    def get_version(self, version_id: str) -> MarketplaceVersion | None:
        return self._session.get(MarketplaceVersion, version_id)

    def list_enabled_subscriptions(
        self,
        organization_id: str,
    ) -> list[tuple[Subscription, MarketplaceVersion, MarketplacePackage]]:
        return list(
            self._session.execute(
                select(Subscription, MarketplaceVersion, MarketplacePackage)
                .join(MarketplaceVersion, MarketplaceVersion.id == Subscription.version_id)
                .join(MarketplacePackage, MarketplacePackage.id == MarketplaceVersion.package_id)
                .where(Subscription.organization_id == organization_id)
                .where(Subscription.enabled.is_(True))
                .order_by(MarketplacePackage.name)
            ).all()
        )
