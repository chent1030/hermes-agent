from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from cloud_api.models import Organization, OrganizationMember, User
from cloud_api.schemas import AuthResponse, LoginRequest, RegisterRequest
from cloud_api.security import hash_password, issue_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _tokens(request: Request, *, user_id: str, organization_id: str, role: str) -> tuple[str, str]:
    settings = request.app.state.settings
    return (
        issue_token(
            private_key=settings.jwt_private_key,
            subject=user_id,
            organization_id=organization_id,
            role=role,
            token_type="access",
            ttl_seconds=settings.access_token_ttl_seconds,
        ),
        issue_token(
            private_key=settings.jwt_private_key,
            subject=user_id,
            organization_id=organization_id,
            role=role,
            token_type="refresh",
            ttl_seconds=settings.refresh_token_ttl_seconds,
        ),
    )


def _auth_response(request: Request, user: User, organization: Organization, membership: OrganizationMember) -> AuthResponse:
    access_token, refresh_token = _tokens(
        request,
        user_id=user.id,
        organization_id=organization.id,
        role=membership.role,
    )
    return AuthResponse(
        user={"id": user.id, "email": user.email, "display_name": user.display_name},
        organization={"id": organization.id, "name": organization.name, "slug": organization.slug},
        membership={"role": membership.role},
        access_token=access_token,
        refresh_token=refresh_token,
    )


@router.post("/register", response_model=AuthResponse)
def register(payload: RegisterRequest, request: Request) -> AuthResponse:
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        user = User(email=payload.email, display_name=payload.display_name, password_hash=hash_password(payload.password))
        org = Organization(name=payload.organization_name, slug=payload.organization_slug)
        session.add_all([user, org])
        session.flush()
        membership = OrganizationMember(user_id=user.id, organization_id=org.id, role="owner")
        session.add(membership)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise HTTPException(status_code=409, detail="User or organization already exists") from exc
        session.refresh(user)
        session.refresh(org)
        session.refresh(membership)
        return _auth_response(request, user, org, membership)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request) -> AuthResponse:
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        user = session.scalar(select(User).where(User.email == payload.email))
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        membership = session.scalar(select(OrganizationMember).where(OrganizationMember.user_id == user.id))
        if membership is None:
            raise HTTPException(status_code=403, detail="No organization membership")
        org = session.get(Organization, membership.organization_id)
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        return _auth_response(request, user, org, membership)
