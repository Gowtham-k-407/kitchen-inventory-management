from uuid import UUID

from fastapi import APIRouter, Depends
from kim_contracts.authz import ServicePrincipal
from kim_contracts.forecasting import ReplenishmentRecommendationDTO
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_service_auth
from app.services import forecasting_service

router = APIRouter(prefix="/internal", tags=["Internal Forecasting"])


@router.get("/replenishments", response_model=list[ReplenishmentRecommendationDTO])
def internal_latest_replenishments(
    tenant_id: UUID,
    location_id: UUID,
    _service: ServicePrincipal = Depends(require_service_auth()),
    db: Session = Depends(get_db),
) -> list[ReplenishmentRecommendationDTO]:
    return forecasting_service.get_latest_replenishments(
        db, tenant_id=tenant_id, location_id=location_id
    )
