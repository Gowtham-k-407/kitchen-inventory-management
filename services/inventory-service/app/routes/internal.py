from uuid import UUID

from fastapi import APIRouter, Depends, Header
from kim_contracts.authz import ServicePrincipal
from kim_contracts.inventory import (
    BatchAvailabilityDTO,
    IngredientSummary,
    InternalBatchReceiveRequest,
    InternalBatchReceiveResponse,
    LocationStockSummary,
)
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_service_auth
from app.services import inventory_service

router = APIRouter(prefix="/internal", tags=["Internal Inventory"])


@router.get("/ingredients", response_model=list[IngredientSummary])
def internal_list_ingredients(
    tenant_id: UUID,
    _service: ServicePrincipal = Depends(require_service_auth()),
    db: Session = Depends(get_db),
) -> list[IngredientSummary]:
    rows = inventory_service.list_ingredients(db, tenant_id=tenant_id, active_only=True)
    return [
        IngredientSummary(
            id=i.id,
            tenant_id=i.tenant_id,
            name=i.name,
            category_name=i.category.name if i.category else None,
            default_unit=i.default_unit,
            is_active=i.is_active,
        )
        for i in rows
    ]


@router.get("/stock-summary", response_model=list[LocationStockSummary])
def internal_stock_summary(
    tenant_id: UUID,
    location_id: UUID | None = None,
    _service: ServicePrincipal = Depends(require_service_auth()),
    db: Session = Depends(get_db),
) -> list[LocationStockSummary]:
    return inventory_service.get_stock_summary(db, tenant_id=tenant_id, location_id=location_id)


@router.get("/batches", response_model=list[BatchAvailabilityDTO])
def internal_batches(
    tenant_id: UUID,
    location_id: UUID | None = None,
    include_expired: bool = False,
    _service: ServicePrincipal = Depends(require_service_auth()),
    db: Session = Depends(get_db),
) -> list[BatchAvailabilityDTO]:
    return inventory_service.get_internal_batch_availability(
        db, tenant_id=tenant_id, location_id=location_id, include_expired=include_expired
    )


@router.post("/batches/receive", response_model=InternalBatchReceiveResponse)
def internal_receive_batches(
    payload: InternalBatchReceiveRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    _service: ServicePrincipal = Depends(require_service_auth({"procurement-service"})),
    db: Session = Depends(get_db),
) -> InternalBatchReceiveResponse:
    return inventory_service.internal_receive_batches(
        db, payload=payload, idempotency_key=idempotency_key
    )
