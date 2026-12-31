from dataclasses import dataclass
from datetime import date, timedelta
import math
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, root_mean_squared_error


@dataclass
class DishForecastOutput:
    dish_name: str
    predictions: list[tuple[date, float]]
    model_name: str
    model_version: str
    data_basis: str
    metrics: list[dict[str, Any]]


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    total_actual = float(np.sum(np.abs(y_true)))
    wape = float(np.sum(np.abs(y_true - y_pred)) / total_actual * 100.0) if total_actual > 0 else None

    if np.all(y_true >= 1.0):
        mape = float(np.mean(np.abs((y_true - y_pred) / y_true)) * 100.0)
        note = None
    else:
        mape = None
        note = "MAPE omitted because holdout contains zero or near-zero actual demand"
    return {"mae": round(mae, 4), "rmse": round(rmse, 4), "mape": round(mape, 4) if mape is not None else None, "wape": round(wape, 4) if wape is not None else None, "note": note}


def _build_feature_row(target_date: date, history: list[float], holiday_set: set[date]) -> list[float]:
    arr = np.asarray(history, dtype=float)
    lag_1 = float(arr[-1]) if len(arr) >= 1 else 0.0
    lag_7 = float(arr[-7]) if len(arr) >= 7 else float(np.mean(arr))
    roll_7 = float(np.mean(arr[-7:])) if len(arr) >= 1 else 0.0
    roll_14 = float(np.mean(arr[-14:])) if len(arr) >= 1 else 0.0
    dow = target_date.weekday()
    return [
        float(dow),
        1.0 if dow >= 5 else 0.0,
        float(target_date.day),
        float(target_date.month),
        1.0 if target_date in holiday_set else 0.0,
        lag_1,
        lag_7,
        roll_7,
        roll_14,
    ]


def _dow_ewma_baseline(series: pd.Series, target_dates: list[date], alpha: float = 0.3) -> list[float]:
    if series.empty:
        return [0.0 for _ in target_dates]
    ewma_level = float(series.ewm(alpha=alpha, adjust=False).mean().iloc[-1])
    overall_mean = float(series.mean())
    dow_means = series.groupby(series.index.day_of_week).mean().to_dict()

    preds: list[float] = []
    for d in target_dates:
        dow_avg = dow_means.get(d.weekday(), overall_mean)
        if overall_mean > 0 and len(series) >= 7:
            ratio = dow_avg / overall_mean
            val = ewma_level * (0.5 + 0.5 * ratio)
        else:
            val = ewma_level
        preds.append(max(0.0, round(val, 4)))
    return preds


