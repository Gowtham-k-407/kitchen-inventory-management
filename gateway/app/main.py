from collections import defaultdict, deque
import threading
import time

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from kim_contracts.common import HealthResponse

from kim_common.errors import NotFoundError, RateLimitError, UpstreamUnavailableError, register_exception_handlers
from kim_common.logging import RequestContextMiddleware, configure_logging, get_request_id
from app.config import get_settings

settings = get_settings()
configure_logging(settings.service_name, settings.log_level)

app = FastAPI(title="KIM API Gateway", version="0.1.0")
app.add_middleware(RequestContextMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)


class _GatewayRateLimiter:
    def __init__(self, max_requests: int, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.max_requests:
                return False
            q.append(now)
            return True


_limiter = _GatewayRateLimiter(settings.rate_limit_requests_per_minute)


def resolve_upstream(path: str) -> str | None:
    prefixes: list[tuple[str, str]] = [
        ("/api/v1/auth", settings.identity_service_url),
        ("/api/v1/tenants", settings.identity_service_url),
        ("/api/v1/permissions", settings.identity_service_url),
        ("/api/v1/invitations", settings.identity_service_url),
        ("/api/v1/platform", settings.identity_service_url),
        ("/api/v1/ingredients", settings.inventory_service_url),
        ("/api/v1/inventory", settings.inventory_service_url),
        ("/api/v1/stock", settings.inventory_service_url),
        ("/api/v1/transfers", settings.inventory_service_url),
        ("/api/v1/dishes", settings.recipe_service_url),
        ("/api/v1/recipes", settings.recipe_service_url),
        ("/api/v1/cuisines", settings.recipe_service_url),
        ("/api/v1/pos", settings.billing_service_url),
        ("/api/v1/sales", settings.billing_service_url),
        ("/api/v1/billing", settings.billing_service_url),
        ("/api/v1/forecasts", settings.forecasting_service_url),
        ("/api/v1/expiry", settings.expiry_service_url),
        ("/api/v1/promotions", settings.expiry_service_url),
        ("/api/v1/vendors", settings.vendor_service_url),
        ("/api/v1/procurement", settings.procurement_service_url),
        ("/api/v1/purchase-orders", settings.procurement_service_url),
        ("/api/v1/requisitions", settings.procurement_service_url),
    ]
    for prefix, base_url in prefixes:
        if path == prefix or path.startswith(f"{prefix}/"):
            return base_url.rstrip("/")
    return None


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(service=settings.service_name, status="ok", database="n/a")


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
async def proxy_api(rest: str, request: Request) -> Response:
    client_ip = request.client.host if request.client else "unknown"
    if not _limiter.allow(client_ip):
        raise RateLimitError("Gateway rate limit exceeded")

    full_path = f"/api/{rest}"
    upstream = resolve_upstream(full_path)
    if upstream is None:
        raise NotFoundError(f"No route registered for {full_path}")

    target_url = f"{upstream}{full_path}"
    if request.url.query:
        target_url = f"{target_url}?{request.url.query}"

    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in {"host", "content-length", "connection"}
    }
    req_id = get_request_id()
    if req_id:
        headers["X-Request-ID"] = req_id

    body = await request.body()
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            upstream_resp = await client.request(
                method=request.method,
                url=target_url,
                headers=headers,
                content=body,
            )
    except httpx.HTTPError as exc:
        raise UpstreamUnavailableError(f"Upstream service unreachable for {full_path}") from exc

    excluded = {"content-encoding", "transfer-encoding", "connection"}
    resp_headers = {k: v for k, v in upstream_resp.headers.items() if k.lower() not in excluded}
    return Response(
        content=upstream_resp.content,
        status_code=upstream_resp.status_code,
        headers=resp_headers,
        media_type=upstream_resp.headers.get("content-type"),
    )
