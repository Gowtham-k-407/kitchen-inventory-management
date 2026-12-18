from uuid import UUID

from fastapi import APIRouter, Depends, status
from kim_contracts.authz import ScopeType
from kim_contracts.billing import NormalizedSaleRecordDTO
from kim_contracts.inventory import LocationStockSummary
from kim_contracts.recipe import DishRecipeDTO
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from kim_common.errors import ForbiddenError
from app.config import get_settings
from app.db import get_db
from app.deps import get_http_client, require_permission
from app.models import ForecastRun
from app.schemas import (
    ForecastResultResponse,
    ForecastRunRequest,
    ForecastRunResponse,
    ModelMetricResponse,
    ReplenishmentResponse,
)
from app.services import forecasting_service

router = APIRouter(prefix="/api/v1/forecasts", tags=["Demand Forecasting"])


def _to_run_resp(run: ForecastRun) -> ForecastRunResponse:
    return ForecastRunResponse(
        id=run.id,
        tenant_id=run.tenant_id,
        location_id=run.location_id,
        horizon_days=run.horizon_days,
        status=run.status,
        data_sufficiency=run.data_sufficiency,
        history_days_count=run.history_days_count,
        notes=run.notes,
        created_at=run.created_at,
        results=[ForecastResultResponse.model_validate(r, from_attributes=True) for r in run.results],
        metrics=[ModelMetricResponse.model_validate(m, from_attributes=True) for m in run.metrics],
        replenishments=[ReplenishmentResponse.model_validate(rep, from_attributes=True) for rep in run.replenishments],
    )


async def fetch_upstream_inputs(
    *, tenant_id: UUID, location_id: UUID
) -> tuple[list[NormalizedSaleRecordDTO], list[DishRecipeDTO], list[LocationStockSummary]]:
    settings = get_settings()
    client = get_http_client()

    sales_resp = await client.request(
        "GET",
        f"{settings.billing_service_url.rstrip('/')}/internal/sales",
        params={"tenant_id": str(tenant_id), "location_id": str(location_id)},
    )
    sales = (
        [NormalizedSaleRecordDTO.model_validate(x) for x in sales_resp.json()]
        if sales_resp.status_code == 200
        else []
    )

    recipes_resp = await client.request(
        "GET",
        f"{settings.recipe_service_url.rstrip('/')}/internal/dishes",
        params={"tenant_id": str(tenant_id)},
    )
    recipes = (
        [DishRecipeDTO.model_validate(x) for x in recipes_resp.json()]
        if recipes_resp.status_code == 200
        else []
    )

    stock_resp = await client.request(
        "GET",
        f"{settings.inventory_service_url.rstrip('/')}/internal/stock-summary",
        params={"tenant_id": str(tenant_id), "location_id": str(location_id)},
    )
    stock = (
        [LocationStockSummary.model_validate(x) for x in stock_resp.json()]
        if stock_resp.status_code == 200
        else []
    )
    return sales, recipes, stock


@router.post("/run", response_model=ForecastRunResponse, status_code=status.HTTP_201_CREATED)
async def trigger_forecast(
    payload: ForecastRunRequest = ForecastRunRequest(),
    ctx: AuthContext = Depends(require_permission("forecast.run", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> ForecastRunResponse:
    sales, recipes, stock = await fetch_upstream_inputs(
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
    )
    run = forecasting_service.generate_forecast_run(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        sales_records=sales,
        recipes=recipes,
        stock_summaries=stock,
        req=payload,
    )
    return _to_run_resp(run)


@router.get("/runs", response_model=list[ForecastRunResponse])
def list_runs(
    ctx: AuthContext = Depends(require_permission("forecast.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[ForecastRunResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required")
    rows = forecasting_service.list_forecast_runs(
        db, tenant_id=ctx.tenant_id, location_id=ctx.location_id  # type: ignore[arg-type]
    )
    return [_to_run_resp(r) for r in rows]


@router.get("/runs/{run_id}", response_model=ForecastRunResponse)
def get_run(
    run_id: UUID,
    ctx: AuthContext = Depends(require_permission("forecast.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> ForecastRunResponse:
    run = forecasting_service.get_forecast_run(db, tenant_id=ctx.tenant_id, run_id=run_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != run.location_id:
        raise ForbiddenError("Forecast run belongs to another location")
    return _to_run_resp(run)
