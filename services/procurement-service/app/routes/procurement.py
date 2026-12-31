from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, status
from kim_contracts.authz import ScopeType
from kim_contracts.forecasting import ReplenishmentRecommendationDTO
from kim_contracts.inventory import InternalBatchReceiveResponse
from kim_contracts.vendor import VendorQuoteComparisonDTO
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from kim_common.errors import ForbiddenError, UpstreamUnavailableError
from app.config import get_settings
from app.db import get_db
from app.deps import get_http_client, require_permission
from app.models import PurchaseOrder
from app.schemas import (
    DeliveryRecordResponse,
    GoodsReceiptRequest,
    POItemResponse,
    PurchaseOrderCreateRequest,
    PurchaseOrderResponse,
    RequisitionCreateRequest,
    RequisitionResponse,
)
from app.services import procurement_service

router = APIRouter(prefix="/api/v1", tags=["Procurement"])


def _to_po_resp(po: PurchaseOrder) -> PurchaseOrderResponse:
    return PurchaseOrderResponse(
        id=po.id,
        tenant_id=po.tenant_id,
        location_id=po.location_id,
        po_number=po.po_number,
        vendor_id=po.vendor_id,
        vendor_name=po.vendor_name,
        status=po.status,
        submission_mode=po.submission_mode,
        total_amount=po.total_amount,
        expected_delivery_date=po.expected_delivery_date,
        notes=po.notes,
        created_by=po.created_by,
        approved_by=po.approved_by,
        submitted_at=po.submitted_at,
        created_at=po.created_at,
        items=[POItemResponse.model_validate(i, from_attributes=True) for i in po.items],
        deliveries=[
            DeliveryRecordResponse(
                id=d.id,
                verified_by=d.verified_by,
                delivered_on_time=d.delivered_on_time,
                notes=d.notes,
                inventory_sync_status=d.inventory_sync_status,
                inventory_batch_ids=[str(x) for x in (d.inventory_batch_ids or [])],
                received_at=d.received_at,
            )
            for d in po.deliveries
        ],
    )


