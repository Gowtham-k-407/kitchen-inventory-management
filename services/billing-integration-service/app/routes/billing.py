from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, status
from kim_contracts.authz import ScopeType
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from kim_common.errors import ForbiddenError
from app.adapters import RestAPIPOSAdapter
from app.config import get_settings
from app.db import get_db
from app.deps import get_http_client, require_permission
from app.schemas import (
    ImportedSaleResponse,
    ImportJobResponse,
    ManualSalesBatchRequest,
    POSIntegrationCreateRequest,
    POSIntegrationResponse,
    WebhookSalesPayload,
)
from app.services import billing_service

router = APIRouter(prefix="/api/v1", tags=["Billing & POS Integration"])


async def _fetch_dish_map(tenant_id: UUID) -> dict[str, UUID]:
    try:
        recipe_url = get_settings().recipe_service_url.rstrip("/")
        resp = await get_http_client().request(
            "GET", f"{recipe_url}/internal/dishes", params={"tenant_id": str(tenant_id)}
        )
        if resp.status_code == 200:
            return {d["dish_name"].strip().lower(): UUID(d["dish_id"]) for d in resp.json()}
    except Exception:
        pass
    return {}


@router.get("/pos/integrations", response_model=list[POSIntegrationResponse])
def list_integrations(
    ctx: AuthContext = Depends(require_permission("billing.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[POSIntegrationResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required")
    rows = billing_service.list_integrations(
        db, tenant_id=ctx.tenant_id, location_id=ctx.location_id  # type: ignore[arg-type]
    )
    return [
        POSIntegrationResponse(
            id=r.id,
            tenant_id=r.tenant_id,
            location_id=r.location_id,
            provider_name=r.provider_name,
            integration_type=r.integration_type,
            status=r.status,
            config_json=r.config_json or {},
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/pos/integrations", response_model=POSIntegrationResponse, status_code=status.HTTP_201_CREATED)
def create_integration(
    payload: POSIntegrationCreateRequest,
    ctx: AuthContext = Depends(require_permission("billing.manage", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> POSIntegrationResponse:
    r = billing_service.create_integration(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        payload=payload,
    )
    return POSIntegrationResponse(
        id=r.id,
        tenant_id=r.tenant_id,
        location_id=r.location_id,
        provider_name=r.provider_name,
        integration_type=r.integration_type,
        status=r.status,
        config_json=r.config_json or {},
        created_at=r.created_at,
    )


@router.post("/pos/integrations/{integration_id}/sync")
def sync_external_rest_pos(
    integration_id: UUID,
    ctx: AuthContext = Depends(require_permission("billing.import", require_tenant=True, require_location=True)),
) -> dict:
    # Explicitly informs caller if external provider isn't wired rather than faking data
    RestAPIPOSAdapter().parse({})
    return {}


@router.post("/sales/manual", response_model=ImportJobResponse, status_code=status.HTTP_201_CREATED)
async def import_manual_sales(
    payload: ManualSalesBatchRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: AuthContext = Depends(require_permission("billing.import", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> ImportJobResponse:
    dish_map = await _fetch_dish_map(ctx.tenant_id)  # type: ignore[arg-type]
    job = billing_service.ingest_manual_sales(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        payload=payload,
        dish_id_by_name=dish_map,
        idempotency_key=idempotency_key,
    )
    return ImportJobResponse.model_validate(job, from_attributes=True)


@router.post("/sales/import-csv", response_model=ImportJobResponse, status_code=status.HTTP_201_CREATED)
async def import_csv_sales(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: AuthContext = Depends(require_permission("billing.import", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> ImportJobResponse:
    raw_bytes = await request.body()
    csv_text = raw_bytes.decode("utf-8", errors="replace")
    dish_map = await _fetch_dish_map(ctx.tenant_id)  # type: ignore[arg-type]
    job = billing_service.ingest_csv_sales(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        csv_text=csv_text,
        dish_id_by_name=dish_map,
        idempotency_key=idempotency_key,
    )
    return ImportJobResponse.model_validate(job, from_attributes=True)


@router.post("/pos/webhook", response_model=ImportJobResponse, status_code=status.HTTP_201_CREATED)
async def ingest_webhook(
    payload: WebhookSalesPayload,
    x_webhook_secret: str | None = Header(default=None, alias="X-Webhook-Secret"),
    ctx: AuthContext = Depends(require_permission("billing.import", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> ImportJobResponse:
    dish_map = await _fetch_dish_map(ctx.tenant_id)  # type: ignore[arg-type]
    job = billing_service.ingest_webhook_sales(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        provider_name=payload.provider_name,
        webhook_secret=x_webhook_secret,
        events=payload.events,
        actor_user_id=ctx.user_id,
        dish_id_by_name=dish_map,
    )
    return ImportJobResponse.model_validate(job, from_attributes=True)


@router.get("/sales/import-jobs", response_model=list[ImportJobResponse])
def list_import_jobs(
    ctx: AuthContext = Depends(require_permission("billing.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[ImportJobResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required")
    jobs = billing_service.list_import_jobs(
        db, tenant_id=ctx.tenant_id, location_id=ctx.location_id  # type: ignore[arg-type]
    )
    return [ImportJobResponse.model_validate(j, from_attributes=True) for j in jobs]


@router.get("/sales", response_model=list[ImportedSaleResponse])
def list_sales(
    start_date: date | None = None,
    end_date: date | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    ctx: AuthContext = Depends(require_permission("billing.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[ImportedSaleResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required")
    rows = billing_service.list_sales(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )
    return [ImportedSaleResponse.model_validate(s, from_attributes=True) for s in rows]
