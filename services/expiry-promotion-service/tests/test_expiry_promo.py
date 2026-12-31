from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from fastapi.testclient import TestClient
from kim_contracts.billing import NormalizedSaleRecordDTO
from kim_contracts.inventory import BatchAvailabilityDTO
from kim_contracts.recipe import DishRecipeDTO, RecipeIngredientDTO
from sqlalchemy.orm import Session

from app.services.expiry_promo_service import scan_expiry_and_recommend
from tests.conftest import FakeAuthzPolicy, mint_test_jwt


def test_food_safety_expired_exclusion_promo_economics_and_approval(
    db_session: Session, client: TestClient, auth_policy: FakeAuthzPolicy
) -> None:
    tenant_id = uuid.uuid4()
    loc_id = uuid.uuid4()
    mgr_id = uuid.uuid4()
    cook_id = uuid.uuid4()
    other_tenant = uuid.uuid4()
    other_user = uuid.uuid4()

    auth_policy.grant(mgr_id, tenant_id, {"expiry.read", "promotion.read", "promotion.recommend", "promotion.recommendation.approve"})
    auth_policy.grant(cook_id, tenant_id, {"expiry.read", "promotion.read"})
    auth_policy.grant(other_user, other_tenant, {"promotion.read"})

    masala_id = uuid.uuid4()
    milk_id = uuid.uuid4()
    expired_ing_id = uuid.uuid4()
    biryani_id = uuid.uuid4()
    chicken65_id = uuid.uuid4()
    pasta_id = uuid.uuid4()
    today = date.today()
    now = datetime.now(timezone.utc)

    batches = [
        # Already expired -> alert ONLY, NEVER a promotion recommendation!
        BatchAvailabilityDTO(
            batch_id=uuid.uuid4(),
            ingredient_id=expired_ing_id,
            ingredient_name="Expired Paneer",
            location_id=loc_id,
            remaining_quantity=Decimal("2.0"),
            unit="kg",
            expiry_date=today - timedelta(days=1),
            days_to_expiry=-1,
            unit_cost=Decimal("300"),
            received_at=now,
        ),
        # Expiring Chicken 65 Masala WITH cost -> bundle with Chicken Biryani
        BatchAvailabilityDTO(
            batch_id=uuid.uuid4(),
            ingredient_id=masala_id,
            ingredient_name="Chicken 65 Masala",
            location_id=loc_id,
            remaining_quantity=Decimal("0.60"),
            unit="kg",
            expiry_date=today + timedelta(days=2),
            days_to_expiry=2,
            unit_cost=Decimal("400"),
            received_at=now,
        ),
        # Expiring Milk WITHOUT unit_cost -> missing profitability flagged honestly
        BatchAvailabilityDTO(
            batch_id=uuid.uuid4(),
            ingredient_id=milk_id,
            ingredient_name="Milk",
            location_id=loc_id,
            remaining_quantity=Decimal("3.0"),
            unit="l",
            expiry_date=today + timedelta(days=1),
            days_to_expiry=1,
            unit_cost=None,
            received_at=now,
        ),
    ]

    recipes = [
        DishRecipeDTO(dish_id=biryani_id, tenant_id=tenant_id, dish_name="Chicken Biryani", dish_category="MAIN", selling_price=Decimal("280"), ingredients=[]),
        DishRecipeDTO(
            dish_id=chicken65_id,
            tenant_id=tenant_id,
            dish_name="Chicken 65",
            dish_category="STARTER",
            selling_price=Decimal("220"),
            ingredients=[RecipeIngredientDTO(ingredient_id=masala_id, ingredient_name="Chicken 65 Masala", quantity_per_serving=Decimal("0.03"), unit="kg")],
        ),
        DishRecipeDTO(
            dish_id=pasta_id,
            tenant_id=tenant_id,
            dish_name="Creamy Alfredo Pasta",
            dish_category="MAIN",
            selling_price=Decimal("260"),
            ingredients=[RecipeIngredientDTO(ingredient_id=milk_id, ingredient_name="Milk", quantity_per_serving=Decimal("0.15"), unit="l")],
        ),
        DishRecipeDTO(
            dish_id=uuid.uuid4(),
            tenant_id=tenant_id,
            dish_name="Paneer Tikka",
            dish_category="STARTER",
            selling_price=Decimal("240"),
            ingredients=[RecipeIngredientDTO(ingredient_id=expired_ing_id, ingredient_name="Expired Paneer", quantity_per_serving=Decimal("0.20"), unit="kg")],
        ),
    ]

    sales = [
        NormalizedSaleRecordDTO(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            location_id=loc_id,
            sale_date=today - timedelta(days=1),
            dish_id=biryani_id,
            dish_name="Chicken Biryani",
            quantity_sold=Decimal("80"),
            source_type="CSV",
        )
    ]

    alerts, promos = scan_expiry_and_recommend(
        db_session,
        tenant_id=tenant_id,
        location_id=loc_id,
        actor_user_id=mgr_id,
        batches=batches,
        recipes=recipes,
        sales=sales,
        warning_days=5,
    )
    assert len(alerts) == 3
    assert any(a.alert_level == "EXPIRED" and a.ingredient_name == "Expired Paneer" for a in alerts)

    # Expired ingredient MUST NOT appear in promotion recommendations
    assert len(promos) == 2
    assert all(p.ingredient_name != "Expired Paneer" for p in promos)

    masala_promo = next(p for p in promos if p.ingredient_name == "Chicken 65 Masala")
    assert "Buy 2 Chicken Biryani, Get 1 Chicken 65 Free" in masala_promo.offer_description
    assert masala_promo.economics_calculable is True
    assert masala_promo.estimated_margin is not None

    milk_promo = next(p for p in promos if p.ingredient_name == "Milk")
    assert milk_promo.economics_calculable is False
    assert milk_promo.estimated_margin is None

    # Cook cannot approve promotion (403)
    cook_headers = {"Authorization": f"Bearer {mint_test_jwt(cook_id)}", "X-Tenant-ID": str(tenant_id)}
    assert (
        client.post(f"/api/v1/promotions/recommendations/{masala_promo.id}/approve", headers=cook_headers).status_code
        == 403
    )

    # Manager submits -> approves -> activates
    mgr_headers = {"Authorization": f"Bearer {mint_test_jwt(mgr_id)}", "X-Tenant-ID": str(tenant_id)}
    assert client.post(f"/api/v1/promotions/recommendations/{masala_promo.id}/submit", headers=mgr_headers).json()["status"] == "PENDING_APPROVAL"
    approved = client.post(f"/api/v1/promotions/recommendations/{masala_promo.id}/approve", headers=mgr_headers).json()
    assert approved["status"] == "APPROVED"
    assert approved["is_suggestion_only"] is False
    active = client.post(f"/api/v1/promotions/recommendations/{masala_promo.id}/activate", headers=mgr_headers).json()
    assert active["status"] == "ACTIVE"

    # Cross-tenant isolation
    other_headers = {"Authorization": f"Bearer {mint_test_jwt(other_user)}", "X-Tenant-ID": str(other_tenant)}
    assert client.get("/api/v1/promotions/recommendations", headers=other_headers).json() == []
