from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID

from kim_contracts.billing import NormalizedSaleRecordDTO
from kim_contracts.inventory import BatchAvailabilityDTO
from kim_contracts.recipe import DishRecipeDTO
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import BusinessRuleError, NotFoundError
from kim_common.units import convert_quantity
from app.config import get_settings
from app.models import ExpiryAlert, PromotionApproval, PromotionRecommendation


def scan_expiry_and_recommend(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    batches: list[BatchAvailabilityDTO],
    recipes: list[DishRecipeDTO],
    sales: list[NormalizedSaleRecordDTO],
    warning_days: int | None = None,
) -> tuple[list[ExpiryAlert], list[PromotionRecommendation]]:
    settings = get_settings()
    warn_days = warning_days or settings.default_warning_days

    # Resolve previous open alerts for this location so fresh scan reflects current batches
    for old_alert in db.scalars(
        select(ExpiryAlert).where(
            ExpiryAlert.tenant_id == tenant_id,
            ExpiryAlert.location_id == location_id,
            ExpiryAlert.status == "OPEN",
        )
    ).all():
        old_alert.status = "RESOLVED"

    # Compute dish popularity from historical sales
    dish_sales_qty: dict[str, Decimal] = {}
    for s in sales:
        if s.location_id == location_id:
            key = s.dish_name.strip().lower()
            dish_sales_qty[key] = dish_sales_qty.get(key, Decimal("0")) + s.quantity_sold

    sorted_popular_dishes = sorted(dish_sales_qty.items(), key=lambda kv: kv[1], reverse=True)
    top_anchor_dish = sorted_popular_dishes[0][0] if sorted_popular_dishes else None

    # Index recipes by ingredient_id
    recipes_by_ing: dict[UUID, list[DishRecipeDTO]] = {}
    for r in recipes:
        if not r.is_active:
            continue
        for ri in r.ingredients:
            recipes_by_ing.setdefault(ri.ingredient_id, []).append(r)

    created_alerts: list[ExpiryAlert] = []
    created_promos: list[PromotionRecommendation] = []

    for b in batches:
        if b.location_id != location_id or b.expiry_date is None or b.days_to_expiry is None:
            continue
        if b.remaining_quantity <= 0:
            continue
        if b.days_to_expiry > warn_days:
            continue

        if b.days_to_expiry < 0:
            level = "EXPIRED"
            risk = Decimal("100.00")
        elif b.days_to_expiry <= settings.critical_days:
            level = "CRITICAL"
            risk = Decimal("85.00")
        else:
            level = "WARNING"
            risk = Decimal(str(max(30, min(80, int(90 - b.days_to_expiry * 10))))).quantize(Decimal("0.01"))

        loss_val = (
            (b.remaining_quantity * b.unit_cost).quantize(Decimal("0.01"))
            if b.unit_cost is not None
            else None
        )
        alert = ExpiryAlert(
            tenant_id=tenant_id,
            location_id=location_id,
            batch_id=b.batch_id,
            ingredient_id=b.ingredient_id,
            ingredient_name=b.ingredient_name,
            quantity=b.remaining_quantity,
            unit=b.unit,
            expiry_date=b.expiry_date,
            days_remaining=b.days_to_expiry,
            alert_level=level,
            wastage_risk_score=risk,
            estimated_loss_value=loss_val,
            status="OPEN",
        )
        db.add(alert)
        created_alerts.append(alert)

        # FOOD SAFETY RULE: Never recommend using expired ingredients!
        if b.days_to_expiry < 0:
            continue

        candidate_dishes = recipes_by_ing.get(b.ingredient_id, [])
        if not candidate_dishes:
            continue

        # Prefer highest historical demand dish using this expiring ingredient
        candidate_dishes_sorted = sorted(
            candidate_dishes,
            key=lambda d: dish_sales_qty.get(d.dish_name.strip().lower(), Decimal("0")),
            reverse=True,
        )
        target_dish = candidate_dishes_sorted[0]
        target_ri = next(ri for ri in target_dish.ingredients if ri.ingredient_id == b.ingredient_id)

        try:
            qty_per_serving_in_batch_unit = convert_quantity(
                target_ri.quantity_per_serving, target_ri.unit, b.unit
            )
        except Exception:
            continue

        if qty_per_serving_in_batch_unit <= 0:
            continue

        servings_possible = int((b.remaining_quantity / qty_per_serving_in_batch_unit).to_integral_value())
        if servings_possible <= 0:
            continue

        utilized = min(
            b.remaining_quantity,
            (Decimal(servings_possible) * qty_per_serving_in_batch_unit),
        ).quantize(Decimal("0.0001"))

        # Check for bundle offer opportunity when a popular anchor dish exists
        anchor_name: str | None = None
        if top_anchor_dish and top_anchor_dish != target_dish.dish_name.strip().lower():
            anchor_dto = next(
                (r for r in recipes if r.dish_name.strip().lower() == top_anchor_dish),
                None,
            )
            anchor_name = anchor_dto.dish_name if anchor_dto else None

        if anchor_name:
            discount_pct = Decimal("33.00")
            title = f"Bundle Promo: Buy 2 {anchor_name}, Get 1 {target_dish.dish_name} Free"
            offer_desc = (
                f"Suggested offer to utilize {utilized} {b.unit} of {b.ingredient_name} "
                f"(expiring in {b.days_to_expiry} day(s)): Buy 2 {anchor_name}, Get 1 {target_dish.dish_name} Free "
                f"(up to {servings_possible} promotional servings)."
            )
        else:
            discount_pct = Decimal("20.00")
            title = f"Flash Offer: {discount_pct}% Off {target_dish.dish_name}"
            offer_desc = (
                f"Suggested offer to utilize {utilized} {b.unit} of {b.ingredient_name} "
                f"(expiring in {b.days_to_expiry} day(s)): {discount_pct}% discount on {target_dish.dish_name} "
                f"(up to {servings_possible} servings)."
            )

        # Evaluate promotion economics without fabricating values
        if target_dish.selling_price is not None and b.unit_cost is not None:
            est_rev = (Decimal(servings_possible) * target_dish.selling_price * (Decimal("1") - discount_pct / Decimal("100"))).quantize(Decimal("0.01"))
            est_cost = (utilized * b.unit_cost).quantize(Decimal("0.01"))
            est_margin = (est_rev - est_cost).quantize(Decimal("0.01"))
            econ_ok = True
            econ_note = "Calculated from dish selling_price and batch ingredient unit_cost (excludes unmodeled secondary ingredient costs)."
        else:
            est_rev = None
            est_cost = None
            est_margin = None
            econ_ok = False
            econ_note = "Profitability cannot be calculated: missing dish selling_price or ingredient batch unit_cost."

        promo = PromotionRecommendation(
            tenant_id=tenant_id,
            location_id=location_id,
            ingredient_id=b.ingredient_id,
            ingredient_name=b.ingredient_name,
            batch_id=b.batch_id,
            title=title,
            offer_description=offer_desc,
            target_dish_id=target_dish.dish_id,
            target_dish_name=target_dish.dish_name,
            anchor_dish_name=anchor_name,
            recommended_servings=servings_possible,
            estimated_ingredient_utilization=utilized,
            unit=b.unit,
            discount_percent=discount_pct,
            estimated_promo_cost=est_cost,
            estimated_revenue=est_rev,
            estimated_margin=est_margin,
            economics_calculable=econ_ok,
            economics_note=econ_note,
            status="RECOMMENDED",
        )
        db.add(promo)
        created_promos.append(promo)

    db.commit()
    for p in created_promos:
        db.refresh(p)
    for a in created_alerts:
        db.refresh(a)
    return created_alerts, created_promos


