from datetime import date, timedelta
from decimal import Decimal
import uuid

from fastapi.testclient import TestClient
from kim_contracts.billing import NormalizedSaleRecordDTO
from kim_contracts.inventory import LocationStockSummary
from kim_contracts.recipe import DishRecipeDTO, RecipeIngredientDTO
from sqlalchemy.orm import Session

from app.schemas import ForecastRunRequest
from app.services.forecasting_service import generate_forecast_run
from tests.conftest import FakeAuthzPolicy, mint_test_jwt


def test_forecasting_insufficient_limited_and_ml_shortage_flow(
    db_session: Session, client: TestClient, auth_policy: FakeAuthzPolicy
) -> None:
    tenant_id = uuid.uuid4()
    other_tenant = uuid.uuid4()
    loc_id = uuid.uuid4()
    user_id = uuid.uuid4()
    other_user = uuid.uuid4()

    auth_policy.grant(user_id, tenant_id, {"forecast.read", "forecast.run"})
    auth_policy.grant(other_user, other_tenant, {"forecast.read"})

    dish_id = uuid.uuid4()
    rice_id = uuid.uuid4()

    recipes = [
        DishRecipeDTO(
            dish_id=dish_id,
            tenant_id=tenant_id,
            dish_name="Chicken Biryani",
            dish_category="MAIN_COURSE",
            selling_price=Decimal("280"),
            ingredients=[
                RecipeIngredientDTO(
                    ingredient_id=rice_id,
                    ingredient_name="Basmati Rice",
                    quantity_per_serving=Decimal("0.25"),
                    unit="kg",
                    wastage_percent=Decimal("0"),
                )
            ],
        )
    ]
    stock = [
        LocationStockSummary(
            ingredient_id=rice_id,
            ingredient_name="Basmati Rice",
            location_id=loc_id,
            unit="kg",
            usable_quantity=Decimal("5.0"),
            expired_quantity=Decimal("0"),
            expiring_soon_quantity=Decimal("0"),
            min_threshold=Decimal("10.0"),
            is_low_stock=True,
        )
    ]

    # 1. No sales -> INSUFFICIENT_DATA
    run_empty = generate_forecast_run(
        db_session,
        tenant_id=tenant_id,
        location_id=loc_id,
        actor_user_id=user_id,
        sales_records=[],
        recipes=recipes,
        stock_summaries=stock,
        req=ForecastRunRequest(horizon_days=7),
    )
    assert run_empty.data_sufficiency == "INSUFFICIENT_DATA"
    assert run_empty.results == []

    # 2. Limited 10-day history -> Baseline model (NOT complex ML)
    start = date.today() - timedelta(days=10)
    limited_sales = [
        NormalizedSaleRecordDTO(
            id=uuid.uuid4(),
            tenant_id=tenant_id,
            location_id=loc_id,
            sale_date=start + timedelta(days=i),
            dish_id=dish_id,
            dish_name="Chicken Biryani",
            quantity_sold=Decimal("20"),
            source_type="CSV",
        )
        for i in range(10)
    ]
    run_limited = generate_forecast_run(
        db_session,
        tenant_id=tenant_id,
        location_id=loc_id,
        actor_user_id=user_id,
        sales_records=limited_sales,
        recipes=recipes,
        stock_summaries=stock,
        req=ForecastRunRequest(horizon_days=7),
    )
    assert run_limited.data_sufficiency == "LIMITED_DATA"
    assert any(m.model_name == "DowExponentialSmoothing" for m in run_limited.metrics)

    # 3. Sufficient 30-day history with zero-demand days -> Evaluates ML models, omits misleading MAPE, detects shortage!
    start_30 = date.today() - timedelta(days=30)
    full_sales = []
    for i in range(30):
        d = start_30 + timedelta(days=i)
        qty = Decimal("0") if i == 25 else Decimal(str(20 + (i % 7) * 3))
        if qty > 0:
            full_sales.append(
                NormalizedSaleRecordDTO(
                    id=uuid.uuid4(),
                    tenant_id=tenant_id,
                    location_id=loc_id,
                    sale_date=d,
                    dish_id=dish_id,
                    dish_name="Chicken Biryani",
                    quantity_sold=qty,
                    source_type="CSV",
                )
            )
    run_ml = generate_forecast_run(
        db_session,
        tenant_id=tenant_id,
        location_id=loc_id,
        actor_user_id=user_id,
        sales_records=full_sales,
        recipes=recipes,
        stock_summaries=stock,
        req=ForecastRunRequest(horizon_days=7),
    )
    assert run_ml.data_sufficiency == "DATA_SUFFICIENT"
    model_names = {m.model_name for m in run_ml.metrics}
    assert {"DowExponentialSmoothing", "RidgeRegression", "RandomForestRegressor", "GradientBoostingRegressor"}.issubset(
        model_names
    )
    # Zero holdout day -> MAPE omitted instead of division by zero
    assert all(m.mape is None for m in run_ml.metrics)
    assert len(run_ml.replenishments) == 1
    assert run_ml.replenishments[0].shortage_quantity > 0

    # API & Tenant Isolation check
    headers = {"Authorization": f"Bearer {mint_test_jwt(user_id)}", "X-Tenant-ID": str(tenant_id)}
    other_headers = {"Authorization": f"Bearer {mint_test_jwt(other_user)}", "X-Tenant-ID": str(other_tenant)}
    assert len(client.get("/api/v1/forecasts/runs", headers=headers).json()) == 3
    assert client.get(f"/api/v1/forecasts/runs/{run_ml.id}", headers=other_headers).status_code == 403
