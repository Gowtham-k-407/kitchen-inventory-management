import time
from dataclasses import dataclass
from typing import Callable
from uuid import UUID

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from kim_contracts.authz import AuthorizeRequest, AuthorizeResponse, ScopeType, ServicePrincipal, UserPrincipal

from kim_common.errors import ForbiddenError, UnauthorizedError, UpstreamUnavailableError
from kim_common.http_client import ServiceHttpClient
from kim_common.jwt_verify import JWKSVerifier

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthContext:
    user_id: UUID
    email: str
    tenant_id: UUID | None
    location_id: UUID | None
    resolved_scope: ScopeType | None
    permissions: tuple[str, ...]
    is_platform_admin: bool
    authz_version: int


class AuthzClient:
    """Calls Identity Service /internal/authorize with optional short-TTL caching keyed by authz_version."""

    def __init__(
        self,
        identity_service_url: str,
        http_client: ServiceHttpClient,
        cache_ttl_seconds: int = 15,
    ) -> None:
        self.identity_service_url = identity_service_url.rstrip("/")
        self.http_client = http_client
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: dict[tuple[Any, ...], tuple[float, AuthorizeResponse]] = {}

    async def authorize(
        self,
        req: AuthorizeRequest,
        *,
        fresh: bool = False,
    ) -> AuthorizeResponse:
        cache_key = (
            str(req.user_id),
            req.permission,
            str(req.tenant_id) if req.tenant_id else None,
            str(req.location_id) if req.location_id else None,
            req.authz_version,
        )
        now = time.monotonic()
        if not fresh and self.cache_ttl_seconds > 0:
            cached = self._cache.get(cache_key)
            if cached and now < cached[0]:
                return cached[1]

        resp = await self.http_client.request(
            "POST",
            f"{self.identity_service_url}/internal/authorize",
            json=req.model_dump(mode="json"),
        )
        if resp.status_code != 200:
            raise UpstreamUnavailableError("Authorization check failed against Identity Service")

        result = AuthorizeResponse.model_validate(resp.json())
        if not fresh and self.cache_ttl_seconds > 0 and result.allowed:
            self._cache[cache_key] = (now + self.cache_ttl_seconds, result)
        return result


def build_auth_dependencies(
    verifier: JWKSVerifier,
    authz_client: AuthzClient,
) -> tuple[Callable[..., UserPrincipal], Callable[..., Callable[..., AuthContext]], Callable[..., ServicePrincipal]]:
    def get_current_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    ) -> UserPrincipal:
        if not credentials or credentials.scheme.lower() != "bearer":
            raise UnauthorizedError("Missing Bearer authentication token")
        return verifier.verify_user_token(credentials.credentials)

    def require_permission(
        permission: str,
        *,
        require_tenant: bool = True,
        require_location: bool = False,
        fresh: bool = False,
    ) -> Callable[..., AuthContext]:
        async def _dependency(
            request: Request,
            principal: UserPrincipal = Depends(get_current_user),
            x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
            x_location_id: str | None = Header(default=None, alias="X-Location-ID"),
        ) -> AuthContext:
            path_tenant = request.path_params.get("tenant_id")
            path_location = request.path_params.get("location_id")

            tenant_raw = path_tenant or x_tenant_id
            if path_tenant and x_tenant_id and str(path_tenant) != str(x_tenant_id):
                raise ForbiddenError("Conflicting tenant context in path and header")

            location_raw = path_location or x_location_id or request.query_params.get("location_id")
            if path_location and x_location_id and str(path_location) != str(x_location_id):
                raise ForbiddenError("Conflicting location context in path and header")

            tenant_uuid = _parse_uuid(tenant_raw, "tenant_id") if tenant_raw else None
            location_uuid = _parse_uuid(location_raw, "location_id") if location_raw else None

            if require_tenant and tenant_uuid is None:
                raise ForbiddenError("Tenant context (X-Tenant-ID) is required", code="TENANT_REQUIRED")
            if require_location and location_uuid is None:
                raise ForbiddenError("Location context (X-Location-ID) is required", code="LOCATION_REQUIRED")

            decision = await authz_client.authorize(
                AuthorizeRequest(
                    user_id=principal.user_id,
                    permission=permission,
                    tenant_id=tenant_uuid,
                    location_id=location_uuid,
                    authz_version=principal.authz_version,
                ),
                fresh=fresh,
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

        return _dependency

    def require_service_auth(
        allowed_services: set[str] | None = None,
    ) -> Callable[..., ServicePrincipal]:
        def _service_dep(
            x_service_auth: str | None = Header(default=None, alias="X-Service-Authorization"),
            authorization: str | None = Header(default=None, alias="Authorization"),
        ) -> ServicePrincipal:
            raw = x_service_auth or authorization
            if not raw or not raw.lower().startswith("bearer "):
                raise UnauthorizedError("Missing internal service token")
            token = raw.split(" ", 1)[1].strip()
            principal = verifier.verify_service_token(token)
            if allowed_services is not None and principal.service_name not in allowed_services:
                raise ForbiddenError(f"Service '{principal.service_name}' is not authorized")
            return principal

        return _service_dep

    return get_current_user, require_permission, require_service_auth


def _parse_uuid(value: str, label: str) -> UUID:
    try:
        return UUID(str(value))
    except ValueError as exc:
        raise ForbiddenError(f"Invalid {label} UUID format") from exc
