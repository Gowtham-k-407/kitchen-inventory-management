from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class ReplenishmentRecommendationDTO(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    ingredient_id: UUID
    ingredient_name: str
    unit: str
    current_usable_stock: Decimal
    predicted_demand: Decimal
    shortage_quantity: Decimal
    recommended_order_quantity: Decimal
    confidence_label: str  # DATA_SUFFICIENT | LIMITED_DATA | BASELINE_ASSUMPTION
    forecast_horizon_days: int
    generated_at: datetime
