from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    display_name: str
    organization_name: str
    organization_slug: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class InviteMemberRequest(BaseModel):
    email: EmailStr
    display_name: str
    role: Literal["owner", "member"] = "member"


class UserOut(BaseModel):
    id: str
    email: str
    display_name: str


class OrganizationOut(BaseModel):
    id: str
    name: str
    slug: str


class MembershipOut(BaseModel):
    role: str


class AuthResponse(BaseModel):
    user: UserOut
    organization: OrganizationOut
    membership: MembershipOut
    access_token: str
    refresh_token: str


class MembersResponse(BaseModel):
    members: list[dict[str, Any]]


class ModelEntitlementRequest(BaseModel):
    provider: str
    model: str
    enabled: bool = True
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelEntitlementsResponse(BaseModel):
    models: list[dict[str, Any]]


class ApiKeyCreateRequest(BaseModel):
    provider: str
    label: str
    plaintext: str


class PackageCreateRequest(BaseModel):
    package_type: Literal["skill", "agent"]
    name: str
    publisher: str


class VersionCreateRequest(BaseModel):
    version: str
    manifest: dict[str, Any]
    checksum: str
    signature: str
