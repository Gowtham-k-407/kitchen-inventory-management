from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class VendorCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    contact_name: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    address: str | None = None
    delivery_schedule: str | None = None


class VendorUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    contact_name: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    address: str | None = None
    delivery_schedule: str | None = None
    is_active: bool | None = None


class VendorIngredientUpsertRequest(BaseModel):
    ingredient_id: UUID
    ingredient_name: str = Field(min_length=1, max_length=200)
    unit_price: Decimal = Field(ge=0)
    unit: str
    min_order_quantity: Decimal = Field(default=Decimal("1"), gt=0)
    lead_time_days: int = Field(default=1, ge=0, le=90)
    is_available: bool = True


class VendorIngredientResponse(BaseModel):
    id: UUID
    vendor_id: UUID
    ingredient_id: UUID
    ingredient_name: str
    unit_price: Decimal
    unit: str
    min_order_quantity: Decimal
    lead_time_days: int
    is_available: bool
    updated_at: datetime


class VendorResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    contact_name: str | None
    contact_email: str | None
    contact_phone: str | None
    address: str | None
    delivery_schedule: str | None
    is_active: bool
    completed_orders: int
    on_time_deliveries: int
    reliability_score: Decimal | None
    created_at: datetime
    supplied_ingredients: list[VendorIngredientResponse] = Field(default_factory=list)


class VendorReliabilityUpdateRequest(BaseModel):
    tenant_id: UUID
    vendor_id: UUID
    on_time: bool
