from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from kim_contracts.inventory import (
    BatchAvailabilityDTO,
    InternalBatchReceiveRequest,
    InternalBatchReceiveResponse,
    LocationStockSummary,
)
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import BusinessRuleError, ConflictError, NotFoundError
from kim_common.units import convert_quantity, normalize_unit
from app.models import (
    IdempotencyRecord,
    Ingredient,
    IngredientCategory,
    StockBatch,
    StockMovement,
    StockThreshold,
)
from app.schemas import (
    AdjustStockRequest,
    BatchReceiveRequest,
    CategoryCreateRequest,
    ConsumeStockRequest,
    IngredientCreateRequest,
    IngredientUpdateRequest,
    ThresholdSetRequest,
)


def create_category(db: Session, *, tenant_id: UUID, payload: CategoryCreateRequest) -> IngredientCategory:
    existing = db.scalar(
        select(IngredientCategory).where(
            IngredientCategory.tenant_id == tenant_id,
            IngredientCategory.name == payload.name.strip(),
        )
    )
    if existing:
        raise ConflictError(f"Category '{payload.name}' already exists")
    cat = IngredientCategory(
        tenant_id=tenant_id,
        name=payload.name.strip(),
        description=payload.description,
    )
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


def list_categories(db: Session, *, tenant_id: UUID) -> list[IngredientCategory]:
    return list(
        db.scalars(
            select(IngredientCategory)
            .where(IngredientCategory.tenant_id == tenant_id)
            .order_by(IngredientCategory.name.asc())
        ).all()
    )


def create_ingredient(db: Session, *, tenant_id: UUID, payload: IngredientCreateRequest) -> Ingredient:
    canonical_unit = normalize_unit(payload.default_unit)
    existing = db.scalar(
        select(Ingredient).where(Ingredient.tenant_id == tenant_id, Ingredient.name == payload.name.strip())
    )
    if existing:
        raise ConflictError(f"Ingredient '{payload.name}' already exists")

    if payload.category_id is not None:
        cat = db.scalar(
            select(IngredientCategory).where(
                IngredientCategory.id == payload.category_id,
                IngredientCategory.tenant_id == tenant_id,
            )
        )
        if cat is None:
            raise NotFoundError("Ingredient category not found in this tenant")

    ing = Ingredient(
        tenant_id=tenant_id,
        category_id=payload.category_id,
        name=payload.name.strip(),
        description=payload.description,
        default_unit=canonical_unit,
        storage_info=payload.storage_info,
    )
    db.add(ing)
    db.commit()
    return db.scalar(
        select(Ingredient).options(joinedload(Ingredient.category)).where(Ingredient.id == ing.id)
    )  # type: ignore[return-value]


def list_ingredients(db: Session, *, tenant_id: UUID, active_only: bool = False) -> list[Ingredient]:
    stmt = select(Ingredient).options(joinedload(Ingredient.category)).where(Ingredient.tenant_id == tenant_id)
    if active_only:
        stmt = stmt.where(Ingredient.is_active.is_(True))
    return list(db.scalars(stmt.order_by(Ingredient.name.asc())).all())


def get_ingredient(db: Session, *, tenant_id: UUID, ingredient_id: UUID) -> Ingredient:
    ing = db.scalar(
        select(Ingredient)
        .options(joinedload(Ingredient.category))
        .where(Ingredient.id == ingredient_id, Ingredient.tenant_id == tenant_id)
    )
    if ing is None:
        raise NotFoundError("Ingredient not found in this tenant")
    return ing


def update_ingredient(
    db: Session, *, tenant_id: UUID, ingredient_id: UUID, payload: IngredientUpdateRequest
) -> Ingredient:
    ing = get_ingredient(db, tenant_id=tenant_id, ingredient_id=ingredient_id)
    if payload.name is not None:
        ing.name = payload.name.strip()
    if payload.category_id is not None:
        cat = db.scalar(
            select(IngredientCategory).where(
                IngredientCategory.id == payload.category_id,
                IngredientCategory.tenant_id == tenant_id,
            )
        )
        if cat is None:
            raise NotFoundError("Ingredient category not found in this tenant")
        ing.category_id = payload.category_id
    if payload.description is not None:
        ing.description = payload.description
    if payload.storage_info is not None:
        ing.storage_info = payload.storage_info
    if payload.is_active is not None:
        ing.is_active = payload.is_active
    db.commit()
    return get_ingredient(db, tenant_id=tenant_id, ingredient_id=ingredient_id)


