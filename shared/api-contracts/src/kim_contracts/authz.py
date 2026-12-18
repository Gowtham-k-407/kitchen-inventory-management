from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


class ScopeType(str, Enum):
    PLATFORM = "PLATFORM"
    TENANT = "TENANT"
    LOCATION = "LOCATION"


class BusinessType(str, Enum):
    SINGLE_RESTAURANT = "SINGLE_RESTAURANT"
    CHAIN = "CHAIN"
    CLOUD_KITCHEN = "CLOUD_KITCHEN"
    PUSHCART = "PUSHCART"
    FOOD_TRUCK = "FOOD_TRUCK"
    FOOD_STALL = "FOOD_STALL"


class LocationType(str, Enum):
    RESTAURANT = "RESTAURANT"
    CLOUD_KITCHEN = "CLOUD_KITCHEN"
    FOOD_TRUCK = "FOOD_TRUCK"
    MOBILE_CART = "MOBILE_CART"
    FOOD_STALL = "FOOD_STALL"
    OTHER = "OTHER"


class UserPrincipal(BaseModel):
    user_id: UUID
    email: str
    token_jti: str
    token_type: str = "access"
    authz_version: int = 1
    active_tenant_id: UUID | None = None


class ServicePrincipal(BaseModel):
    service_name: str
    token_jti: str
    audience: str | list[str] | None = None


class AuthorizeRequest(BaseModel):
    user_id: UUID
    permission: str
    tenant_id: UUID | None = None
    location_id: UUID | None = None
    authz_version: int | None = None


class AuthorizeResponse(BaseModel):
    allowed: bool
    reason: str | None = None
    user_id: UUID
    tenant_id: UUID | None = None
    location_id: UUID | None = None
    resolved_scope: ScopeType | None = None
    permissions: list[str] = Field(default_factory=list)
    is_platform_admin: bool = False
    authz_version: int = 1


class ServiceTokenRequest(BaseModel):
    service_name: str
    service_secret: str
    target_audience: str = "kim-internal"


class ServiceTokenResponse(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int
