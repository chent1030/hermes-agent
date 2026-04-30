from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from cloud_api.config import CloudAPISettings
from cloud_api.errors import NotFoundError, PermissionDeniedError
from cloud_api.models import OrganizationMember, User
from cloud_api.repositories.tenants import TenantRepository
from cloud_api.security import hash_password, issue_token


@dataclass(frozen=True)
class Principal:
    user_id: str
    organization_id: str
    role: str


def require_owner(principal: Principal) -> None:
    if principal.role != "owner":
        raise PermissionDeniedError("Owner role required")


class TenantService:
    def __init__(self, *, session: Session, settings: CloudAPISettings) -> None:
        self._session = session
        self._settings = settings
        self._tenants = TenantRepository(session)

    def list_members(self, *, organization_id: str) -> list[dict[str, str]]:
        return [
            {"id": user.id, "email": user.email, "display_name": user.display_name, "role": member.role}
            for user, member in self._tenants.list_members(organization_id)
        ]

    def invite_member(
        self,
        *,
        organization_id: str,
        email: str,
        display_name: str,
        role: str,
    ) -> dict[str, object]:
        org = self._tenants.get_organization(organization_id)
        if org is None:
            raise NotFoundError("Organization not found")
        user = User(email=email, display_name=display_name, password_hash=hash_password("temporary-password"))
        self._session.add(user)
        self._session.flush()
        membership = OrganizationMember(user_id=user.id, organization_id=org.id, role=role)
        self._session.add(membership)
        self._session.commit()
        self._session.refresh(user)
        access_token = issue_token(
            private_key=self._settings.jwt_private_key,
            subject=user.id,
            organization_id=org.id,
            role=role,
            token_type="access",
            ttl_seconds=self._settings.access_token_ttl_seconds,
        )
        return {
            "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
            "membership": {"role": role},
            "access_token": access_token,
        }
