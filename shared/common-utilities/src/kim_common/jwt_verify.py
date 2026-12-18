import time
from typing import Any
from uuid import UUID

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm
from kim_contracts.authz import ServicePrincipal, UserPrincipal

from kim_common.errors import UnauthorizedError


class JWKSVerifier:
    """Verifies RS256 JWTs using Identity Service's JWKS endpoint or an explicit PEM public key."""

    def __init__(
        self,
        jwks_url: str,
        issuer: str = "kim-identity",
        audience: str = "kim-platform",
        public_key_pem: str | None = None,
        cache_ttl_seconds: int = 300,
    ) -> None:
        self.jwks_url = jwks_url
        self.issuer = issuer
        self.audience = audience
        self.public_key_pem = public_key_pem
        self.cache_ttl_seconds = cache_ttl_seconds
        self._keys_by_kid: dict[str, Any] = {}
        self._last_fetched: float = 0.0

    def _fetch_jwks(self, force: bool = False) -> None:
        now = time.monotonic()
        if not force and self._keys_by_kid and (now - self._last_fetched) < self.cache_ttl_seconds:
            return
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.get(self.jwks_url)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            if not self._keys_by_kid:
                raise UnauthorizedError("Unable to verify token signing keys") from exc
            return

        keys: dict[str, Any] = {}
        for jwk in payload.get("keys", []):
            kid = jwk.get("kid")
            if kid and jwk.get("kty") == "RSA":
                keys[kid] = RSAAlgorithm.from_jwk(jwk)
        if keys:
            self._keys_by_kid = keys
            self._last_fetched = now

    def _resolve_key(self, token: str) -> Any:
        if self.public_key_pem:
            return self.public_key_pem

        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Malformed JWT header") from exc

        kid = header.get("kid")
        self._fetch_jwks(force=False)
        if kid and kid not in self._keys_by_kid:
            self._fetch_jwks(force=True)

        if kid and kid in self._keys_by_kid:
            return self._keys_by_kid[kid]
        if len(self._keys_by_kid) == 1:
            return next(iter(self._keys_by_kid.values()))
        raise UnauthorizedError("Unknown signing key")

    def decode_token(self, token: str, expected_audience: str | None = None) -> dict[str, Any]:
        key = self._resolve_key(token)
        aud = expected_audience or self.audience
        try:
            return jwt.decode(
                token,
                key=key,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=aud,
                options={"require": ["sub", "iss", "aud", "exp", "iat", "jti"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise UnauthorizedError("Token has expired", code="TOKEN_EXPIRED") from exc
        except jwt.PyJWTError as exc:
            raise UnauthorizedError("Invalid authentication token", code="INVALID_TOKEN") from exc

    def verify_user_token(self, token: str) -> UserPrincipal:
        claims = self.decode_token(token, expected_audience=self.audience)
        if claims.get("token_type", "access") != "access":
            raise UnauthorizedError("Invalid token type", code="INVALID_TOKEN_TYPE")
        try:
            active_tenant = claims.get("tenant_id")
            return UserPrincipal(
                user_id=UUID(claims["sub"]),
                email=str(claims.get("email", "")),
                token_jti=str(claims["jti"]),
                token_type="access",
                authz_version=int(claims.get("ver", 1)),
                active_tenant_id=UUID(active_tenant) if active_tenant else None,
            )
        except Exception as exc:
            raise UnauthorizedError("Invalid token claims") from exc

    def verify_service_token(self, token: str, expected_audience: str = "kim-internal") -> ServicePrincipal:
        claims = self.decode_token(token, expected_audience=expected_audience)
        if claims.get("token_type") != "service":
            raise UnauthorizedError("Service token required", code="INVALID_SERVICE_TOKEN")
        return ServicePrincipal(
            service_name=str(claims["sub"]),
            token_jti=str(claims["jti"]),
            audience=claims.get("aud"),
        )
