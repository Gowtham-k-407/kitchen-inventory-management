from datetime import datetime, timezone
from decimal import Decimal
import uuid
from uuid import UUID

from kim_contracts.forecasting import ReplenishmentRecommendationDTO
from kim_contracts.inventory import InternalBatchReceiveItem, InternalBatchReceiveRequest
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import BusinessRuleError, NotFoundError
from kim_common.units import normalize_unit
from app.models import DeliveryRecord, PurchaseOrder, PurchaseOrderItem, PurchaseRequisition
from app.schemas import GoodsReceiptRequest, PurchaseOrderCreateRequest, RequisitionCreateRequest


def create_requisition(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    payload: RequisitionCreateRequest,
) -> PurchaseRequisition:
    req = PurchaseRequisition(
        tenant_id=tenant_id,
        location_id=location_id,
        ingredient_id=payload.ingredient_id,
        ingredient_name=payload.ingredient_name.strip(),
        requested_quantity=payload.requested_quantity,
        unit=normalize_unit(payload.unit),
        source_type=payload.source_type,
        source_reference=payload.source_reference,
        status="OPEN",
        requested_by=actor_user_id,
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


def create_requisitions_from_replenishments(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    replenishments: list[ReplenishmentRecommendationDTO],
) -> list[PurchaseRequisition]:
    created: list[PurchaseRequisition] = []
    for rep in replenishments:
        if rep.recommended_order_quantity <= 0:
            continue
        req = PurchaseRequisition(
            tenant_id=tenant_id,
            location_id=location_id,
            ingredient_id=rep.ingredient_id,
            ingredient_name=rep.ingredient_name,
            requested_quantity=rep.recommended_order_quantity,
            unit=normalize_unit(rep.unit),
            source_type="FORECAST_SHORTAGE",
            source_reference=str(rep.id),
            status="OPEN",
            requested_by=actor_user_id,
        )
        db.add(req)
        created.append(req)
    db.commit()
    for r in created:
        db.refresh(r)
    return created


def list_requisitions(db: Session, *, tenant_id: UUID, location_id: UUID | None) -> list[PurchaseRequisition]:
    stmt = select(PurchaseRequisition).where(PurchaseRequisition.tenant_id == tenant_id)
    if location_id is not None:
        stmt = stmt.where(PurchaseRequisition.location_id == location_id)
    return list(db.scalars(stmt.order_by(PurchaseRequisition.created_at.desc())).all())


def _load_po(db: Session, *, tenant_id: UUID, po_id: UUID) -> PurchaseOrder:
    po = db.scalar(
        select(PurchaseOrder)
        .options(joinedload(PurchaseOrder.items), joinedload(PurchaseOrder.deliveries))
        .execution_options(populate_existing=True)
        .where(PurchaseOrder.id == po_id, PurchaseOrder.tenant_id == tenant_id)
    )
    if po is None:
        raise NotFoundError("Purchase order not found in this tenant")
    return po


def create_purchase_order(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    payload: PurchaseOrderCreateRequest,
) -> PurchaseOrder:
    po_num = f"PO-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    total = Decimal("0.00")

    po = PurchaseOrder(
        tenant_id=tenant_id,
        location_id=location_id,
        po_number=po_num,
        vendor_id=payload.vendor_id,
        vendor_name=payload.vendor_name.strip(),
        status="DRAFT",
        submission_mode="MANUAL_EXPORT",
        expected_delivery_date=payload.expected_delivery_date,
        notes=payload.notes,
        created_by=actor_user_id,
    )
    db.add(po)
    db.flush()

    for item in payload.items:
        line_total = (item.ordered_quantity * item.unit_price).quantize(Decimal("0.01"))
        total += line_total
        db.add(
            PurchaseOrderItem(
                purchase_order_id=po.id,
                ingredient_id=item.ingredient_id,
                ingredient_name=item.ingredient_name.strip(),
                ordered_quantity=item.ordered_quantity,
                unit=normalize_unit(item.unit),
                unit_price=item.unit_price,
                line_total=line_total,
            )
        )
    po.total_amount = total

    if payload.requisition_ids:
        reqs = db.scalars(
            select(PurchaseRequisition).where(
                PurchaseRequisition.tenant_id == tenant_id,
                PurchaseRequisition.location_id == location_id,
                PurchaseRequisition.id.in_(payload.requisition_ids),
            )
        ).all()
        for r in reqs:
            r.status = "CONVERTED_TO_PO"

    db.commit()
    return _load_po(db, tenant_id=tenant_id, po_id=po.id)


def transition_purchase_order(
    db: Session,
    *,
    tenant_id: UUID,
    po_id: UUID,
    actor_user_id: UUID,
    action: str,
) -> PurchaseOrder:
    po = _load_po(db, tenant_id=tenant_id, po_id=po_id)
    if action == "submit_for_approval":
        if po.status != "DRAFT":
            raise BusinessRuleError(f"Only DRAFT POs can be submitted for approval (current: {po.status})")
        po.status = "PENDING_APPROVAL"
    elif action == "approve":
        if po.status not in {"DRAFT", "PENDING_APPROVAL"}:
            raise BusinessRuleError(f"Cannot approve PO in status '{po.status}'")
        po.status = "APPROVED"
        po.approved_by = actor_user_id
    elif action == "reject":
        if po.status not in {"DRAFT", "PENDING_APPROVAL"}:
            raise BusinessRuleError(f"Cannot reject PO in status '{po.status}'")
        po.status = "REJECTED"
    elif action == "dispatch_order":
        if po.status != "APPROVED":
            raise BusinessRuleError("PO must be APPROVED before order submission")
        # No direct vendor API integration configured -> manual export mode
        po.status = "SUBMITTED"
        po.submission_mode = "MANUAL_EXPORT"
        po.submitted_at = datetime.now(timezone.utc)
    else:
        raise BusinessRuleError(f"Unknown PO action '{action}'")

    db.commit()
    return _load_po(db, tenant_id=tenant_id, po_id=po.id)


def prepare_goods_receipt(
    db: Session,
    *,
    tenant_id: UUID,
    po_id: UUID,
    actor_user_id: UUID,
    payload: GoodsReceiptRequest,
) -> tuple[PurchaseOrder, DeliveryRecord, InternalBatchReceiveRequest, str]:
    po = _load_po(db, tenant_id=tenant_id, po_id=po_id)
    if po.status not in {"SUBMITTED", "DELIVERED", "RECEIVING"}:
        raise BusinessRuleError(
            f"PO must be SUBMITTED/DELIVERED before goods receipt (current: '{po.status}')",
            code="INVALID_PO_STATUS",
        )

    po_items_by_ing = {item.ingredient_id: item for item in po.items}
    batch_items: list[InternalBatchReceiveItem] = []

    for rec_item in payload.items:
        po_item = po_items_by_ing.get(rec_item.ingredient_id)
        if po_item is None:
            raise NotFoundError(f"Ingredient {rec_item.ingredient_id} is not on PO {po.po_number}")
        po_item.received_quantity = rec_item.received_quantity
        batch_items.append(
            InternalBatchReceiveItem(
                ingredient_id=po_item.ingredient_id,
                quantity=rec_item.received_quantity,
                unit=po_item.unit,
                expiry_date=rec_item.expiry_date,
                unit_cost=po_item.unit_price,
                purchase_reference=po.po_number,
            )
        )

    delivery = DeliveryRecord(
        purchase_order_id=po.id,
        tenant_id=po.tenant_id,
        location_id=po.location_id,
        verified_by=actor_user_id,
        delivered_on_time=payload.delivered_on_time,
        notes=payload.notes,
        inventory_sync_status="PENDING",
    )
    db.add(delivery)
    po.status = "RECEIVING"
    db.commit()
    db.refresh(delivery)

    idem_key = f"po-receipt-{po.id}-{delivery.id}"
    inv_req = InternalBatchReceiveRequest(
        tenant_id=po.tenant_id,
        location_id=po.location_id,
        actor_user_id=actor_user_id,
        source_service="procurement-service",
        source_reference=po.po_number,
        reason=f"Goods receipt for {po.po_number}",
        items=batch_items,
    )
    return _load_po(db, tenant_id=tenant_id, po_id=po.id), delivery, inv_req, idem_key


def finalize_goods_receipt(
    db: Session,
    *,
    tenant_id: UUID,
    po_id: UUID,
    delivery_id: UUID,
    batch_ids: list[UUID] | None,
    sync_succeeded: bool,
) -> PurchaseOrder:
    po = _load_po(db, tenant_id=tenant_id, po_id=po_id)
    delivery = db.get(DeliveryRecord, delivery_id)
    if delivery:
        if sync_succeeded:
            delivery.inventory_sync_status = "SYNCED"
            delivery.inventory_batch_ids = [str(bid) for bid in (batch_ids or [])]
            po.status = "RECEIVED"
        else:
            delivery.inventory_sync_status = "FAILED"
    db.commit()
    return _load_po(db, tenant_id=tenant_id, po_id=po.id)


def list_purchase_orders(db: Session, *, tenant_id: UUID, location_id: UUID | None) -> list[PurchaseOrder]:
    stmt = (
        select(PurchaseOrder)
        .options(joinedload(PurchaseOrder.items), joinedload(PurchaseOrder.deliveries))
        .where(PurchaseOrder.tenant_id == tenant_id)
    )
    if location_id is not None:
        stmt = stmt.where(PurchaseOrder.location_id == location_id)
    return list(db.scalars(stmt.order_by(PurchaseOrder.created_at.desc())).unique().all())