def receive_batch(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID | None,
    payload: BatchReceiveRequest,
    source_reference: str | None = None,
) -> StockBatch:
    ing = get_ingredient(db, tenant_id=tenant_id, ingredient_id=payload.ingredient_id)
    qty = convert_quantity(payload.quantity, payload.unit, ing.default_unit)
    if qty <= 0:
        raise BusinessRuleError("Quantity must be greater than zero")

    batch = StockBatch(
        tenant_id=tenant_id,
        location_id=location_id,
        ingredient_id=ing.id,
        initial_quantity=qty,
        remaining_quantity=qty,
        unit=ing.default_unit,
        unit_cost=payload.unit_cost,
        expiry_date=payload.expiry_date,
        purchase_reference=payload.purchase_reference,
    )
    db.add(batch)
    db.flush()

    db.add(
        StockMovement(
            tenant_id=tenant_id,
            location_id=location_id,
            ingredient_id=ing.id,
            batch_id=batch.id,
            movement_type="RECEIPT",
            quantity=qty,
            unit=ing.default_unit,
            reason=payload.reason.strip(),
            source_type=payload.source_type.strip(),
            source_reference=source_reference or payload.purchase_reference,
            actor_user_id=actor_user_id,
        )
    )
    db.commit()
    return db.scalar(
        select(StockBatch).options(joinedload(StockBatch.ingredient)).where(StockBatch.id == batch.id)
    )  # type: ignore[return-value]


