from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class RequisitionCreateRequest(BaseModel):
    ingredient_id: UUID
    ingredient_name: str = Field(min_length=1, max_length=200)
    requested_quantity: Decimal = Field(gt=0)
    unit: str
    source_type: str = Field(default="MANUAL", max_length=40)
    source_reference: str | None = None


class RequisitionResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    ingredient_id: UUID
    ingredient_name: str
    requested_quantity: Decimal
    unit: str
    source_type: str
    source_reference: str | None
    status: str
    requested_by: UUID
    created_at: datetime


class POItemInput(BaseModel):
    ingredient_id: UUID
    ingredient_name: str = Field(min_length=1, max_length=200)
    ordered_quantity: Decimal = Field(gt=0)
    unit: str
    unit_price: Decimal = Field(ge=0)


class PurchaseOrderCreateRequest(BaseModel):
    vendor_id: UUID
    vendor_name: str = Field(min_length=1, max_length=200)
    expected_delivery_date: date | None = None
    notes: str | None = None
    requisition_ids: list[UUID] = Field(default_factory=list)
    items: list[POItemInput] = Field(min_length=1)


class POItemResponse(BaseModel):
    id: UUID
    ingredient_id: UUID
    ingredient_name: str
    ordered_quantity: Decimal
    received_quantity: Decimal | None
    unit: str
    unit_price: Decimal
    line_total: Decimal


class DeliveryRecordResponse(BaseModel):
    id: UUID
    verified_by: UUID
    delivered_on_time: bool
    notes: str | None
    inventory_sync_status: str
    inventory_batch_ids: list[str]
    received_at: datetime


class PurchaseOrderResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    po_number: str
    vendor_id: UUID
    vendor_name: str
    status: str
    submission_mode: str
    total_amount: Decimal
    expected_delivery_date: date | None
    notes: str | None
    created_by: UUID
    approved_by: UUID | None
    submitted_at: datetime | None
    created_at: datetime
    items: list[POItemResponse]
    deliveries: list[DeliveryRecordResponse] = Field(default_factory=list)


class GoodsReceiptItemInput(BaseModel):
    ingredient_id: UUID
    received_quantity: Decimal = Field(gt=0)
    expiry_date: date | None = None


class GoodsReceiptRequest(BaseModel):
    delivered_on_time: bool = True
    notes: str | None = None
    items: list[GoodsReceiptItemInput] = Field(min_length=1)
