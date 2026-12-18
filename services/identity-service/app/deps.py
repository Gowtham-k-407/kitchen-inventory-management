from functools import lru_cache
from typing import Callable
from uuid import UUID

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from kim_contracts.authz import AuthorizeRequest, ServicePrincipal, UserPrincipal
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from kim_common.errors import ForbiddenError, UnauthorizedError
from kim_common.jwt_verify import JWKSVerifier
from app.config import get_settings
from app.db import get_db
from app.security import RS256KeyManager, SlidingWindowRateLimiter
from app.services.rbac_service import authorize_request

_bearer = HTTPBearer(auto_error=False)


@lru_cache
def get_key_manager() -> RS256KeyManager:
    return RS256KeyManager(get_settings())


@lru_cache
def get_token_verifier() -> JWKSVerifier:
    settings = get_settings()
    km = get_key_manager()
    return JWKSVerifier(
        jwks_url=settings.jwks_url,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        public_key_pem=km.public_pem,
    )


@lru_cache
def get_login_rate_limiter() -> SlidingWindowRateLimiter:
    settings = get_settings()
    return SlidingWindowRateLimiter(
        max_attempts=settings.login_rate_limit_max_attempts,
        window_seconds=settings.login_rate_limit_window_seconds,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> UserPrincipal:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer authentication token")
    return get_token_verifier().verify_user_token(credentials.credentials)


def require_permission(
    permission: str,
    *,
    require_tenant: bool = True,
    require_location: bool = False,
) -> Callable[..., AuthContext]:
    def _dep(
        request: Request,
        principal: UserPrincipal = Depends(get_current_user),
        db: Session = Depends(get_db),
        x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
        x_location_id: str | None = Header(default=None, alias="X-Location-ID"),
    ) -> AuthContext:
        path_tenant = request.path_params.get("tenant_id")
        path_location = request.path_params.get("location_id")

        if path_tenant and x_tenant_id and str(path_tenant) != str(x_tenant_id):
            raise ForbiddenError("Conflicting tenant context in path and header")
        if path_location and x_location_id and str(path_location) != str(x_location_id):
            raise ForbiddenError("Conflicting location context in path and header")

        tenant_raw = path_tenant or x_tenant_id
        location_raw = path_location or x_location_id or request.query_params.get("location_id")

        tenant_uuid = _parse_uuid(tenant_raw, "tenant_id") if tenant_raw else None
        location_uuid = _parse_uuid(location_raw, "location_id") if location_raw else None

        if require_tenant and tenant_uuid is None:
            raise ForbiddenError("Tenant context is required", code="TENANT_REQUIRED")
        if require_location and location_uuid is None:
            raise ForbiddenError("Location context is required", code="LOCATION_REQUIRED")

        decision = authorize_request(
            db,
            AuthorizeRequest(
                user_id=principal.user_id,
                permission=permission,
                tenant_id=tenant_uuid,
                location_id=location_uuid,
                authz_version=principal.authz_version,
            ),
        )
        if not decision.allowed:
            raise ForbiddenError(decision.reason or f"Missing permission: {permission}")

        return AuthContext(
            user_id=principal.user_id,
            email=principal.email,
            tenant_id=decision.tenant_id,
            location_id=decision.location_id,
            resolved_scope=decision.resolved_scope,
            permissions=tuple(decision.permissions),
            is_platform_admin=decision.is_platform_admin,
            authz_version=decision.authz_version,
        )

    return _dep


def require_service_auth(
    x_service_auth: str | None = Header(default=None, alias="X-Service-Authorization"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> ServicePrincipal:
    raw = x_service_auth or authorization
    if not raw or not raw.lower().startswith("bearer "):
        raise UnauthorizedError("Missing internal service token")
    token = raw.split(" ", 1)[1].strip()
    return get_token_verifier().verify_service_token(token)


def _parse_uuid(value: str, label: str) -> UUID:
    try:
        return UUID(str(value))
    except ValueError as exc:
        raise ForbiddenError(f"Invalid {label} UUID format") from exc
