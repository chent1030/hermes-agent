from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from cloud_api.config import CloudAPISettings
from cloud_api.dependencies import get_session, get_settings, http_error
from cloud_api.errors import CloudAPIError
from cloud_api.models import Organization, OrganizationMember, User
from cloud_api.schemas import AuthResponse, LoginRequest, RegisterRequest
from cloud_api.services.auth import AuthResult, AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


def _auth_response(result: AuthResult) -> AuthResponse:
    return AuthResponse(
        user=_user_out(result.user),
        organization=_organization_out(result.organization),
        membership=_membership_out(result.membership),
        access_token=result.access_token,
        refresh_token=result.refresh_token,
    )


def _user_out(user: User) -> dict[str, str]:
    return {"id": user.id, "email": user.email, "display_name": user.display_name}


def _organization_out(organization: Organization) -> dict[str, str]:
    return {"id": organization.id, "name": organization.name, "slug": organization.slug}


def _membership_out(membership: OrganizationMember) -> dict[str, str]:
    return {"role": membership.role}


@router.post("/register", response_model=AuthResponse)
def register(
    payload: RegisterRequest,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[CloudAPISettings, Depends(get_settings)],
) -> AuthResponse:
    try:
        result = AuthService(session=session, settings=settings).register_owner(
            email=payload.email,
            password=payload.password,
            display_name=payload.display_name,
            organization_name=payload.organization_name,
            organization_slug=payload.organization_slug,
        )
    except CloudAPIError as exc:
        raise http_error(exc) from exc
    return _auth_response(result)


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[CloudAPISettings, Depends(get_settings)],
) -> AuthResponse:
    try:
        result = AuthService(session=session, settings=settings).login(
            email=payload.email,
            password=payload.password,
        )
    except CloudAPIError as exc:
        raise http_error(exc) from exc
    return _auth_response(result)
