import asyncio
import time
from typing import Any

import httpx
from kim_contracts.authz import ServiceTokenRequest

from kim_common.errors import UpstreamUnavailableError
from kim_common.logging import get_request_id


class ServiceHttpClient:
    """Async HTTP client for inter-service calls with timeouts, retries, and service auth."""

    def __init__(
        self,
        service_name: str,
        identity_service_url: str,
        service_secret: str,
        timeout_seconds: float = 10.0,
        max_retries: int = 2,
    ) -> None:
        self.service_name = service_name
        self.identity_service_url = identity_service_url.rstrip("/")
        self.service_secret = service_secret
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self._service_token: str | None = None
        self._token_expires_at: float = 0.0

    async def get_service_token(self, target_audience: str = "kim-internal") -> str:
        now = time.monotonic()
        if self._service_token and now < self._token_expires_at - 30:
            return self._service_token

        payload = ServiceTokenRequest(
            service_name=self.service_name,
            service_secret=self.service_secret,
            target_audience=target_audience,
        ).model_dump(mode="json")

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            try:
                resp = await client.post(f"{self.identity_service_url}/internal/service-tokens", json=payload)
                resp.raise_for_status()
            except httpx.HTTPError as exc:
                raise UpstreamUnavailableError("Identity service unavailable for service authentication") from exc
            data = resp.json()
            self._service_token = data["access_token"]
            self._token_expires_at = now + int(data.get("expires_in", 300))
            return self._service_token

    async def request(
        self,
        method: str,
        url: str,
        *,
        json: Any = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
        idempotency_key: str | None = None,
        include_service_auth: bool = True,
    ) -> httpx.Response:
        req_headers = dict(headers or {})
        req_id = get_request_id()
        if req_id and "X-Request-ID" not in req_headers:
            req_headers["X-Request-ID"] = req_id
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        if include_service_auth:
            token = await self.get_service_token()
            req_headers["X-Service-Authorization"] = f"Bearer {token}"

        retryable = method.upper() in {"GET", "HEAD", "OPTIONS"} or bool(idempotency_key)
        attempts = self.max_retries + 1 if retryable else 1

        last_exc: Exception | None = None
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            for attempt in range(attempts):
                try:
                    resp = await client.request(method, url, json=json, params=params, headers=req_headers)
                    if resp.status_code >= 500 and retryable and attempt < attempts - 1:
                        await asyncio.sleep(0.2 * (2**attempt))
                        continue
                    return resp
                except (httpx.ConnectError, httpx.TimeoutException) as exc:
                    last_exc = exc
                    if attempt < attempts - 1:
                        await asyncio.sleep(0.2 * (2**attempt))
                        continue
                    raise UpstreamUnavailableError(f"Service request failed: {url}") from exc
        raise UpstreamUnavailableError(f"Service request failed: {url}") from last_exc
