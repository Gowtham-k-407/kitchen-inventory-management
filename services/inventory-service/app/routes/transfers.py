from uuid import UUID

from fastapi import APIRouter, Depends, status
from kim_contracts.authz import ScopeType
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from kim_common.errors import ForbiddenError
from app.db import get_db
from app.deps import require_permission
from app.models import StockTransfer
from app.schemas import TransferCreateRequest, TransferItemResponse, TransferResponse
from app.services import transfer_service

router = APIRouter(prefix="/api/v1/transfers", tags=["Stock Transfers"])


def _to_transfer_resp(db: Session, t: StockTransfer) -> TransferResponse:
    names = transfer_service.get_ingredient_names_map(
        db, tenant_id=t.tenant_id, ingredient_ids=[i.ingredient_id for i in t.items]
    )
    return TransferResponse(
        id=t.id,
        tenant_id=t.tenant_id,
        source_location_id=t.source_location_id,
        destination_location_id=t.destination_location_id,
        status=t.status,
        requested_by=t.requested_by,
        approved_by=t.approved_by,
        dispatched_by=t.dispatched_by,
        received_by=t.received_by,
        notes=t.notes,
        created_at=t.created_at,
        approved_at=t.approved_at,
        dispatched_at=t.dispatched_at,
        received_at=t.received_at,
        items=[
            TransferItemResponse(
                id=item.id,
                ingredient_id=item.ingredient_id,
                ingredient_name=names.get(item.ingredient_id, ""),
                requested_quantity=item.requested_quantity,
                dispatched_quantity=item.dispatched_quantity,
                received_quantity=item.received_quantity,
                unit=item.unit,
                earliest_expiry_date=item.earliest_expiry_date,
            )
            for item in t.items
        ],
    )


@router.get("", response_model=list[TransferResponse])
def list_transfers(
    ctx: AuthContext = Depends(require_permission("inventory.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[TransferResponse]:
    rows = transfer_service.list_transfers(
        db, tenant_id=ctx.tenant_id, location_id=ctx.location_id  # type: ignore[arg-type]
    )
    return [_to_transfer_resp(db, t) for t in rows]


@router.post("", response_model=TransferResponse, status_code=status.HTTP_201_CREATED)
def create_transfer(
    payload: TransferCreateRequest,
    ctx: AuthContext = Depends(require_permission("inventory.transfer.request", require_tenant=True)),
    db: Session = Depends(get_db),
) -> TransferResponse:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != payload.destination_location_id:
        raise ForbiddenError("Location-scoped transfer requests must match your destination location")
    t = transfer_service.create_transfer_request(
        db, tenant_id=ctx.tenant_id, actor_user_id=ctx.user_id, payload=payload  # type: ignore[arg-type]
    )
    return _to_transfer_resp(db, t)


@router.post("/{transfer_id}/approve", response_model=TransferResponse)
def approve_transfer(
    transfer_id: UUID,
    approve: bool = True,
    ctx: AuthContext = Depends(require_permission("inventory.transfer.approve", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> TransferResponse:
    existing = transfer_service._load_transfer(db, tenant_id=ctx.tenant_id, transfer_id=transfer_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != existing.source_location_id:
        raise ForbiddenError("Only source location manager or tenant owner may approve transfer")
    t = transfer_service.approve_or_reject_transfer(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        transfer_id=transfer_id,
        actor_user_id=ctx.user_id,
        approve=approve,
    )
    return _to_transfer_resp(db, t)


@router.post("/{transfer_id}/dispatch", response_model=TransferResponse)
def dispatch_transfer(
    transfer_id: UUID,
    ctx: AuthContext = Depends(require_permission("inventory.transfer.approve", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> TransferResponse:
    existing = transfer_service._load_transfer(db, tenant_id=ctx.tenant_id, transfer_id=transfer_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != existing.source_location_id:
        raise ForbiddenError("Only source location manager or tenant owner may dispatch transfer")
    t = transfer_service.dispatch_transfer(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        transfer_id=transfer_id,
        actor_user_id=ctx.user_id,
    )
    return _to_transfer_resp(db, t)


@router.post("/{transfer_id}/receive", response_model=TransferResponse)
def receive_transfer(
    transfer_id: UUID,
    ctx: AuthContext = Depends(require_permission("inventory.create", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> TransferResponse:
    existing = transfer_service._load_transfer(db, tenant_id=ctx.tenant_id, transfer_id=transfer_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != existing.destination_location_id:
        raise ForbiddenError("Only destination location staff or tenant owner may confirm transfer receipt")
    t = transfer_service.receive_transfer(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        transfer_id=transfer_id,
        actor_user_id=ctx.user_id,
    )
    return _to_transfer_resp(db, t)