def internal_receive_batches(
    db: Session,
    *,
    payload: InternalBatchReceiveRequest,
    idempotency_key: str | None,
) -> InternalBatchReceiveResponse:
    if idempotency_key:
        existing = db.scalar(
            select(IdempotencyRecord).where(
                IdempotencyRecord.tenant_id == payload.tenant_id,
                IdempotencyRecord.operation == "internal_batch_receive",
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            data = existing.response_json
            return InternalBatchReceiveResponse(
                idempotent_replay=True,
                batches_created=data["batches_created"],
                batch_ids=[UUID(x) for x in data["batch_ids"]],
            )

    created_ids: list[UUID] = []
    for item in payload.items:
        ing = get_ingredient(db, tenant_id=payload.tenant_id, ingredient_id=item.ingredient_id)
        qty = convert_quantity(item.quantity, item.unit, ing.default_unit)
        batch = StockBatch(
            tenant_id=payload.tenant_id,
            location_id=payload.location_id,
            ingredient_id=ing.id,
            initial_quantity=qty,
            remaining_quantity=qty,
            unit=ing.default_unit,
            unit_cost=item.unit_cost,
            expiry_date=item.expiry_date,
            purchase_reference=item.purchase_reference or payload.source_reference,
        )
        db.add(batch)
        db.flush()
        created_ids.append(batch.id)
        db.add(
            StockMovement(
                tenant_id=payload.tenant_id,
                location_id=payload.location_id,
                ingredient_id=ing.id,
                batch_id=batch.id,
                movement_type="RECEIPT",
                quantity=qty,
                unit=ing.default_unit,
                reason=payload.reason,
                source_type=payload.source_service.upper(),
                source_reference=payload.source_reference,
                actor_user_id=payload.actor_user_id,
            )
        )

    if idempotency_key:
        db.add(
            IdempotencyRecord(
                tenant_id=payload.tenant_id,
                operation="internal_batch_receive",
                idempotency_key=idempotency_key,
                response_json={
                    "batches_created": len(created_ids),
                    "batch_ids": [str(x) for x in created_ids],
                },
            )
        )

    db.commit()
    return InternalBatchReceiveResponse(
        idempotent_replay=False,
        batches_created=len(created_ids),
        batch_ids=created_ids,
    )


def consume_stock_fefo(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    payload: ConsumeStockRequest,
    movement_type: str = "CONSUMPTION",
) -> tuple[list[StockMovement], date | None]:
    """Consumes usable (non-expired) stock in FEFO order and returns movements + earliest batch expiry."""
    ing = get_ingredient(db, tenant_id=tenant_id, ingredient_id=payload.ingredient_id)
    needed = convert_quantity(payload.quantity, payload.unit, ing.default_unit)
    today = date.today()

    usable_batches = list(
        db.scalars(
            select(StockBatch)
            .where(
                StockBatch.tenant_id == tenant_id,
                StockBatch.location_id == location_id,
                StockBatch.ingredient_id == ing.id,
                StockBatch.remaining_quantity > 0,
            )
            .order_by(StockBatch.expiry_date.asc().nulls_last(), StockBatch.received_at.asc())
        ).all()
    )

    non_expired = [b for b in usable_batches if b.expiry_date is None or b.expiry_date >= today]
    total_usable = sum((b.remaining_quantity for b in non_expired), Decimal("0"))
    if total_usable < needed:
        raise BusinessRuleError(
            f"Insufficient non-expired stock for '{ing.name}': requested {needed} {ing.default_unit}, "
            f"available {total_usable} {ing.default_unit}",
            code="INSUFFICIENT_STOCK",
        )

    remaining_to_deduct = needed
    movements: list[StockMovement] = []
    earliest_expiry: date | None = None

    for batch in non_expired:
        if remaining_to_deduct <= 0:
            break
        take = min(batch.remaining_quantity, remaining_to_deduct)
        batch.remaining_quantity -= take
        remaining_to_deduct -= take
        if batch.expiry_date is not None and (earliest_expiry is None or batch.expiry_date < earliest_expiry):
            earliest_expiry = batch.expiry_date

        mv = StockMovement(
            tenant_id=tenant_id,
            location_id=location_id,
            ingredient_id=ing.id,
            batch_id=batch.id,
            movement_type=movement_type,
            quantity=take,
            unit=ing.default_unit,
            reason=payload.reason.strip(),
            source_type=payload.source_type.strip(),
            source_reference=payload.source_reference,
            actor_user_id=actor_user_id,
        )
        db.add(mv)
        movements.append(mv)

    return movements, earliest_expiry


def adjust_stock(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    payload: AdjustStockRequest,
) -> list[StockMovement]:
    ing = get_ingredient(db, tenant_id=tenant_id, ingredient_id=payload.ingredient_id)
    qty = convert_quantity(payload.quantity, payload.unit, ing.default_unit)

    if payload.adjustment_type == "ADJUSTMENT_IN":
        if payload.batch_id is not None:
            batch = db.scalar(
                select(StockBatch).where(
                    StockBatch.id == payload.batch_id,
                    StockBatch.tenant_id == tenant_id,
                    StockBatch.location_id == location_id,
                    StockBatch.ingredient_id == ing.id,
                )
            )
            if batch is None:
                raise NotFoundError("Target batch not found at this location")
            batch.remaining_quantity += qty
        else:
            batch = StockBatch(
                tenant_id=tenant_id,
                location_id=location_id,
                ingredient_id=ing.id,
                initial_quantity=qty,
                remaining_quantity=qty,
                unit=ing.default_unit,
                expiry_date=payload.expiry_date,
                purchase_reference=payload.source_reference,
            )
            db.add(batch)
            db.flush()

        mv = StockMovement(
            tenant_id=tenant_id,
            location_id=location_id,
            ingredient_id=ing.id,
            batch_id=batch.id,
            movement_type="ADJUSTMENT_IN",
            quantity=qty,
            unit=ing.default_unit,
            reason=payload.reason.strip(),
            source_type="ADJUSTMENT",
            source_reference=payload.source_reference,
            actor_user_id=actor_user_id,
        )
        db.add(mv)
        db.commit()
        return [mv]

    # Outbound adjustment or waste disposal
    if payload.batch_id is not None:
        batch = db.scalar(
            select(StockBatch).where(
                StockBatch.id == payload.batch_id,
                StockBatch.tenant_id == tenant_id,
                StockBatch.location_id == location_id,
                StockBatch.ingredient_id == ing.id,
            )
        )
        if batch is None:
            raise NotFoundError("Target batch not found at this location")
        if batch.remaining_quantity < qty:
            raise BusinessRuleError("Adjustment exceeds batch remaining quantity", code="INSUFFICIENT_STOCK")
        if payload.adjustment_type == "ADJUSTMENT_OUT" and batch.expiry_date and batch.expiry_date < date.today():
            raise BusinessRuleError(
                "Expired batch cannot be consumed as normal adjustment; use WASTE_DISPOSAL",
                code="EXPIRED_BATCH",
            )
        batch.remaining_quantity -= qty
        mv = StockMovement(
            tenant_id=tenant_id,
            location_id=location_id,
            ingredient_id=ing.id,
            batch_id=batch.id,
            movement_type=payload.adjustment_type,
            quantity=qty,
            unit=ing.default_unit,
            reason=payload.reason.strip(),
            source_type="ADJUSTMENT",
            source_reference=payload.source_reference,
            actor_user_id=actor_user_id,
        )
        db.add(mv)
        db.commit()
        return [mv]

    movements, _ = consume_stock_fefo(
        db,
        tenant_id=tenant_id,
        location_id=location_id,
        actor_user_id=actor_user_id,
        payload=ConsumeStockRequest(
            ingredient_id=ing.id,
            quantity=qty,
            unit=ing.default_unit,
            reason=payload.reason,
            source_type="ADJUSTMENT",
            source_reference=payload.source_reference,
        ),
        movement_type=payload.adjustment_type,
    )
    db.commit()
    return movements


def set_threshold(
    db: Session, *, tenant_id: UUID, location_id: UUID, payload: ThresholdSetRequest
) -> StockThreshold:
    ing = get_ingredient(db, tenant_id=tenant_id, ingredient_id=payload.ingredient_id)
    min_qty = convert_quantity(payload.min_quantity, payload.unit, ing.default_unit)
    max_qty = convert_quantity(payload.max_quantity, payload.unit, ing.default_unit) if payload.max_quantity is not None else None
    if max_qty is not None and max_qty < min_qty:
        raise BusinessRuleError("max_quantity cannot be less than min_quantity")

    row = db.scalar(
        select(StockThreshold).where(
            StockThreshold.tenant_id == tenant_id,
            StockThreshold.location_id == location_id,
            StockThreshold.ingredient_id == ing.id,
        )
    )
    if row is None:
        row = StockThreshold(
            tenant_id=tenant_id,
            location_id=location_id,
            ingredient_id=ing.id,
            min_quantity=min_qty,
            max_quantity=max_qty,
            unit=ing.default_unit,
        )
        db.add(row)
    else:
        row.min_quantity = min_qty
        row.max_quantity = max_qty
        row.unit = ing.default_unit

    db.commit()
    db.refresh(row)
    return row


def get_stock_summary(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID | None,
    warning_days: int = 3,
    low_stock_only: bool = False,
) -> list[LocationStockSummary]:
    ingredients = list_ingredients(db, tenant_id=tenant_id, active_only=True)
    ing_map = {i.id: i for i in ingredients}

    batch_stmt = select(StockBatch).where(StockBatch.tenant_id == tenant_id, StockBatch.remaining_quantity > 0)
    thresh_stmt = select(StockThreshold).where(StockThreshold.tenant_id == tenant_id)
    if location_id is not None:
        batch_stmt = batch_stmt.where(StockBatch.location_id == location_id)
        thresh_stmt = thresh_stmt.where(StockThreshold.location_id == location_id)

    batches = db.scalars(batch_stmt).all()
    thresholds = db.scalars(thresh_stmt).all()

    today = date.today()
    warn_cutoff = today + timedelta(days=warning_days)

    grouped: dict[tuple[UUID, UUID], dict[str, Decimal]] = {}
    for b in batches:
        key = (b.location_id, b.ingredient_id)
        bucket = grouped.setdefault(
            key,
            {"usable": Decimal("0"), "expired": Decimal("0"), "expiring_soon": Decimal("0")},
        )
        if b.expiry_date is not None and b.expiry_date < today:
            bucket["expired"] += b.remaining_quantity
        else:
            bucket["usable"] += b.remaining_quantity
            if b.expiry_date is not None and b.expiry_date <= warn_cutoff:
                bucket["expiring_soon"] += b.remaining_quantity

    thresh_map: dict[tuple[UUID, UUID], StockThreshold] = {
        (t.location_id, t.ingredient_id): t for t in thresholds
    }

    keys = set(grouped.keys()) | set(thresh_map.keys())
    if location_id is not None:
        for ing in ingredients:
            keys.add((location_id, ing.id))

    summaries: list[LocationStockSummary] = []
    for loc_id, ing_id in sorted(keys, key=lambda x: (str(x[0]), ing_map[x[1]].name if x[1] in ing_map else "")):
        ing = ing_map.get(ing_id)
        if ing is None:
            continue
        counts = grouped.get(
            (loc_id, ing_id),
            {"usable": Decimal("0"), "expired": Decimal("0"), "expiring_soon": Decimal("0")},
        )
        th = thresh_map.get((loc_id, ing_id))
        is_low = th is not None and counts["usable"] <= th.min_quantity
        if low_stock_only and not is_low:
            continue
        summaries.append(
            LocationStockSummary(
                ingredient_id=ing.id,
                ingredient_name=ing.name,
                location_id=loc_id,
                unit=ing.default_unit,
                usable_quantity=counts["usable"],
                expired_quantity=counts["expired"],
                expiring_soon_quantity=counts["expiring_soon"],
                min_threshold=th.min_quantity if th else None,
                max_threshold=th.max_quantity if th else None,
                is_low_stock=is_low,
            )
        )
    return summaries


def list_batches(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID | None,
    ingredient_id: UUID | None = None,
    include_empty: bool = False,
) -> list[StockBatch]:
    stmt = (
        select(StockBatch)
        .options(joinedload(StockBatch.ingredient))
        .where(StockBatch.tenant_id == tenant_id)
    )
    if location_id is not None:
        stmt = stmt.where(StockBatch.location_id == location_id)
    if ingredient_id is not None:
        stmt = stmt.where(StockBatch.ingredient_id == ingredient_id)
    if not include_empty:
        stmt = stmt.where(StockBatch.remaining_quantity > 0)
    return list(
        db.scalars(stmt.order_by(StockBatch.expiry_date.asc().nulls_last(), StockBatch.received_at.asc())).all()
    )


def list_movements(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID | None,
    ingredient_id: UUID | None = None,
    limit: int = 100,
) -> list[tuple[StockMovement, str]]:
    stmt = (
        select(StockMovement, Ingredient.name)
        .join(Ingredient, Ingredient.id == StockMovement.ingredient_id)
        .where(StockMovement.tenant_id == tenant_id)
    )
    if location_id is not None:
        stmt = stmt.where(StockMovement.location_id == location_id)
    if ingredient_id is not None:
        stmt = stmt.where(StockMovement.ingredient_id == ingredient_id)
    rows = db.execute(stmt.order_by(StockMovement.created_at.desc()).limit(min(limit, 500))).all()
    return [(r[0], r[1]) for r in rows]


def get_internal_batch_availability(
    db: Session, *, tenant_id: UUID, location_id: UUID | None, include_expired: bool = False
) -> list[BatchAvailabilityDTO]:
    batches = list_batches(db, tenant_id=tenant_id, location_id=location_id, include_empty=False)
    today = date.today()
    out: list[BatchAvailabilityDTO] = []
    for b in batches:
        days_left = (b.expiry_date - today).days if b.expiry_date is not None else None
        if not include_expired and days_left is not None and days_left < 0:
            continue
        out.append(
            BatchAvailabilityDTO(
                batch_id=b.id,
                ingredient_id=b.ingredient_id,
                ingredient_name=b.ingredient.name,
                location_id=b.location_id,
                remaining_quantity=b.remaining_quantity,
                unit=b.unit,
                expiry_date=b.expiry_date,
                days_to_expiry=days_left,
                unit_cost=b.unit_cost,
                received_at=b.received_at,
            )
        )
    return out
