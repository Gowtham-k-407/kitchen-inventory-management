from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class VendorQuoteComparisonDTO(BaseModel):
    vendor_id: UUID
    vendor_name: str
    ingredient_id: UUID
    unit_price: Decimal
    unit: str
    min_order_quantity: Decimal
    lead_time_days: int
    is_available: bool
    reliability_score: Decimal | None = None
    completed_orders: int = 0
    on_time_rate: Decimal | None = None
    comparison_score: Decimal
