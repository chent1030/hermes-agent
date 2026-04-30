from __future__ import annotations

from dataclasses import dataclass

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from cloud_api.models import Organization, OrganizationMember, User
from cloud_api.schemas import InviteMemberRequest, MembersResponse
from cloud_api.security import hash_password, issue_token, verify_token

router = APIRouter(prefix="/tenants", tags=["tenants"])


@dataclass(frozen=True)
class Principal:
    user_id: str
    organization_id: str
    role: str


def get_principal(request: Request) -> Principal:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    try:
        claims = verify_token(
            auth[7:].strip(),
            public_key=request.app.state.settings.jwt_public_key,
            expected_type="access",
        )
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid bearer token") from exc
    return Principal(user_id=claims["sub"], organization_id=claims["org"], role=claims["role"])


def require_owner(principal: Principal) -> None:
    if principal.role != "owner":
        raise HTTPException(status_code=403, detail="Owner role required")


@router.get("/current/members", response_model=MembersResponse)
def list_members(request: Request) -> dict[str, list[dict[str, str]]]:
    principal = get_principal(request)
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        rows = session.execute(
            select(User, OrganizationMember)
            .join(OrganizationMember, OrganizationMember.user_id == User.id)
            .where(OrganizationMember.organization_id == principal.organization_id)
            .order_by(User.email)
        ).all()
        return {
            "members": [
                {"id": user.id, "email": user.email, "display_name": user.display_name, "role": member.role}
                for user, member in rows
            ]
        }


@router.post("/current/members")
def invite_member(payload: InviteMemberRequest, request: Request) -> dict[str, object]:
    principal = get_principal(request)
    require_owner(principal)
    session_factory = request.app.state.session_factory
    settings = request.app.state.settings
    with session_factory() as session:
        org = session.get(Organization, principal.organization_id)
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        user = User(email=payload.email, display_name=payload.display_name, password_hash=hash_password("temporary-password"))
        session.add(user)
        session.flush()
        membership = OrganizationMember(user_id=user.id, organization_id=org.id, role=payload.role)
        session.add(membership)
        session.commit()
        session.refresh(user)
        access_token = issue_token(
            private_key=settings.jwt_private_key,
            subject=user.id,
            organization_id=org.id,
            role=payload.role,
            token_type="access",
            ttl_seconds=settings.access_token_ttl_seconds,
        )
        return {
            "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
            "membership": {"role": payload.role},
            "access_token": access_token,
        }
