from datetime import datetime
from typing import Any
from uuid import UUID

from kim_contracts.authz import BusinessType, LocationType, ScopeType
from pydantic import BaseModel, EmailStr, Field


class RegisterBusinessRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    business_name: str = Field(min_length=2, max_length=255)
    business_type: BusinessType
    contact_phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    initial_location_name: str | None = Field(default=None, max_length=255)
    initial_location_type: LocationType | None = None


class RegisterInvitedUserRequest(BaseModel):
    invitation_token: str = Field(min_length=16)
    full_name: str = Field(min_length=2, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    tenant_id: UUID | None = None


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=16)
    tenant_id: UUID | None = None


class LogoutRequest(BaseModel):
    refresh_token: str = Field(min_length=16)


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    reset_token: str = Field(min_length=16)
    new_password: str = Field(min_length=8, max_length=128)


class UserSummary(BaseModel):
    id: UUID
    email: str
    full_name: str
    is_active: bool
    is_platform_admin: bool
    created_at: datetime


class LocationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_name: str
    location_type: str
    address: str | None
    is_primary: bool
    status: str
    created_at: datetime


class TenantResponse(BaseModel):
    id: UUID
    business_name: str
    business_type: str
    contact_email: str
    contact_phone: str | None
    address: str | None
    status: str
    settings_json: dict[str, Any]
    created_at: datetime
    locations: list[LocationResponse] = Field(default_factory=list)


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserSummary
    tenants: list[TenantResponse] = Field(default_factory=list)


class MeResponse(BaseModel):
    user: UserSummary
    tenants: list[TenantResponse]
    permissions_by_tenant: dict[str, list[str]]


class TenantUpdateRequest(BaseModel):
    business_name: str | None = Field(default=None, min_length=2, max_length=255)
    contact_phone: str | None = Field(default=None, max_length=50)
    address: str | None = None
    settings_json: dict[str, Any] | None = None


class LocationCreateRequest(BaseModel):
    location_name: str = Field(min_length=2, max_length=255)
    location_type: LocationType
    address: str | None = None
    is_primary: bool = False


class LocationUpdateRequest(BaseModel):
    location_name: str | None = Field(default=None, min_length=2, max_length=255)
    location_type: LocationType | None = None
    address: str | None = None
    status: str | None = Field(default=None, pattern="^(ACTIVE|INACTIVE)$")


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role_id: UUID
    scope_type: ScopeType
    location_ids: list[UUID] = Field(default_factory=list)


class InvitationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    email: str
    role_id: UUID
    scope_type: str
    location_ids: list[str]
    status: str
    expires_at: datetime
    invitation_token: str | None = None


class InvitationAcceptRequest(BaseModel):
    invitation_token: str = Field(min_length=16)


class MemberStatusUpdateRequest(BaseModel):
    membership_status: str = Field(pattern="^(ACTIVE|SUSPENDED)$")


class MemberLocationsUpdateRequest(BaseModel):
    location_ids: list[UUID]


class MemberSummary(BaseModel):
    user_id: UUID
    email: str
    full_name: str
    is_active: bool
    membership_status: str
    location_ids: list[UUID]
    roles: list[dict[str, Any]]


class PermissionResponse(BaseModel):
    id: UUID
    code: str
    resource: str
    action: str
    description: str
    allowed_scopes: list[str]


class RoleResponse(BaseModel):
    id: UUID
    tenant_id: UUID | None
    name: str
    description: str
    scope_type: str
    is_system: bool
    permissions: list[str]


class CustomRoleCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=255)
    scope_type: ScopeType
    permission_codes: list[str] = Field(min_length=1)


class RolePermissionsUpdateRequest(BaseModel):
    permission_codes: list[str] = Field(min_length=1)


class AssignUserRoleRequest(BaseModel):
    user_id: UUID
    role_id: UUID
    scope_type: ScopeType
    location_id: UUID | None = None


class UserRoleResponse(BaseModel):
    id: UUID
    user_id: UUID
    role_id: UUID
    role_name: str
    scope_type: str
    tenant_id: UUID | None
    location_id: UUID | None
    created_at: datetime


class PlatformStatusUpdateRequest(BaseModel):
    status: str


class AuditLogResponse(BaseModel):
    id: UUID
    actor_user_id: UUID | None
    tenant_id: UUID | None
    location_id: UUID | None
    action: str
    target_type: str
    target_id: str | None
    details_json: dict[str, Any]
    ip_address: str | None
    request_id: str | None
    created_at: datetime
