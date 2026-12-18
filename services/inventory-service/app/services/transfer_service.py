from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import BusinessRuleError, NotFoundError
from kim_common.units import convert_quantity
from app.models import Ingredient, StockBatch, StockMovement, StockTransfer, StockTransferItem
from app.schemas import ConsumeStockRequest, TransferCreateRequest
from app.services.inventory_service import consume_stock_fefo, get_ingredient


def _load_transfer(db: Session, *, tenant_id: UUID, transfer_id: UUID) -> StockTransfer:
    transfer = db.scalar(
        select(StockTransfer)
        .options(joinedload(StockTransfer.items))
        .where(StockTransfer.id == transfer_id, StockTransfer.tenant_id == tenant_id)
    )
    if transfer is None:
        raise NotFoundError("Stock transfer not found in this tenant")
    return transfer


def create_transfer_request(
    db: Session, *, tenant_id: UUID, actor_user_id: UUID, payload: TransferCreateRequest
) -> StockTransfer:
    if payload.source_location_id == payload.destination_location_id:
        raise BusinessRuleError("Source and destination locations must be different")

    transfer = StockTransfer(
        tenant_id=tenant_id,
        source_location_id=payload.source_location_id,
        destination_location_id=payload.destination_location_id,
        status="REQUESTED",
        requested_by=actor_user_id,
        notes=payload.notes,
    )
    db.add(transfer)
    db.flush()

    for item in payload.items:
        ing = get_ingredient(db, tenant_id=tenant_id, ingredient_id=item.ingredient_id)
        qty = convert_quantity(item.quantity, item.unit, ing.default_unit)
        db.add(
            StockTransferItem(
                transfer_id=transfer.id,
                ingredient_id=ing.id,
                requested_quantity=qty,
                unit=ing.default_unit,
            )
        )

    db.commit()
    return _load_transfer(db, tenant_id=tenant_id, transfer_id=transfer.id)


def approve_or_reject_transfer(
    db: Session, *, tenant_id: UUID, transfer_id: UUID, actor_user_id: UUID, approve: bool
) -> StockTransfer:
    transfer = _load_transfer(db, tenant_id=tenant_id, transfer_id=transfer_id)
    if transfer.status != "REQUESTED":
        raise BusinessRuleError(f"Cannot approve/reject transfer in status '{transfer.status}'")

    transfer.status = "APPROVED" if approve else "REJECTED"
    transfer.approved_by = actor_user_id
    transfer.approved_at = datetime.now(timezone.utc)
    db.commit()
    return _load_transfer(db, tenant_id=tenant_id, transfer_id=transfer.id)


def dispatch_transfer(
    db: Session, *, tenant_id: UUID, transfer_id: UUID, actor_user_id: UUID
) -> StockTransfer:
    transfer = _load_transfer(db, tenant_id=tenant_id, transfer_id=transfer_id)
    if transfer.status != "APPROVED":
        raise BusinessRuleError(f"Transfer must be APPROVED before dispatch (current: '{transfer.status}')")

    for item in transfer.items:
        _, earliest_expiry = consume_stock_fefo(
            db,
            tenant_id=tenant_id,
            location_id=transfer.source_location_id,
            actor_user_id=actor_user_id,
            payload=ConsumeStockRequest(
                ingredient_id=item.ingredient_id,
                quantity=item.requested_quantity,
                unit=item.unit,
                reason=f"Transfer dispatch to {transfer.destination_location_id}",
                source_type="TRANSFER",
                source_reference=str(transfer.id),
            ),
            movement_type="TRANSFER_OUT",
        )
        item.dispatched_quantity = item.requested_quantity
        item.earliest_expiry_date = earliest_expiry

    transfer.status = "DISPATCHED"
    transfer.dispatched_by = actor_user_id
    transfer.dispatched_at = datetime.now(timezone.utc)
    db.commit()
    return _load_transfer(db, tenant_id=tenant_id, transfer_id=transfer.id)


def receive_transfer(
    db: Session, *, tenant_id: UUID, transfer_id: UUID, actor_user_id: UUID
) -> StockTransfer:
    transfer = _load_transfer(db, tenant_id=tenant_id, transfer_id=transfer_id)
    if transfer.status != "DISPATCHED":
        raise BusinessRuleError(
            f"Transfer must be DISPATCHED before receipt confirmation (current: '{transfer.status}')"
        )

    for item in transfer.items:
        qty = item.dispatched_quantity or item.requested_quantity
        batch = StockBatch(
            tenant_id=tenant_id,
            location_id=transfer.destination_location_id,
            ingredient_id=item.ingredient_id,
            initial_quantity=qty,
            remaining_quantity=qty,
            unit=item.unit,
            expiry_date=item.earliest_expiry_date,
            purchase_reference=f"transfer:{transfer.id}",
        )
        db.add(batch)
        db.flush()
        db.add(
            StockMovement(
                tenant_id=tenant_id,
                location_id=transfer.destination_location_id,
                ingredient_id=item.ingredient_id,
                batch_id=batch.id,
                movement_type="TRANSFER_IN",
                quantity=qty,
                unit=item.unit,
                reason=f"Transfer received from {transfer.source_location_id}",
                source_type="TRANSFER",
                source_reference=str(transfer.id),
                actor_user_id=actor_user_id,
            )
        )
        item.received_quantity = qty

    transfer.status = "RECEIVED"
    transfer.received_by = actor_user_id
    transfer.received_at = datetime.now(timezone.utc)
    db.commit()
    return _load_transfer(db, tenant_id=tenant_id, transfer_id=transfer.id)


def list_transfers(db: Session, *, tenant_id: UUID, location_id: UUID | None) -> list[StockTransfer]:
    stmt = select(StockTransfer).options(joinedload(StockTransfer.items)).where(StockTransfer.tenant_id == tenant_id)
    if location_id is not None:
        stmt = stmt.where(
            (StockTransfer.source_location_id == location_id)
            | (StockTransfer.destination_location_id == location_id)
        )
    return list(db.scalars(stmt.order_by(StockTransfer.created_at.desc())).unique().all())


def get_ingredient_names_map(db: Session, *, tenant_id: UUID, ingredient_ids: list[UUID]) -> dict[UUID, str]:
    if not ingredient_ids:
        return {}
    rows = db.execute(
        select(Ingredient.id, Ingredient.name).where(
            Ingredient.tenant_id == tenant_id, Ingredient.id.in_(ingredient_ids)
        )
    ).all()
    return {r[0]: r[1] for r in rows}
