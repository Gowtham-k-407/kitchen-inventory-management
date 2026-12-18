from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class CategoryCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = None


class CategoryResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    description: str | None
    created_at: datetime


class IngredientCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    category_id: UUID | None = None
    description: str | None = None
    default_unit: str
    storage_info: str | None = Field(default=None, max_length=255)


class IngredientUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    category_id: UUID | None = None
    description: str | None = None
    storage_info: str | None = None
    is_active: bool | None = None


class IngredientResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    category_id: UUID | None
    category_name: str | None
    name: str
    description: str | None
    default_unit: str
    storage_info: str | None
    is_active: bool
    created_at: datetime


class BatchReceiveRequest(BaseModel):
    ingredient_id: UUID
    quantity: Decimal = Field(gt=0)
    unit: str
    expiry_date: date | None = None
    unit_cost: Decimal | None = Field(default=None, ge=0)
    purchase_reference: str | None = Field(default=None, max_length=120)
    reason: str = Field(default="Stock receipt", min_length=3, max_length=255)
    source_type: str = Field(default="MANUAL", min_length=2, max_length=50)


class BatchResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    ingredient_id: UUID
    ingredient_name: str
    initial_quantity: Decimal
    remaining_quantity: Decimal
    unit: str
    unit_cost: Decimal | None
    received_at: datetime
    expiry_date: date | None
    purchase_reference: str | None
    is_expired: bool


class ConsumeStockRequest(BaseModel):
    ingredient_id: UUID
    quantity: Decimal = Field(gt=0)
    unit: str
    reason: str = Field(min_length=3, max_length=255)
    source_type: str = Field(default="KITCHEN_CONSUMPTION", min_length=2, max_length=50)
    source_reference: str | None = Field(default=None, max_length=150)


class AdjustStockRequest(BaseModel):
    ingredient_id: UUID
    batch_id: UUID | None = None
    adjustment_type: str = Field(pattern="^(ADJUSTMENT_IN|ADJUSTMENT_OUT|WASTE_DISPOSAL)$")
    quantity: Decimal = Field(gt=0)
    unit: str
    reason: str = Field(min_length=3, max_length=255)
    source_reference: str | None = Field(default=None, max_length=150)
    expiry_date: date | None = None


class MovementResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    ingredient_id: UUID
    ingredient_name: str
    batch_id: UUID | None
    movement_type: str
    quantity: Decimal
    unit: str
    reason: str
    source_type: str
    source_reference: str | None
    actor_user_id: UUID | None
    created_at: datetime


class ThresholdSetRequest(BaseModel):
    ingredient_id: UUID
    min_quantity: Decimal = Field(ge=0)
    max_quantity: Decimal | None = Field(default=None, ge=0)
    unit: str


class ThresholdResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    ingredient_id: UUID
    min_quantity: Decimal
    max_quantity: Decimal | None
    unit: str
    updated_at: datetime


class TransferItemRequest(BaseModel):
    ingredient_id: UUID
    quantity: Decimal = Field(gt=0)
    unit: str


class TransferCreateRequest(BaseModel):
    source_location_id: UUID
    destination_location_id: UUID
    notes: str | None = None
    items: list[TransferItemRequest] = Field(min_length=1)


class TransferItemResponse(BaseModel):
    id: UUID
    ingredient_id: UUID
    ingredient_name: str
    requested_quantity: Decimal
    dispatched_quantity: Decimal | None
    received_quantity: Decimal | None
    unit: str
    earliest_expiry_date: date | None


class TransferResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    source_location_id: UUID
    destination_location_id: UUID
    status: str
    requested_by: UUID
    approved_by: UUID | None
    dispatched_by: UUID | None
    received_by: UUID | None
    notes: str | None
    created_at: datetime
    approved_at: datetime | None
    dispatched_at: datetime | None
    received_at: datetime | None
    items: list[TransferItemResponse]
