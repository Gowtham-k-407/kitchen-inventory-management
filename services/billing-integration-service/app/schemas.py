from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class POSIntegrationCreateRequest(BaseModel):
    provider_name: str = Field(min_length=2, max_length=120)
    integration_type: str = Field(pattern="^(CSV|MANUAL|WEBHOOK|REST_API)$")
    config_json: dict[str, Any] = Field(default_factory=dict)
    webhook_secret: str | None = Field(default=None, min_length=8)


class POSIntegrationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    provider_name: str
    integration_type: str
    status: str
    config_json: dict[str, Any]
    created_at: datetime


class ManualSaleItem(BaseModel):
    sale_date: date
    dish_id: UUID | None = None
    dish_name: str = Field(min_length=1, max_length=200)
    quantity_sold: Decimal = Field(gt=0)
    unit_price: Decimal | None = Field(default=None, ge=0)
    external_reference: str | None = Field(default=None, max_length=180)


class ManualSalesBatchRequest(BaseModel):
    items: list[ManualSaleItem] = Field(min_length=1)


class WebhookSalesPayload(BaseModel):
    provider_name: str = Field(min_length=2, max_length=120)
    events: list[dict[str, Any]] = Field(min_length=1)


class ImportJobResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    source_type: str
    status: str
    total_records: int
    imported_records: int
    duplicate_records: int
    failed_records: int
    failures_json: list[dict[str, Any]]
    created_at: datetime


class ImportedSaleResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    sale_date: date
    dish_id: UUID | None
    dish_name: str
    quantity_sold: Decimal
    unit_price: Decimal | None
    total_amount: Decimal | None
    source_type: str
    external_reference: str | None
    created_at: datetime
