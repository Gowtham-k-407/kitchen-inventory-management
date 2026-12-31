from uuid import UUID

from fastapi import APIRouter, Depends, status
from kim_contracts.authz import ScopeType
from kim_contracts.billing import NormalizedSaleRecordDTO
from kim_contracts.inventory import BatchAvailabilityDTO
from kim_contracts.recipe import DishRecipeDTO
from sqlalchemy.orm import Session

from kim_common.authz import AuthContext
from kim_common.errors import ForbiddenError
from app.config import get_settings
from app.db import get_db
from app.deps import get_http_client, require_permission
from app.models import PromotionRecommendation
from app.schemas import (
    ExpiryAlertResponse,
    ExpiryScanRequest,
    PromotionApprovalResponse,
    PromotionDecisionRequest,
    PromotionRecommendationResponse,
)
from app.services import expiry_promo_service

router = APIRouter(prefix="/api/v1", tags=["Expiry & Promotion Intelligence"])


def _to_promo_resp(p: PromotionRecommendation) -> PromotionRecommendationResponse:
    return PromotionRecommendationResponse(
        id=p.id,
        tenant_id=p.tenant_id,
        location_id=p.location_id,
        ingredient_id=p.ingredient_id,
        ingredient_name=p.ingredient_name,
        batch_id=p.batch_id,
        title=p.title,
        offer_description=p.offer_description,
        target_dish_id=p.target_dish_id,
        target_dish_name=p.target_dish_name,
        anchor_dish_name=p.anchor_dish_name,
        recommended_servings=p.recommended_servings,
        estimated_ingredient_utilization=p.estimated_ingredient_utilization,
        unit=p.unit,
        discount_percent=p.discount_percent,
        estimated_promo_cost=p.estimated_promo_cost,
        estimated_revenue=p.estimated_revenue,
        estimated_margin=p.estimated_margin,
        economics_calculable=p.economics_calculable,
        economics_note=p.economics_note,
        status=p.status,
        is_suggestion_only=p.status in {"DRAFT", "RECOMMENDED", "PENDING_APPROVAL"},
        created_at=p.created_at,
        approvals=[PromotionApprovalResponse.model_validate(a, from_attributes=True) for a in p.approvals],
    )


async def _fetch_expiry_inputs(
    *, tenant_id: UUID, location_id: UUID
) -> tuple[list[BatchAvailabilityDTO], list[DishRecipeDTO], list[NormalizedSaleRecordDTO]]:
    settings = get_settings()
    client = get_http_client()

    b_resp = await client.request(
        "GET",
        f"{settings.inventory_service_url.rstrip('/')}/internal/batches",
        params={"tenant_id": str(tenant_id), "location_id": str(location_id), "include_expired": "true"},
    )
    batches = [BatchAvailabilityDTO.model_validate(x) for x in b_resp.json()] if b_resp.status_code == 200 else []

    r_resp = await client.request(
        "GET",
        f"{settings.recipe_service_url.rstrip('/')}/internal/dishes",
        params={"tenant_id": str(tenant_id)},
    )
    recipes = [DishRecipeDTO.model_validate(x) for x in r_resp.json()] if r_resp.status_code == 200 else []

    s_resp = await client.request(
        "GET",
        f"{settings.billing_service_url.rstrip('/')}/internal/sales",
        params={"tenant_id": str(tenant_id), "location_id": str(location_id)},
    )
    sales = [NormalizedSaleRecordDTO.model_validate(x) for x in s_resp.json()] if s_resp.status_code == 200 else []
    return batches, recipes, sales


@router.post("/expiry/scan", status_code=status.HTTP_201_CREATED)
async def scan_expiry(
    payload: ExpiryScanRequest = ExpiryScanRequest(),
    ctx: AuthContext = Depends(require_permission("promotion.recommend", require_tenant=True, require_location=True)),
    db: Session = Depends(get_db),
) -> dict:
    batches, recipes, sales = await _fetch_expiry_inputs(
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
    )
    alerts, promos = expiry_promo_service.scan_expiry_and_recommend(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        location_id=ctx.location_id,  # type: ignore[arg-type]
        actor_user_id=ctx.user_id,
        batches=batches,
        recipes=recipes,
        sales=sales,
        warning_days=payload.warning_days,
    )
    return {
        "alerts": [ExpiryAlertResponse.model_validate(a, from_attributes=True) for a in alerts],
        "recommendations": [_to_promo_resp(p) for p in promos],
    }


