from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from kim_contracts.authz import ScopeType
from kim_contracts.inventory import LocationStockSummary
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from kim_common.errors import ForbiddenError
from app.config import get_settings
from app.db import get_db
from app.deps import require_permission
from app.models import Ingredient, StockBatch, StockMovement
from app.schemas import (
    AdjustStockRequest,
    BatchReceiveRequest,
    BatchResponse,
    CategoryCreateRequest,
    CategoryResponse,
    ConsumeStockRequest,
    IngredientCreateRequest,
    IngredientResponse,
    IngredientUpdateRequest,
    MovementResponse,
    ThresholdResponse,
    ThresholdSetRequest,
)
from app.services import inventory_service

router = APIRouter(prefix="/api/v1", tags=["Inventory"])


def _to_ingredient_resp(ing: Ingredient) -> IngredientResponse:
    return IngredientResponse(
        id=ing.id,
        tenant_id=ing.tenant_id,
        category_id=ing.category_id,
        category_name=ing.category.name if ing.category else None,
        name=ing.name,
        description=ing.description,
        default_unit=ing.default_unit,
        storage_info=ing.storage_info,
        is_active=ing.is_active,
        created_at=ing.created_at,
    )


def _to_batch_resp(b: StockBatch) -> BatchResponse:
    today = date.today()
    return BatchResponse(
        id=b.id,
        tenant_id=b.tenant_id,
        location_id=b.location_id,
        ingredient_id=b.ingredient_id,
        ingredient_name=b.ingredient.name if b.ingredient else "",
        initial_quantity=b.initial_quantity,
        remaining_quantity=b.remaining_quantity,
        unit=b.unit,
        unit_cost=b.unit_cost,
        received_at=b.received_at,
        expiry_date=b.expiry_date,
        purchase_reference=b.purchase_reference,
        is_expired=bool(b.expiry_date and b.expiry_date < today),
    )


def _to_movement_resp(m: StockMovement, ingredient_name: str) -> MovementResponse:
    return MovementResponse(
        id=m.id,
        tenant_id=m.tenant_id,
        location_id=m.location_id,
        ingredient_id=m.ingredient_id,
        ingredient_name=ingredient_name,
        batch_id=m.batch_id,
        movement_type=m.movement_type,
        quantity=m.quantity,
        unit=m.unit,
        reason=m.reason,
        source_type=m.source_type,
        source_reference=m.source_reference,
        actor_user_id=m.actor_user_id,
        created_at=m.created_at,
    )


