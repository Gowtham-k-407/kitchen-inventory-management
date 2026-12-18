from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class ExpiryScanRequest(BaseModel):
    warning_days: int = Field(default=5, ge=1, le=60)


class ExpiryAlertResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    batch_id: UUID
    ingredient_id: UUID
    ingredient_name: str
    quantity: Decimal
    unit: str
    expiry_date: date
    days_remaining: int
    alert_level: str
    wastage_risk_score: Decimal
    estimated_loss_value: Decimal | None
    status: str
    created_at: datetime


class PromotionApprovalResponse(BaseModel):
    id: UUID
    actor_user_id: UUID
    decision: str
    notes: str | None
    created_at: datetime


class PromotionRecommendationResponse(BaseModel):
    id: UUID
    tenant_id: UUID
    location_id: UUID
    ingredient_id: UUID
    ingredient_name: str
    batch_id: UUID
    title: str
    offer_description: str
    target_dish_id: UUID
    target_dish_name: str
    anchor_dish_name: str | None
    recommended_servings: int
    estimated_ingredient_utilization: Decimal
    unit: str
    discount_percent: Decimal
    estimated_promo_cost: Decimal | None
    estimated_revenue: Decimal | None
    estimated_margin: Decimal | None
    economics_calculable: bool
    economics_note: str | None
    status: str
    is_suggestion_only: bool = True
    created_at: datetime
    approvals: list[PromotionApprovalResponse] = Field(default_factory=list)


class PromotionDecisionRequest(BaseModel):
    notes: str | None = None
