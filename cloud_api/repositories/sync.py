from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from cloud_api.models import RemoteConfig


class SyncRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_remote_config(self, organization_id: str) -> RemoteConfig | None:
        return self._session.scalar(select(RemoteConfig).where(RemoteConfig.organization_id == organization_id))
