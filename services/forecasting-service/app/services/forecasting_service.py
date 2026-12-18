from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from kim_contracts.billing import NormalizedSaleRecordDTO
from kim_contracts.forecasting import ReplenishmentRecommendationDTO
from kim_contracts.inventory import LocationStockSummary
from kim_contracts.recipe import DishRecipeDTO
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from kim_common.errors import NotFoundError
from kim_common.units import convert_quantity
from app.config import get_settings
from app.models import ForecastResult, ForecastRun, ModelMetric, ReplenishmentRecommendation
from app.schemas import ForecastRunRequest
from app.services.ml_engine import forecast_dish_series


def generate_forecast_run(
    db: Session,
    *,
    tenant_id: UUID,
    location_id: UUID,
    actor_user_id: UUID,
    sales_records: list[NormalizedSaleRecordDTO],
    recipes: list[DishRecipeDTO],
    stock_summaries: list[LocationStockSummary],
    req: ForecastRunRequest,
) -> ForecastRun:
    settings = get_settings()
    holiday_set = set(req.holiday_dates)
    start_date = date.today() + timedelta(days=1)

    if not sales_records:
        run = ForecastRun(
            tenant_id=tenant_id,
            location_id=location_id,
            horizon_days=req.horizon_days,
            status="INSUFFICIENT_DATA",
            data_sufficiency="INSUFFICIENT_DATA",
            history_days_count=0,
            notes="No historical sales records found for this location. Import CSV or enter manual sales to generate forecasts.",
            triggered_by=actor_user_id,
        )
        db.add(run)
        db.commit()
        return get_forecast_run(db, tenant_id=tenant_id, run_id=run.id)

    df = pd.DataFrame(
        [
            {
                "sale_date": s.sale_date,
                "dish_id": str(s.dish_id) if s.dish_id else None,
                "dish_name": s.dish_name,
                "quantity_sold": float(s.quantity_sold),
            }
            for s in sales_records
        ]
    )
    distinct_days = int(df["sale_date"].nunique())
    if distinct_days >= settings.min_days_for_ml:
        sufficiency = "DATA_SUFFICIENT"
        run_status = "COMPLETED"
        notes = f"Evaluated baseline and Scikit-learn models across {distinct_days} historical sales days."
    elif distinct_days >= 7:
        sufficiency = "LIMITED_DATA"
        run_status = "COMPLETED"
        notes = (
            f"Limited history ({distinct_days} days < {settings.min_days_for_ml} days). "
            "Using statistical day-of-week exponential smoothing baseline instead of complex ML."
        )
    else:
        sufficiency = "INSUFFICIENT_DATA"
        run_status = "INSUFFICIENT_DATA"
        notes = (
            f"Insufficient history ({distinct_days} days). Showing baseline mean estimates clearly marked as limited-data estimates."
        )

    run = ForecastRun(
        tenant_id=tenant_id,
        location_id=location_id,
        horizon_days=req.horizon_days,
        status=run_status,
        data_sufficiency=sufficiency,
        history_days_count=distinct_days,
        notes=notes,
        triggered_by=actor_user_id,
    )
    db.add(run)
    db.flush()

    recipe_by_dish_name = {r.dish_name.strip().lower(): r for r in recipes}
    recipe_by_dish_id = {r.dish_id: r for r in recipes}
    stock_by_ing = {s.ingredient_id: s for s in stock_summaries if s.location_id == location_id}

    # Aggregate ingredient demand across horizon
    ing_demand: dict[UUID, tuple[str, Decimal, str]] = {}

    grouped_daily = df.groupby(["dish_name", "sale_date"], as_index=False)["quantity_sold"].sum()
    for dish_name, dish_df in grouped_daily.groupby("dish_name"):
        dish_name_str = str(dish_name)
        matched_recipe = recipe_by_dish_name.get(dish_name_str.strip().lower())
        if matched_recipe is None:
            # Try matching by dish_id from sales rows
            ids = df.loc[df["dish_name"] == dish_name_str, "dish_id"].dropna().unique()
            if len(ids) > 0:
                matched_recipe = recipe_by_dish_id.get(UUID(str(ids[0])))

        out = forecast_dish_series(
            dish_name=dish_name_str,
            daily_df=dish_df[["sale_date", "quantity_sold"]],
            horizon_days=req.horizon_days,
            start_forecast_date=start_date,
            holiday_dates=holiday_set,
            min_days_for_ml=settings.min_days_for_ml,
        )

        total_dish_forecast = Decimal("0")
        for idx, (f_date, pred_qty) in enumerate(out.predictions, start=1):
            dec_pred = Decimal(str(pred_qty)).quantize(Decimal("0.0001"))
            total_dish_forecast += dec_pred
            db.add(
                ForecastResult(
                    run_id=run.id,
                    tenant_id=tenant_id,
                    location_id=location_id,
                    target_type="DISH",
                    target_id=matched_recipe.dish_id if matched_recipe else None,
                    target_name=dish_name_str,
                    forecast_date=f_date,
                    horizon_day=idx,
                    predicted_quantity=dec_pred,
                    unit="servings",
                    model_name=out.model_name,
                    model_version=out.model_version,
                    data_basis=out.data_basis,
                )
            )

        for m in out.metrics:
            db.add(
                ModelMetric(
                    run_id=run.id,
                    tenant_id=tenant_id,
                    location_id=location_id,
                    dish_name=dish_name_str,
                    model_name=m["model_name"],
                    model_version=m["model_version"],
                    mae=Decimal(str(m["mae"])),
                    rmse=Decimal(str(m["rmse"])),
                    mape=Decimal(str(m["mape"])) if m["mape"] is not None else None,
                    wape=Decimal(str(m["wape"])) if m["wape"] is not None else None,
                    sample_size=m["sample_size"],
                    is_selected=m["is_selected"],
                    notes=m.get("note"),
                )
            )

        if matched_recipe and total_dish_forecast > 0:
            for ri in matched_recipe.ingredients:
                wastage = Decimal("1") + (ri.wastage_percent / Decimal("100"))
                qty_needed = total_dish_forecast * ri.quantity_per_serving * wastage
                if ri.ingredient_id not in ing_demand:
                    target_unit = stock_by_ing[ri.ingredient_id].unit if ri.ingredient_id in stock_by_ing else ri.unit
                    conv = convert_quantity(qty_needed, ri.unit, target_unit)
                    ing_demand[ri.ingredient_id] = (ri.ingredient_name, conv, target_unit)
                else:
                    iname, acc_qty, acc_unit = ing_demand[ri.ingredient_id]
                    conv = convert_quantity(qty_needed, ri.unit, acc_unit)
                    ing_demand[ri.ingredient_id] = (iname, acc_qty + conv, acc_unit)

    # Record ingredient demand & replenishment shortages
    for ing_id, (iname, pred_demand, unit) in sorted(ing_demand.items(), key=lambda kv: kv[1][0]):
        pred_demand_q = pred_demand.quantize(Decimal("0.0001"))
        stock_row = stock_by_ing.get(ing_id)
        usable = stock_row.usable_quantity if stock_row else Decimal("0")
        shortage = max(Decimal("0"), pred_demand_q - usable).quantize(Decimal("0.0001"))
        min_thresh = stock_row.min_threshold if (stock_row and stock_row.min_threshold) else Decimal("0")
        recommended = max(Decimal("0"), (pred_demand_q + min_thresh) - usable).quantize(Decimal("0.0001"))

        db.add(
            ForecastResult(
                run_id=run.id,
                tenant_id=tenant_id,
                location_id=location_id,
                target_type="INGREDIENT",
                target_id=ing_id,
                target_name=iname,
                forecast_date=start_date,
                horizon_day=req.horizon_days,
                predicted_quantity=pred_demand_q,
                unit=unit,
                model_name="RecipeDerivedDemand",
                model_version="v1",
                data_basis=sufficiency,
            )
        )

        if shortage > 0 or recommended > 0:
            db.add(
                ReplenishmentRecommendation(
                    run_id=run.id,
                    tenant_id=tenant_id,
                    location_id=location_id,
                    ingredient_id=ing_id,
                    ingredient_name=iname,
                    unit=unit,
                    current_usable_stock=usable,
                    predicted_demand=pred_demand_q,
                    shortage_quantity=shortage,
                    recommended_order_quantity=recommended,
                    confidence_label=sufficiency,
                    forecast_horizon_days=req.horizon_days,
                )
            )

    db.commit()
    return get_forecast_run(db, tenant_id=tenant_id, run_id=run.id)


