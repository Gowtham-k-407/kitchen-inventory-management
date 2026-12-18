from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class ForecastRunRequest(BaseModel):
    horizon_days: int = Field(default=7, ge=1, le=30)
    holiday_dates: list[date] = Field(default_factory=list)


class ForecastResultResponse(BaseModel):
    id: UUID
    target_type: str
    target_id: UUID | None
    target_name: str
    forecast_date: date
    horizon_day: int
    predicted_quantity: Decimal
    actual_quantity: Decimal | None
    unit: str
    model_name: str
    model_version: str
    data_basis: str


class ModelMetricResponse(BaseModel):
    id: UUID
    dish_name: str
    model_name: str
    model_version: str
    mae: Decimal
    rmse: Decimal
    mape: Decimal | None
    wape: Decimal | None
    sample_size: int
    is_selected: bool
    notes: str | None


class ReplenishmentResponse(BaseModel):
    id: UUID
    ingredient_id: UUID
    ingredient_name: str
    unit: str
    current_usable_stock: Decimal
    predicted_demand: Decimal
    shortage_quantity: Decimal
    recommended_order_quantity: Decimal
    confidence_label: str
    forecast_horizon_days: int
    generated_at: datetime


class ForecastRunResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    horizon_days: int
    status: str
    data_sufficiency: str
    history_days_count: int
    notes: str | None
    created_at: datetime
    results: list[ForecastResultResponse] = Field(default_factory=list)
    metrics: list[ModelMetricResponse] = Field(default_factory=list)
    replenishments: list[ReplenishmentResponse] = Field(default_factory=list)
