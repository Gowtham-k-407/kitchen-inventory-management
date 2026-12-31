from decimal import Decimal
from uuid import UUID

from kim_contracts.vendor import VendorQuoteComparisonDTO
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import ConflictError, NotFoundError
from kim_common.units import normalize_unit
from app.models import Vendor, VendorIngredient, VendorPriceHistory
from app.schemas import VendorCreateRequest, VendorIngredientUpsertRequest, VendorUpdateRequest


def _load_vendor(db: Session, *, tenant_id: UUID, vendor_id: UUID) -> Vendor:
    v = db.scalar(
        select(Vendor)
        .options(joinedload(Vendor.supplied_ingredients))
        .where(Vendor.id == vendor_id, Vendor.tenant_id == tenant_id)
    )
    if v is None:
        raise NotFoundError("Vendor not found in this tenant")
    return v


def create_vendor(db: Session, *, tenant_id: UUID, payload: VendorCreateRequest) -> Vendor:
    existing = db.scalar(select(Vendor).where(Vendor.tenant_id == tenant_id, Vendor.name == payload.name.strip()))
    if existing:
        raise ConflictError(f"Vendor '{payload.name}' already exists")
    v = Vendor(
        tenant_id=tenant_id,
        name=payload.name.strip(),
        contact_name=payload.contact_name,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        address=payload.address,
        delivery_schedule=payload.delivery_schedule,
    )
    db.add(v)
    db.commit()
    return _load_vendor(db, tenant_id=tenant_id, vendor_id=v.id)


def list_vendors(db: Session, *, tenant_id: UUID, active_only: bool = False) -> list[Vendor]:
    stmt = select(Vendor).options(joinedload(Vendor.supplied_ingredients)).where(Vendor.tenant_id == tenant_id)
    if active_only:
        stmt = stmt.where(Vendor.is_active.is_(True))
    return list(db.scalars(stmt.order_by(Vendor.name.asc())).unique().all())


def update_vendor(db: Session, *, tenant_id: UUID, vendor_id: UUID, payload: VendorUpdateRequest) -> Vendor:
    v = _load_vendor(db, tenant_id=tenant_id, vendor_id=vendor_id)
    for field in ("contact_name", "contact_email", "contact_phone", "address", "delivery_schedule", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(v, field, val)
    if payload.name is not None:
        v.name = payload.name.strip()
    db.commit()
    return _load_vendor(db, tenant_id=tenant_id, vendor_id=v.id)


def upsert_vendor_ingredient(
    db: Session, *, tenant_id: UUID, vendor_id: UUID, payload: VendorIngredientUpsertRequest
) -> VendorIngredient:
    _load_vendor(db, tenant_id=tenant_id, vendor_id=vendor_id)
    unit = normalize_unit(payload.unit)

    row = db.scalar(
        select(VendorIngredient).where(
            VendorIngredient.vendor_id == vendor_id,
            VendorIngredient.ingredient_id == payload.ingredient_id,
        )
    )
    price_changed = row is None or row.unit_price != payload.unit_price or row.unit != unit

    if row is None:
        row = VendorIngredient(
            tenant_id=tenant_id,
            vendor_id=vendor_id,
            ingredient_id=payload.ingredient_id,
            ingredient_name=payload.ingredient_name.strip(),
            unit_price=payload.unit_price,
            unit=unit,
            min_order_quantity=payload.min_order_quantity,
            lead_time_days=payload.lead_time_days,
            is_available=payload.is_available,
        )
        db.add(row)
    else:
        row.ingredient_name = payload.ingredient_name.strip()
        row.unit_price = payload.unit_price
        row.unit = unit
        row.min_order_quantity = payload.min_order_quantity
        row.lead_time_days = payload.lead_time_days
        row.is_available = payload.is_available

    if price_changed:
        db.add(
            VendorPriceHistory(
                tenant_id=tenant_id,
                vendor_id=vendor_id,
                ingredient_id=payload.ingredient_id,
                unit_price=payload.unit_price,
                unit=unit,
            )
        )

    db.commit()
    db.refresh(row)
    return row


def compare_vendors_for_ingredient(
    db: Session,
    *,
    tenant_id: UUID,
    ingredient_id: UUID,
    required_quantity: Decimal | None = None,
) -> list[VendorQuoteComparisonDTO]:
    quotes = list(
        db.scalars(
            select(VendorIngredient)
            .options(joinedload(VendorIngredient.vendor))
            .where(
                VendorIngredient.tenant_id == tenant_id,
                VendorIngredient.ingredient_id == ingredient_id,
            )
        ).all()
    )
    active_quotes = [q for q in quotes if q.vendor.is_active and q.is_available]
    if not active_quotes:
        return []

    min_price = min(q.unit_price for q in active_quotes)
    max_lead = max(q.lead_time_days for q in active_quotes) or 1

    results: list[VendorQuoteComparisonDTO] = []
    for q in active_quotes:
        v = q.vendor
        # Price score (0..50): lower price scores higher
        price_score = Decimal("50") if q.unit_price == 0 else (min_price / q.unit_price) * Decimal("50")
        # Delivery lead time score (0..20)
        lead_score = (Decimal(str(max(0, max_lead - q.lead_time_days + 1))) / Decimal(str(max_lead + 1))) * Decimal("20")
        # Reliability score (0..20): neutral 10 when no delivery history yet
        rel_val = v.reliability_score if v.reliability_score is not None else Decimal("50.00")
        rel_score = (rel_val / Decimal("100")) * Decimal("20")
        # MOQ fit score (0..10)
        if required_quantity is not None and q.min_order_quantity > required_quantity:
            moq_score = Decimal("3")
        else:
            moq_score = Decimal("10")

        composite = (price_score + lead_score + rel_score + moq_score).quantize(Decimal("0.01"))
        on_time_rate = (
            (Decimal(v.on_time_deliveries) / Decimal(v.completed_orders) * Decimal("100")).quantize(Decimal("0.01"))
            if v.completed_orders > 0
            else None
        )
        results.append(
            VendorQuoteComparisonDTO(
                vendor_id=v.id,
                vendor_name=v.name,
                ingredient_id=q.ingredient_id,
                unit_price=q.unit_price,
                unit=q.unit,
                min_order_quantity=q.min_order_quantity,
                lead_time_days=q.lead_time_days,
                is_available=q.is_available,
                reliability_score=v.reliability_score,
                completed_orders=v.completed_orders,
                on_time_rate=on_time_rate,
                comparison_score=composite,
            )
        )

    return sorted(results, key=lambda r: r.comparison_score, reverse=True)


def record_delivery_reliability(db: Session, *, tenant_id: UUID, vendor_id: UUID, on_time: bool) -> Vendor:
    v = _load_vendor(db, tenant_id=tenant_id, vendor_id=vendor_id)
    v.completed_orders += 1
    if on_time:
        v.on_time_deliveries += 1
    v.reliability_score = (
        Decimal(v.on_time_deliveries) / Decimal(v.completed_orders) * Decimal("100")
    ).quantize(Decimal("0.01"))
    db.commit()
    return _load_vendor(db, tenant_id=tenant_id, vendor_id=vendor_id)