def _load_promo(db: Session, *, tenant_id: UUID, recommendation_id: UUID) -> PromotionRecommendation:
    promo = db.scalar(
        select(PromotionRecommendation)
        .options(joinedload(PromotionRecommendation.approvals))
        .where(
            PromotionRecommendation.id == recommendation_id,
            PromotionRecommendation.tenant_id == tenant_id,
        )
    )
    if promo is None:
        raise NotFoundError("Promotion recommendation not found in this tenant")
    return promo


def transition_promotion(
    db: Session,
    *,
    tenant_id: UUID,
    recommendation_id: UUID,
    actor_user_id: UUID,
    action: str,
    notes: str | None = None,
) -> PromotionRecommendation:
    promo = _load_promo(db, tenant_id=tenant_id, recommendation_id=recommendation_id)

    allowed_transitions: dict[str, tuple[set[str], str, str]] = {
        "submit": ({"DRAFT", "RECOMMENDED"}, "PENDING_APPROVAL", "SUBMITTED"),
        "approve": ({"RECOMMENDED", "PENDING_APPROVAL"}, "APPROVED", "APPROVED"),
        "reject": ({"DRAFT", "RECOMMENDED", "PENDING_APPROVAL"}, "REJECTED", "REJECTED"),
        "activate": ({"APPROVED"}, "ACTIVE", "ACTIVATED"),
        "cancel": ({"RECOMMENDED", "PENDING_APPROVAL", "APPROVED", "ACTIVE"}, "CANCELLED", "CANCELLED"),
    }
    if action not in allowed_transitions:
        raise BusinessRuleError(f"Unsupported promotion action '{action}'")

    valid_from, new_status, decision_label = allowed_transitions[action]
    if promo.status not in valid_from:
        raise BusinessRuleError(
            f"Cannot perform '{action}' on promotion in status '{promo.status}'",
            code="INVALID_PROMOTION_TRANSITION",
        )

    promo.status = new_status
    db.add(
        PromotionApproval(
            recommendation_id=promo.id,
            tenant_id=promo.tenant_id,
            location_id=promo.location_id,
            actor_user_id=actor_user_id,
            decision=decision_label,
            notes=notes,
        )
    )
    db.commit()
    return _load_promo(db, tenant_id=tenant_id, recommendation_id=promo.id)


def list_expiry_alerts(db: Session, *, tenant_id: UUID, location_id: UUID | None, open_only: bool = True) -> list[ExpiryAlert]:
    stmt = select(ExpiryAlert).where(ExpiryAlert.tenant_id == tenant_id)
    if location_id is not None:
        stmt = stmt.where(ExpiryAlert.location_id == location_id)
    if open_only:
        stmt = stmt.where(ExpiryAlert.status == "OPEN")
    return list(db.scalars(stmt.order_by(ExpiryAlert.days_remaining.asc(), ExpiryAlert.created_at.desc())).all())


def list_promotions(db: Session, *, tenant_id: UUID, location_id: UUID | None) -> list[PromotionRecommendation]:
    stmt = (
        select(PromotionRecommendation)
        .options(joinedload(PromotionRecommendation.approvals))
        .where(PromotionRecommendation.tenant_id == tenant_id)
    )
    if location_id is not None:
        stmt = stmt.where(PromotionRecommendation.location_id == location_id)
    return list(db.scalars(stmt.order_by(PromotionRecommendation.created_at.desc())).unique().all())