def get_forecast_run(db: Session, *, tenant_id: UUID, run_id: UUID) -> ForecastRun:
    run = db.scalar(
        select(ForecastRun)
        .options(
            joinedload(ForecastRun.results),
            joinedload(ForecastRun.metrics),
            joinedload(ForecastRun.replenishments),
        )
        .where(ForecastRun.id == run_id, ForecastRun.tenant_id == tenant_id)
    )
    if run is None:
        raise NotFoundError("Forecast run not found in this tenant")
    return run


def list_forecast_runs(db: Session, *, tenant_id: UUID, location_id: UUID | None) -> list[ForecastRun]:
    stmt = (
        select(ForecastRun)
        .options(
            joinedload(ForecastRun.results),
            joinedload(ForecastRun.metrics),
            joinedload(ForecastRun.replenishments),
        )
        .where(ForecastRun.tenant_id == tenant_id)
    )
    if location_id is not None:
        stmt = stmt.where(ForecastRun.location_id == location_id)
    return list(db.scalars(stmt.order_by(ForecastRun.created_at.desc()).limit(20)).unique().all())


def get_latest_replenishments(
    db: Session, *, tenant_id: UUID, location_id: UUID
) -> list[ReplenishmentRecommendationDTO]:
    latest_run = db.scalar(
        select(ForecastRun)
        .options(joinedload(ForecastRun.replenishments))
        .where(ForecastRun.tenant_id == tenant_id, ForecastRun.location_id == location_id)
        .order_by(ForecastRun.created_at.desc())
    )
    if latest_run is None:
        return []
    return [
        ReplenishmentRecommendationDTO(
            id=r.id,
            tenant_id=r.tenant_id,
            location_id=r.location_id,
            ingredient_id=r.ingredient_id,
            ingredient_name=r.ingredient_name,
            unit=r.unit,
            current_usable_stock=r.current_usable_stock,
            predicted_demand=r.predicted_demand,
            shortage_quantity=r.shortage_quantity,
            recommended_order_quantity=r.recommended_order_quantity,
            confidence_label=r.confidence_label,
            forecast_horizon_days=r.forecast_horizon_days,
            generated_at=r.generated_at,
        )
        for r in latest_run.replenishments
    ]
