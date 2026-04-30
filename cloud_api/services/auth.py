from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from cloud_api.config import CloudAPISettings
from cloud_api.errors import AuthenticationError, ConflictError, NotFoundError
from cloud_api.models import Organization, OrganizationMember, User
from cloud_api.repositories.tenants import TenantRepository
from cloud_api.security import hash_password, issue_token, verify_password


@dataclass(frozen=True)
class AuthResult:
    user: User
    organization: Organization
    membership: OrganizationMember
    access_token: str
    refresh_token: str


class AuthService:
    def __init__(self, *, session: Session, settings: CloudAPISettings) -> None:
        self._session = session
        self._settings = settings
        self._tenants = TenantRepository(session)

    def register_owner(
        self,
        *,
        email: str,
        password: str,
        display_name: str,
        organization_name: str,
        organization_slug: str,
    ) -> AuthResult:
        user = User(email=email, display_name=display_name, password_hash=hash_password(password))
        org = Organization(name=organization_name, slug=organization_slug)
        self._session.add_all([user, org])
        self._session.flush()
        membership = OrganizationMember(user_id=user.id, organization_id=org.id, role="owner")
        self._session.add(membership)
        try:
            self._session.commit()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError("User or organization already exists") from exc
        self._session.refresh(user)
        self._session.refresh(org)
        self._session.refresh(membership)
        return self._auth_result(user, org, membership)

    def login(self, *, email: str, password: str) -> AuthResult:
        user = self._tenants.get_user_by_email(email)
        if user is None or not verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid credentials")
        membership = self._tenants.get_first_membership(user.id)
        if membership is None:
            raise AuthenticationError("No organization membership")
        org = self._tenants.get_organization(membership.organization_id)
        if org is None:
            raise NotFoundError("Organization not found")
        return self._auth_result(user, org, membership)

    def issue_access_token(self, *, user_id: str, organization_id: str, role: str) -> str:
        return issue_token(
            private_key=self._settings.jwt_private_key,
            subject=user_id,
            organization_id=organization_id,
            role=role,
            token_type="access",
            ttl_seconds=self._settings.access_token_ttl_seconds,
        )

    def _auth_result(self, user: User, organization: Organization, membership: OrganizationMember) -> AuthResult:
        return AuthResult(
            user=user,
            organization=organization,
            membership=membership,
            access_token=self.issue_access_token(
                user_id=user.id,
                organization_id=organization.id,
                role=membership.role,
            ),
            refresh_token=issue_token(
                private_key=self._settings.jwt_private_key,
                subject=user.id,
                organization_id=organization.id,
                role=membership.role,
                token_type="refresh",
                ttl_seconds=self._settings.refresh_token_ttl_seconds,
            ),
        )
