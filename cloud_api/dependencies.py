from __future__ import annotations

from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from cloud_api.config import CloudAPISettings
from cloud_api.errors import AuthenticationError, CloudAPIError, ConflictError, NotFoundError, PermissionDeniedError
from cloud_api.services.tenants import Principal, require_owner as require_owner_role
from cloud_api.security import verify_token


def get_settings(request: Request) -> CloudAPISettings:
    return request.app.state.settings


def get_session(request: Request) -> Generator[Session, None, None]:
    session_factory = request.app.state.session_factory
    with session_factory() as session:
        yield session


def get_current_principal(request: Request, settings: Annotated[CloudAPISettings, Depends(get_settings)]) -> Principal:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    try:
        claims = verify_token(auth[7:].strip(), public_key=settings.jwt_public_key, expected_type="access")
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid bearer token") from exc
    return Principal(user_id=claims["sub"], organization_id=claims["org"], role=claims["role"])


def require_owner(principal: Annotated[Principal, Depends(get_current_principal)]) -> Principal:
    try:
        require_owner_role(principal)
    except PermissionDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return principal


def http_error(exc: CloudAPIError) -> HTTPException:
    if isinstance(exc, ConflictError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, NotFoundError):
        return HTTPException(status_code=404, detail=str(exc))
    if isinstance(exc, PermissionDeniedError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, AuthenticationError):
        return HTTPException(status_code=401, detail=str(exc))
    return HTTPException(status_code=400, detail=str(exc))
