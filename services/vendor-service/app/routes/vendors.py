from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, status
from kim_contracts.vendor import VendorQuoteComparisonDTO
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from app.db import get_db
from app.deps import require_permission
from app.models import Vendor
from app.schemas import (
    VendorCreateRequest,
    VendorIngredientResponse,
    VendorIngredientUpsertRequest,
    VendorResponse,
    VendorUpdateRequest,
)
from app.services import vendor_service

router = APIRouter(prefix="/api/v1/vendors", tags=["Vendors"])


def _to_vendor_resp(v: Vendor) -> VendorResponse:
    return VendorResponse(
        id=v.id,
        tenant_id=v.tenant_id,
        name=v.name,
        contact_name=v.contact_name,
        contact_email=v.contact_email,
        contact_phone=v.contact_phone,
        address=v.address,
        delivery_schedule=v.delivery_schedule,
        is_active=v.is_active,
        completed_orders=v.completed_orders,
        on_time_deliveries=v.on_time_deliveries,
        reliability_score=v.reliability_score,
        created_at=v.created_at,
        supplied_ingredients=[
            VendorIngredientResponse.model_validate(si, from_attributes=True)
            for si in v.supplied_ingredients
        ],
    )


@router.get("", response_model=list[VendorResponse])
def list_vendors(
    active_only: bool = False,
    ctx: AuthContext = Depends(require_permission("vendor.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[VendorResponse]:
    rows = vendor_service.list_vendors(db, tenant_id=ctx.tenant_id, active_only=active_only)  # type: ignore[arg-type]
    return [_to_vendor_resp(v) for v in rows]


@router.post("", response_model=VendorResponse, status_code=status.HTTP_201_CREATED)
def create_vendor(
    payload: VendorCreateRequest,
    ctx: AuthContext = Depends(require_permission("vendor.create", require_tenant=True)),
    db: Session = Depends(get_db),
) -> VendorResponse:
    v = vendor_service.create_vendor(db, tenant_id=ctx.tenant_id, payload=payload)  # type: ignore[arg-type]
    return _to_vendor_resp(v)


@router.patch("/{vendor_id}", response_model=VendorResponse)
def update_vendor(
    vendor_id: UUID,
    payload: VendorUpdateRequest,
    ctx: AuthContext = Depends(require_permission("vendor.update", require_tenant=True)),
    db: Session = Depends(get_db),
) -> VendorResponse:
    v = vendor_service.update_vendor(
        db, tenant_id=ctx.tenant_id, vendor_id=vendor_id, payload=payload  # type: ignore[arg-type]
    )
    return _to_vendor_resp(v)


@router.put("/{vendor_id}/ingredients", response_model=VendorIngredientResponse)
def upsert_vendor_ingredient(
    vendor_id: UUID,
    payload: VendorIngredientUpsertRequest,
    ctx: AuthContext = Depends(require_permission("vendor.update", require_tenant=True)),
    db: Session = Depends(get_db),
) -> VendorIngredientResponse:
    row = vendor_service.upsert_vendor_ingredient(
        db, tenant_id=ctx.tenant_id, vendor_id=vendor_id, payload=payload  # type: ignore[arg-type]
    )
    return VendorIngredientResponse.model_validate(row, from_attributes=True)


@router.get("/compare", response_model=list[VendorQuoteComparisonDTO])
def compare_vendors(
    ingredient_id: UUID,
    required_quantity: Decimal | None = None,
    ctx: AuthContext = Depends(require_permission("vendor.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[VendorQuoteComparisonDTO]:
    return vendor_service.compare_vendors_for_ingredient(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        ingredient_id=ingredient_id,
        required_quantity=required_quantity,
    )
