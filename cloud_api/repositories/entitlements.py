from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from cloud_api.models import ApiKeyRecord, ModelEntitlement


class EntitlementRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def list_models(self, organization_id: str) -> list[ModelEntitlement]:
        return list(
            self._session.scalars(
                select(ModelEntitlement)
                .where(ModelEntitlement.organization_id == organization_id)
                .order_by(ModelEntitlement.provider, ModelEntitlement.model)
            ).all()
        )

    def list_active_api_keys(self, organization_id: str) -> list[ApiKeyRecord]:
        return list(
            self._session.scalars(
                select(ApiKeyRecord)
                .where(ApiKeyRecord.organization_id == organization_id)
                .where(ApiKeyRecord.active.is_(True))
                .order_by(ApiKeyRecord.provider, ApiKeyRecord.label)
            ).all()
        )
