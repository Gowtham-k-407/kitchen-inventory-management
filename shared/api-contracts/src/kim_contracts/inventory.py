from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class IngredientSummary(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    category_name: str | None = None
    default_unit: str
    is_active: bool = True


class LocationStockSummary(BaseModel):
    ingredient_id: UUID
    ingredient_name: str
    location_id: UUID
    unit: str
    usable_quantity: Decimal
    expired_quantity: Decimal
    expiring_soon_quantity: Decimal
    min_threshold: Decimal | None = None
    max_threshold: Decimal | None = None
    is_low_stock: bool = False


class InternalBatchReceiveItem(BaseModel):
    ingredient_id: UUID
    quantity: Decimal = Field(gt=0)
    unit: str
    expiry_date: date | None = None
    unit_cost: Decimal | None = Field(default=None, ge=0)
    purchase_reference: str | None = None


class InternalBatchReceiveRequest(BaseModel):
    tenant_id: UUID
    location_id: UUID
    actor_user_id: UUID | None = None
    source_service: str
    source_reference: str
    reason: str = "Procurement goods receipt"
    items: list[InternalBatchReceiveItem] = Field(min_length=1)


class InternalBatchReceiveResponse(BaseModel):
    idempotent_replay: bool
    batches_created: int
    batch_ids: list[UUID]


class BatchAvailabilityDTO(BaseModel):
    batch_id: UUID
    ingredient_id: UUID
    ingredient_name: str
    location_id: UUID
    remaining_quantity: Decimal
    unit: str
    expiry_date: date | None
    days_to_expiry: int | None
    unit_cost: Decimal | None = None
    received_at: datetime