@router.get("/requisitions", response_model=list[RequisitionResponse])
def list_requisitions(
    ctx: AuthContext = Depends(require_permission("procurement.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[RequisitionResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required")
    rows = procurement_service.list_requisitions(
        db, tenant_id=ctx.tenant_id, location_id=ctx.location_id  # type: ignore[arg-type]
    )
    return [RequisitionResponse.model_validate(r, from_attributes=True) for r in rows]


@router.post("/requisitions", response_model=RequisitionResponse, status_code=status.HTTP_201_CREATED)
def create_requisition(
    payload: RequisitionCreateRequest,
    ctx: AuthContext = Depends(require_permission("inventory.restock_request", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> RequisitionResponse:
    req = procurement_service.create_requisition(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        payload=payload,
    )
    return RequisitionResponse.model_validate(req, from_attributes=True)


@router.post("/requisitions/from-forecast", response_model=list[RequisitionResponse], status_code=status.HTTP_201_CREATED)
async def create_requisitions_from_forecast(
    ctx: AuthContext = Depends(require_permission("procurement.create", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> list[RequisitionResponse]:
    url = f"{get_settings().forecasting_service_url.rstrip('/')}/internal/replenishments"
    resp = await get_http_client().request(
        "GET",
        url,
        params={"tenant_id": str(ctx.tenant_id), "location_id": str(ctx.location_id)},
    )
    if resp.status_code != 200:
        raise UpstreamUnavailableError("Forecasting service unavailable")
    reps = [ReplenishmentRecommendationDTO.model_validate(x) for x in resp.json()]
    rows = procurement_service.create_requisitions_from_replenishments(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        replenishments=reps,
    )
    return [RequisitionResponse.model_validate(r, from_attributes=True) for r in rows]


@router.get("/procurement/vendor-options", response_model=list[VendorQuoteComparisonDTO])
async def compare_vendor_options(
    ingredient_id: UUID,
    required_quantity: Decimal | None = None,
    ctx: AuthContext = Depends(require_permission("procurement.read", require_tenant=True)),
) -> list[VendorQuoteComparisonDTO]:
    url = f"{get_settings().vendor_service_url.rstrip('/')}/internal/compare"
    params = {"tenant_id": str(ctx.tenant_id), "ingredient_id": str(ingredient_id)}
    if required_quantity is not None:
        params["required_quantity"] = str(required_quantity)
    resp = await get_http_client().request("GET", url, params=params)
    if resp.status_code != 200:
        raise UpstreamUnavailableError("Vendor service unavailable")
    return [VendorQuoteComparisonDTO.model_validate(x) for x in resp.json()]


@router.get("/purchase-orders", response_model=list[PurchaseOrderResponse])
def list_purchase_orders(
    ctx: AuthContext = Depends(require_permission("procurement.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[PurchaseOrderResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required")
    rows = procurement_service.list_purchase_orders(
        db, tenant_id=ctx.tenant_id, location_id=ctx.location_id  # type: ignore[arg-type]
    )
    return [_to_po_resp(po) for po in rows]


@router.post("/purchase-orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: PurchaseOrderCreateRequest,
    ctx: AuthContext = Depends(require_permission("procurement.create", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    po = procurement_service.create_purchase_order(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        payload=payload,
    )
    return _to_po_resp(po)


@router.post("/purchase-orders/{po_id}/submit", response_model=PurchaseOrderResponse)
def submit_purchase_order(
    po_id: UUID,
    ctx: AuthContext = Depends(require_permission("procurement.create", require_tenant=True)),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    existing = procurement_service._load_po(db, tenant_id=ctx.tenant_id, po_id=po_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != existing.location_id:
        raise ForbiddenError("Purchase order belongs to another location")
    po = procurement_service.transition_purchase_order(
        db, tenant_id=ctx.tenant_id, po_id=po_id, actor_user_id=ctx.user_id, action="submit_for_approval"  # type: ignore[arg-type]
    )
    return _to_po_resp(po)


@router.post("/purchase-orders/{po_id}/approve", response_model=PurchaseOrderResponse)
def approve_purchase_order(
    po_id: UUID,
    approve: bool = True,
    ctx: AuthContext = Depends(require_permission("procurement.approve", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    existing = procurement_service._load_po(db, tenant_id=ctx.tenant_id, po_id=po_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != existing.location_id:
        raise ForbiddenError("Purchase order belongs to another location")
    po = procurement_service.transition_purchase_order(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        po_id=po_id,
        actor_user_id=ctx.user_id,
        action="approve" if approve else "reject",
    )
    return _to_po_resp(po)


@router.post("/purchase-orders/{po_id}/dispatch", response_model=PurchaseOrderResponse)
def dispatch_purchase_order(
    po_id: UUID,
    ctx: AuthContext = Depends(require_permission("procurement.approve", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    existing = procurement_service._load_po(db, tenant_id=ctx.tenant_id, po_id=po_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != existing.location_id:
        raise ForbiddenError("Purchase order belongs to another location")
    po = procurement_service.transition_purchase_order(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        po_id=po_id,
        actor_user_id=ctx.user_id,
        action="dispatch_order",
    )
    return _to_po_resp(po)


@router.get("/purchase-orders/{po_id}/export")
def export_purchase_order(
    po_id: UUID,
    ctx: AuthContext = Depends(require_permission("procurement.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> dict:
    po = procurement_service._load_po(db, tenant_id=ctx.tenant_id, po_id=po_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != po.location_id:
        raise ForbiddenError("Purchase order belongs to another location")
    return {
        "po_number": po.po_number,
        "vendor_name": po.vendor_name,
        "status": po.status,
        "submission_mode": po.submission_mode,
        "note": "No direct vendor API configured; use this export to place the order manually with the vendor.",
        "total_amount": str(po.total_amount),
        "items": [
            {
                "ingredient_name": i.ingredient_name,
                "ordered_quantity": str(i.ordered_quantity),
                "unit": i.unit,
                "unit_price": str(i.unit_price),
                "line_total": str(i.line_total),
            }
            for i in po.items
        ],
    }


@router.post("/purchase-orders/{po_id}/receive", response_model=PurchaseOrderResponse)
async def receive_goods(
    po_id: UUID,
    payload: GoodsReceiptRequest,
    ctx: AuthContext = Depends(require_permission("procurement.receive", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    existing = procurement_service._load_po(db, tenant_id=ctx.tenant_id, po_id=po_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != existing.location_id:
        raise ForbiddenError("Purchase order belongs to another location")

    po, delivery, inv_req, idem_key = procurement_service.prepare_goods_receipt(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        po_id=po_id,
        actor_user_id=ctx.user_id,
        payload=payload,
    )

    settings = get_settings()
    client = get_http_client()
    try:
        inv_resp = await client.request(
            "POST",
            f"{settings.inventory_service_url.rstrip('/')}/internal/batches/receive",
            json=inv_req.model_dump(mode="json"),
            idempotency_key=idem_key,
        )
        if inv_resp.status_code != 200:
            procurement_service.finalize_goods_receipt(
                db, tenant_id=po.tenant_id, po_id=po.id, delivery_id=delivery.id, batch_ids=None, sync_succeeded=False
            )
            raise UpstreamUnavailableError("Inventory service failed to record received batches")
        parsed_inv = InternalBatchReceiveResponse.model_validate(inv_resp.json())
    except UpstreamUnavailableError:
        procurement_service.finalize_goods_receipt(
            db, tenant_id=po.tenant_id, po_id=po.id, delivery_id=delivery.id, batch_ids=None, sync_succeeded=False
        )
        raise

    # Best-effort vendor reliability update
    try:
        await client.request(
            "POST",
            f"{settings.vendor_service_url.rstrip('/')}/internal/reliability",
            json={
                "tenant_id": str(po.tenant_id),
                "vendor_id": str(po.vendor_id),
                "on_time": payload.delivered_on_time,
            },
        )
    except Exception:
        pass

    return _to_po_resp(
        procurement_service.finalize_goods_receipt(
            db,
            tenant_id=po.tenant_id,
            po_id=po.id,
            delivery_id=delivery.id,
            batch_ids=parsed_inv.batch_ids,
            sync_succeeded=True,
        )
    )