@router.get("/ingredients/categories", response_model=list[CategoryResponse])
def list_categories(
    ctx: AuthContext = Depends(require_permission("inventory.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[CategoryResponse]:
    rows = inventory_service.list_categories(db, tenant_id=ctx.tenant_id)  # type: ignore[arg-type]
    return [
        CategoryResponse(
            id=c.id, tenant_id=c.tenant_id, name=c.name, description=c.description, created_at=c.created_at
        )
        for c in rows
    ]


@router.post("/ingredients/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreateRequest,
    ctx: AuthContext = Depends(require_permission("inventory.create", require_tenant=True)),
    db: Session = Depends(get_db),
) -> CategoryResponse:
    c = inventory_service.create_category(db, tenant_id=ctx.tenant_id, payload=payload)  # type: ignore[arg-type]
    return CategoryResponse(
        id=c.id, tenant_id=c.tenant_id, name=c.name, description=c.description, created_at=c.created_at
    )


@router.get("/ingredients", response_model=list[IngredientResponse])
def list_ingredients(
    active_only: bool = False,
    ctx: AuthContext = Depends(require_permission("inventory.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[IngredientResponse]:
    rows = inventory_service.list_ingredients(db, tenant_id=ctx.tenant_id, active_only=active_only)  # type: ignore[arg-type]
    return [_to_ingredient_resp(i) for i in rows]


@router.post("/ingredients", response_model=IngredientResponse, status_code=status.HTTP_201_CREATED)
def create_ingredient(
    payload: IngredientCreateRequest,
    ctx: AuthContext = Depends(require_permission("inventory.create", require_tenant=True)),
    db: Session = Depends(get_db),
) -> IngredientResponse:
    ing = inventory_service.create_ingredient(db, tenant_id=ctx.tenant_id, payload=payload)  # type: ignore[arg-type]
    return _to_ingredient_resp(ing)


@router.patch("/ingredients/{ingredient_id}", response_model=IngredientResponse)
def update_ingredient(
    ingredient_id: UUID,
    payload: IngredientUpdateRequest,
    ctx: AuthContext = Depends(require_permission("inventory.update", require_tenant=True)),
    db: Session = Depends(get_db),
) -> IngredientResponse:
    ing = inventory_service.update_ingredient(
        db, tenant_id=ctx.tenant_id, ingredient_id=ingredient_id, payload=payload  # type: ignore[arg-type]
    )
    return _to_ingredient_resp(ing)


@router.post("/stock/batches", response_model=BatchResponse, status_code=status.HTTP_201_CREATED)
def receive_stock_batch(
    payload: BatchReceiveRequest,
    ctx: AuthContext = Depends(require_permission("inventory.create", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> BatchResponse:
    batch = inventory_service.receive_batch(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        payload=payload,
    )
    return _to_batch_resp(batch)


@router.get("/stock/batches", response_model=list[BatchResponse])
def list_stock_batches(
    ingredient_id: UUID | None = None,
    include_empty: bool = False,
    ctx: AuthContext = Depends(require_permission("inventory.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[BatchResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required for location-scoped access")
    batches = inventory_service.list_batches(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,
        ingredient_id=ingredient_id,
        include_empty=include_empty,
    )
    return [_to_batch_resp(b) for b in batches]


@router.post("/stock/consume", response_model=list[MovementResponse])
def consume_stock(
    payload: ConsumeStockRequest,
    ctx: AuthContext = Depends(require_permission("inventory.consume", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> list[MovementResponse]:
    ing = inventory_service.get_ingredient(db, tenant_id=ctx.tenant_id, ingredient_id=payload.ingredient_id)  # type: ignore[arg-type]
    movements, _ = inventory_service.consume_stock_fefo(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        payload=payload,
    )
    db.commit()
    return [_to_movement_resp(m, ing.name) for m in movements]


@router.post("/stock/adjust", response_model=list[MovementResponse])
def adjust_stock(
    payload: AdjustStockRequest,
    ctx: AuthContext = Depends(require_permission("inventory.adjust", require_tenant=True, require_location=True, fresh=True)),
    db: Session = Depends(get_db),
) -> list[MovementResponse]:
    ing = inventory_service.get_ingredient(db, tenant_id=ctx.tenant_id, ingredient_id=payload.ingredient_id)  # type: ignore[arg-type]
    movements = inventory_service.adjust_stock(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        payload=payload,
    )
    return [_to_movement_resp(m, ing.name) for m in movements]


@router.put("/stock/thresholds", response_model=ThresholdResponse)
def set_threshold(
    payload: ThresholdSetRequest,
    ctx: AuthContext = Depends(require_permission("inventory.update", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> ThresholdResponse:
    row = inventory_service.set_threshold(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        payload=payload,
    )
    return ThresholdResponse(
        id=row.id,
        tenant_id=row.tenant_id,
        location_id=row.location_id,
        ingredient_id=row.ingredient_id,
        min_quantity=row.min_quantity,
        max_quantity=row.max_quantity,
        unit=row.unit,
        updated_at=row.updated_at,
    )


@router.get("/inventory/summary", response_model=list[LocationStockSummary])
def get_inventory_summary(
    low_stock_only: bool = False,
    warning_days: int = Query(default=get_settings().default_expiry_warning_days, ge=0, le=90),
    ctx: AuthContext = Depends(require_permission("inventory.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[LocationStockSummary]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required for location-scoped access")
    return inventory_service.get_stock_summary(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,
        warning_days=warning_days,
        low_stock_only=low_stock_only,
    )


@router.get("/stock/movements", response_model=list[MovementResponse])
def list_movements(
    ingredient_id: UUID | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    ctx: AuthContext = Depends(require_permission("inventory.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[MovementResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required for location-scoped access")
    rows = inventory_service.list_movements(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,
        ingredient_id=ingredient_id,
        limit=limit,
    )
    return [_to_movement_resp(m, name) for m, name in rows]
