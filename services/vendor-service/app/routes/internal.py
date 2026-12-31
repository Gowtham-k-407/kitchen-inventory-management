from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends
from kim_contracts.authz import ServicePrincipal
from kim_contracts.vendor import VendorQuoteComparisonDTO
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_service_auth
from app.schemas import VendorReliabilityUpdateRequest
from app.services import vendor_service

router = APIRouter(prefix="/internal", tags=["Internal Vendors"])


@router.get("/compare", response_model=list[VendorQuoteComparisonDTO])
def internal_compare_vendors(
    tenant_id: UUID,
    ingredient_id: UUID,
    required_quantity: Decimal | None = None,
    _service: ServicePrincipal = Depends(require_service_auth()),
    db: Session = Depends(get_db),
) -> list[VendorQuoteComparisonDTO]:
    return vendor_service.compare_vendors_for_ingredient(
        db,
        tenant_id=tenant_id,
        ingredient_id=ingredient_id,
        required_quantity=required_quantity,
    )


@router.post("/reliability")
def internal_record_reliability(
    payload: VendorReliabilityUpdateRequest,
    _service: ServicePrincipal = Depends(require_service_auth({"procurement-service"})),
    db: Session = Depends(get_db),
) -> dict:
    v = vendor_service.record_delivery_reliability(
        db, tenant_id=payload.tenant_id, vendor_id=payload.vendor_id, on_time=payload.on_time
    )
    return {
        "vendor_id": str(v.id),
        "completed_orders": v.completed_orders,
        "reliability_score": str(v.reliability_score),
    }
