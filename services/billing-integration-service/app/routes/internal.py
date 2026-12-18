from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends
from kim_contracts.authz import ServicePrincipal
from kim_contracts.billing import NormalizedSaleRecordDTO
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_service_auth
from app.services import billing_service

router = APIRouter(prefix="/internal", tags=["Internal Billing"])


@router.get("/sales", response_model=list[NormalizedSaleRecordDTO])
def internal_list_sales(
    tenant_id: UUID,
    location_id: UUID | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    _service: ServicePrincipal = Depends(require_service_auth()),
    db: Session = Depends(get_db),
) -> list[NormalizedSaleRecordDTO]:
    return billing_service.export_normalized_sales(
        db,
        tenant_id=tenant_id,
        location_id=location_id,
        start_date=start_date,
        end_date=end_date,
    )
