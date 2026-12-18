from functools import lru_cache

from kim_common.authz import AuthzClient, build_auth_dependencies
from kim_common.http_client import ServiceHttpClient
from kim_common.jwt_verify import JWKSVerifier
from app.config import get_settings


@lru_cache
def get_http_client() -> ServiceHttpClient:
    settings = get_settings()
    return ServiceHttpClient(
        service_name=settings.service_name,
        identity_service_url=settings.identity_service_url,
        service_secret=settings.internal_service_secret,
    )


@lru_cache
def get_verifier() -> JWKSVerifier:
    settings = get_settings()
    return JWKSVerifier(
        jwks_url=settings.jwks_url,
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        public_key_pem=settings.jwt_public_key_pem,
    )


@lru_cache
def get_authz_client() -> AuthzClient:
    settings = get_settings()
    return AuthzClient(
        identity_service_url=settings.identity_service_url,
        http_client=get_http_client(),
        cache_ttl_seconds=settings.authz_cache_ttl_seconds,
    )


get_current_user, require_permission, require_service_auth = build_auth_dependencies(
    get_verifier(), get_authz_client()
)