def forecast_dish_series(
    *,
    dish_name: str,
    daily_df: pd.DataFrame,
    horizon_days: int,
    start_forecast_date: date,
    holiday_dates: set[date],
    min_days_for_ml: int = 21,
) -> DishForecastOutput:
    """Forecasts daily dish servings with strict data-sufficiency gating and honest evaluation."""
    if daily_df.empty:
        return DishForecastOutput(
            dish_name=dish_name,
            predictions=[(start_forecast_date + timedelta(days=i), 0.0) for i in range(horizon_days)],
            model_name="InsufficientDataZero",
            model_version="v1",
            data_basis="LIMITED_DATA_ESTIMATE",
            metrics=[],
        )

    min_d = daily_df["sale_date"].min()
    max_d = daily_df["sale_date"].max()
    full_idx = pd.date_range(start=min_d, end=max_d, freq="D")
    series = (
        daily_df.set_index(pd.to_datetime(daily_df["sale_date"]))["quantity_sold"]
        .astype(float)
        .reindex(full_idx, fill_value=0.0)
    )
    n_days = len(series)
    future_dates = [start_forecast_date + timedelta(days=i) for i in range(horizon_days)]

    # Case 1: Very limited history (< 7 days)
    if n_days < 7:
        mean_val = max(0.0, round(float(series.mean()), 4))
        return DishForecastOutput(
            dish_name=dish_name,
            predictions=[(d, mean_val) for d in future_dates],
            model_name="SimpleMeanBaseline",
            model_version="v1",
            data_basis="LIMITED_DATA_ESTIMATE",
            metrics=[],
        )

    # Case 2: Moderate history (7 <= n_days < min_days_for_ml) -> Baseline EWMA + Day-of-Week with backtest
    holdout_n = min(7, max(2, n_days // 4))
    train_s = series.iloc[:-holdout_n]
    val_s = series.iloc[-holdout_n:]
    val_dates = [ts.date() for ts in val_s.index]
    baseline_val_preds = np.asarray(_dow_ewma_baseline(train_s, val_dates), dtype=float)
    baseline_metrics = _compute_metrics(val_s.to_numpy(dtype=float), baseline_val_preds)

    if n_days < min_days_for_ml:
        future_preds = _dow_ewma_baseline(series, future_dates)
        return DishForecastOutput(
            dish_name=dish_name,
            predictions=list(zip(future_dates, future_preds)),
            model_name="DowExponentialSmoothing",
            model_version="v1",
            data_basis="HISTORICAL_BASELINE",
            metrics=[
                {
                    "model_name": "DowExponentialSmoothing",
                    "model_version": "v1",
                    "sample_size": n_days,
                    "is_selected": True,
                    **baseline_metrics,
                }
            ],
        )

    # Case 3: Sufficient history (>= min_days_for_ml) -> Evaluate Baseline vs Scikit-learn ML models
    values = series.to_list()
    dates_list = [ts.date() for ts in series.index]
    X_rows: list[list[float]] = []
    y_rows: list[float] = []
    start_idx = 7
    for idx in range(start_idx, n_days):
        X_rows.append(_build_feature_row(dates_list[idx], values[:idx], holiday_dates))
        y_rows.append(values[idx])

    X_arr = np.asarray(X_rows, dtype=float)
    y_arr = np.asarray(y_rows, dtype=float)
    split_idx = max(7, len(X_arr) - holdout_n)
    X_train, y_train = X_arr[:split_idx], y_arr[:split_idx]
    X_val, y_val = X_arr[split_idx:], y_arr[split_idx:]

    candidates: dict[str, Any] = {
        "RidgeRegression": Ridge(alpha=1.0),
        "RandomForestRegressor": RandomForestRegressor(n_estimators=50, max_depth=6, random_state=42),
        "GradientBoostingRegressor": GradientBoostingRegressor(n_estimators=50, max_depth=3, random_state=42),
    }

    evaluated_metrics: list[dict[str, Any]] = [
        {
            "model_name": "DowExponentialSmoothing",
            "model_version": "v1",
            "sample_size": n_days,
            "is_selected": False,
            **baseline_metrics,
            "_rmse": baseline_metrics["rmse"],
        }
    ]
    best_name = "DowExponentialSmoothing"
    best_rmse = baseline_metrics["rmse"]
    best_estimator: Any = None

    if len(X_val) > 0 and len(X_train) >= 7:
        for name, est in candidates.items():
            est.fit(X_train, y_train)
            preds = np.clip(est.predict(X_val), 0.0, None)
            m = _compute_metrics(y_val, preds)
            evaluated_metrics.append(
                {
                    "model_name": name,
                    "model_version": "v1",
                    "sample_size": n_days,
                    "is_selected": False,
                    **m,
                    "_rmse": m["rmse"],
                }
            )
            if math.isfinite(m["rmse"]) and m["rmse"] < best_rmse:
                best_rmse = m["rmse"]
                best_name = name
                best_estimator = est

    for em in evaluated_metrics:
        if em["model_name"] == best_name:
            em["is_selected"] = True
        em.pop("_rmse", None)

    if best_estimator is None:
        future_preds = _dow_ewma_baseline(series, future_dates)
        basis = "HISTORICAL_BASELINE"
    else:
        best_estimator.fit(X_arr, y_arr)
        rolling_hist = list(values)
        future_preds = []
        for d in future_dates:
            feat = np.asarray([_build_feature_row(d, rolling_hist, holiday_dates)], dtype=float)
            pred = max(0.0, round(float(best_estimator.predict(feat)[0]), 4))
            future_preds.append(pred)
            rolling_hist.append(pred)
        basis = "HISTORICAL_ML"

    return DishForecastOutput(
        dish_name=dish_name,
        predictions=list(zip(future_dates, future_preds)),
        model_name=best_name,
        model_version="v1",
        data_basis=basis,
        metrics=evaluated_metrics,
    )
