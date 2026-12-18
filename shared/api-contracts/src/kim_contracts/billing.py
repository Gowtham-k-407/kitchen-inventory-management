from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class NormalizedSaleRecordDTO(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    sale_date: date
    dish_id: UUID | None = None
    dish_name: str
    quantity_sold: Decimal
    unit_price: Decimal | None = None
    total_amount: Decimal | None = None
    source_type: str
    external_reference: str | None = None
