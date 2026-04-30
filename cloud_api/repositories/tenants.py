from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from cloud_api.models import Organization, OrganizationMember, User


class TenantRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_organization(self, organization_id: str) -> Organization | None:
        return self._session.get(Organization, organization_id)

    def get_user_by_email(self, email: str) -> User | None:
        return self._session.scalar(select(User).where(User.email == email))

    def get_first_membership(self, user_id: str) -> OrganizationMember | None:
        return self._session.scalar(select(OrganizationMember).where(OrganizationMember.user_id == user_id))

    def list_members(self, organization_id: str) -> list[tuple[User, OrganizationMember]]:
        return list(
            self._session.execute(
                select(User, OrganizationMember)
                .join(OrganizationMember, OrganizationMember.user_id == User.id)
                .where(OrganizationMember.organization_id == organization_id)
                .order_by(User.email)
            ).all()
        )