@router.get("/expiry/alerts", response_model=list[ExpiryAlertResponse])
def list_alerts(
    open_only: bool = True,
    ctx: AuthContext = Depends(require_permission("expiry.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[ExpiryAlertResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required")
    rows = expiry_promo_service.list_expiry_alerts(
        db, tenant_id=ctx.tenant_id, location_id=ctx.location_id, open_only=open_only  # type: ignore[arg-type]
    )
    return [ExpiryAlertResponse.model_validate(a, from_attributes=True) for a in rows]


@router.get("/promotions/recommendations", response_model=list[PromotionRecommendationResponse])
def list_recommendations(
    ctx: AuthContext = Depends(require_permission("promotion.read", require_tenant=True)),
    db: Session = Depends(get_db),
) -> list[PromotionRecommendationResponse]:
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id is None:
        raise ForbiddenError("Location context required")
    rows = expiry_promo_service.list_promotions(
        db, tenant_id=ctx.tenant_id, location_id=ctx.location_id  # type: ignore[arg-type]
    )
    return [_to_promo_resp(p) for p in rows]


@router.post("/promotions/recommendations/{recommendation_id}/submit", response_model=PromotionRecommendationResponse)
def submit_promotion(
    recommendation_id: UUID,
    payload: PromotionDecisionRequest = PromotionDecisionRequest(),
    ctx: AuthContext = Depends(require_permission("promotion.recommend", require_tenant=True)),
    db: Session = Depends(get_db),
) -> PromotionRecommendationResponse:
    p = expiry_promo_service._load_promo(db, tenant_id=ctx.tenant_id, recommendation_id=recommendation_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != p.location_id:
        raise ForbiddenError("Promotion belongs to another location")
    updated = expiry_promo_service.transition_promotion(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        recommendation_id=recommendation_id,
        actor_user_id=ctx.user_id,
        action="submit",
        notes=payload.notes,
    )
    return _to_promo_resp(updated)


@router.post("/promotions/recommendations/{recommendation_id}/approve", response_model=PromotionRecommendationResponse)
def approve_promotion(
    recommendation_id: UUID,
    payload: PromotionDecisionRequest = PromotionDecisionRequest(),
    ctx: AuthContext = Depends(require_permission("promotion.recommendation.approve", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> PromotionRecommendationResponse:
    p = expiry_promo_service._load_promo(db, tenant_id=ctx.tenant_id, recommendation_id=recommendation_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != p.location_id:
        raise ForbiddenError("Promotion belongs to another location")
    updated = expiry_promo_service.transition_promotion(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        recommendation_id=recommendation_id,
        actor_user_id=ctx.user_id,
        action="approve",
        notes=payload.notes,
    )
    return _to_promo_resp(updated)


@router.post("/promotions/recommendations/{recommendation_id}/reject", response_model=PromotionRecommendationResponse)
def reject_promotion(
    recommendation_id: UUID,
    payload: PromotionDecisionRequest = PromotionDecisionRequest(),
    ctx: AuthContext = Depends(require_permission("promotion.recommendation.approve", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> PromotionRecommendationResponse:
    p = expiry_promo_service._load_promo(db, tenant_id=ctx.tenant_id, recommendation_id=recommendation_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != p.location_id:
        raise ForbiddenError("Promotion belongs to another location")
    updated = expiry_promo_service.transition_promotion(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        recommendation_id=recommendation_id,
        actor_user_id=ctx.user_id,
        action="reject",
        notes=payload.notes,
    )
    return _to_promo_resp(updated)


@router.post("/promotions/recommendations/{recommendation_id}/activate", response_model=PromotionRecommendationResponse)
def activate_promotion(
    recommendation_id: UUID,
    payload: PromotionDecisionRequest = PromotionDecisionRequest(),
    ctx: AuthContext = Depends(require_permission("promotion.recommendation.approve", require_tenant=True, fresh=True)),
    db: Session = Depends(get_db),
) -> PromotionRecommendationResponse:
    p = expiry_promo_service._load_promo(db, tenant_id=ctx.tenant_id, recommendation_id=recommendation_id)  # type: ignore[arg-type]
    if ctx.resolved_scope == ScopeType.LOCATION and ctx.location_id != p.location_id:
        raise ForbiddenError("Promotion belongs to another location")
    updated = expiry_promo_service.transition_promotion(
        db,
        tenant_id=ctx.tenant_id,  # type: ignore[arg-type]
        recommendation_id=recommendation_id,
        actor_user_id=ctx.user_id,
        action="activate",
        notes=payload.notes,
    )
    return _to_promo_resp(updated)
