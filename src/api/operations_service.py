
from datetime import date, timedelta
import json
from pathlib import Path
from typing import List, Optional

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

from src.replenishment.replenishment_engine import intelligent_replenishment

from .prediction_service import predict_demand
from .schemas import PredictionRequest

BASE_DIR = Path(__file__).resolve().parents[2]
SAMPLE_DATA_PATH = BASE_DIR / "frontend" / "static" / "sample_data.json"


class DailyWithdrawalEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    date: date
    amount: Optional[float] = Field(default=None, ge=0)


class DailyForecastRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    forecast_date: date
    current_cash: float = Field(ge=0)
    safety_reserve: float = Field(default=200000, ge=0)
    cash_capacity: float = Field(default=2000000, gt=0)
    coverage_days: float = Field(default=2, gt=0, le=30)
    daily_history: List[DailyWithdrawalEntry] = Field(default_factory=list)


class DailyForecastResponse(BaseModel):
    forecast_date: str
    weekday_name: str
    is_weekend: bool
    predicted_withdrawal: float
    current_cash: float
    required_cash: float
    recommended_refill: float
    needs_refill: bool
    projected_closing_cash: float
    projected_cash_after_refill: float
    days_of_cash_remaining: Optional[float]
    history_days_used: int
    recent_7_day_average: Optional[float]
    recent_30_day_average: Optional[float]
    data_quality: str
    data_quality_message: str
    currency: str = "INR"
    model_name: str = "XGBoost"


def _compute_rolling_stats(values: List[Optional[float]], min_periods: int):
    series = pd.Series(values, dtype="float64")
    count = int(series.notna().sum())
    mean_val = float(series.mean()) if count >= min_periods else None
    std_val = float(series.std(ddof=1)) if count >= min_periods else None
    return count, mean_val, std_val


def build_prediction_request(
    forecast_date: date,
    daily_history: List[DailyWithdrawalEntry]
):
    """
    Convert plain-English daily withdrawal history into the exact
    15-feature PredictionRequest expected by the unchanged ML model.
    Only entries strictly before forecast_date are used.
    """
    history_map = {}
    for entry in daily_history:
        if entry.date in history_map:
            raise ValueError(
                f"Duplicate withdrawal entry found for {entry.date.isoformat()}"
            )
        if entry.date < forecast_date:
            history_map[entry.date] = entry.amount

    day_of_week = forecast_date.weekday()
    day_of_month = forecast_date.day
    month = forecast_date.month
    is_weekend = 1 if day_of_week in (5, 6) else 0

    def past_value(days_ago: int) -> Optional[float]:
        return history_map.get(forecast_date - timedelta(days=days_ago))

    lag_1 = past_value(1)
    lag_7 = past_value(7)
    lag_14 = past_value(14)

    window_7 = [past_value(d) for d in range(1, 8)]
    window_30 = [past_value(d) for d in range(1, 31)]

    count_7, mean_7, std_7 = _compute_rolling_stats(window_7, min_periods=5)
    count_30, mean_30, _ = _compute_rolling_stats(window_30, min_periods=20)

    prediction_request = PredictionRequest(
        day_of_week=day_of_week,
        day_of_month=day_of_month,
        month=month,
        is_weekend=is_weekend,
        lag_1=lag_1,
        lag_7=lag_7,
        lag_14=lag_14,
        lag_1_missing=1 if lag_1 is None else 0,
        lag_7_missing=1 if lag_7 is None else 0,
        lag_14_missing=1 if lag_14 is None else 0,
        rolling_mean_7=mean_7,
        rolling_mean_30=mean_30,
        rolling_std_7=std_7,
        rolling_count_7=count_7,
        rolling_count_30=count_30,
    )

    if count_30 >= 20 and count_7 >= 5 and lag_1 is not None:
        quality = "full"
        quality_message = (
            f"Full accuracy mode — using {count_30} recorded days from the past month."
        )
    elif count_7 >= 5:
        quality = "partial"
        quality_message = (
            f"Good accuracy — {count_30} of 30 recent days recorded. "
            "Keep logging daily withdrawals to reach full accuracy."
        )
    elif count_30 > 0:
        quality = "limited"
        quality_message = (
            f"Building profile — {count_30} recent day(s) recorded. "
            "Accuracy improves once at least 5 of the last 7 days are logged."
        )
    else:
        quality = "starter"
        quality_message = (
            "Starter estimate — no recent withdrawal history logged for this ATM yet. "
            "Start recording daily totals for tailored forecasts."
        )

    # Compute display averages safely even when below model min_periods
    display_mean_7 = (
        round(float(pd.Series(window_7, dtype="float64").mean()), 2)
        if count_7 > 0
        else None
    )
    display_mean_30 = (
        round(float(pd.Series(window_30, dtype="float64").mean()), 2)
        if count_30 > 0
        else None
    )

    meta = {
        "weekday_name": forecast_date.strftime("%A"),
        "is_weekend": bool(is_weekend),
        "history_days_used": count_30,
        "recent_7_day_average": display_mean_7,
        "recent_30_day_average": display_mean_30,
        "data_quality": quality,
        "data_quality_message": quality_message,
    }

    return prediction_request, meta


def generate_daily_plan(model, payload: DailyForecastRequest) -> DailyForecastResponse:
    if payload.current_cash > payload.cash_capacity:
        raise ValueError("Current cash cannot exceed the ATM cash capacity.")

    prediction_request, meta = build_prediction_request(
        forecast_date=payload.forecast_date,
        daily_history=payload.daily_history,
    )

    predicted = predict_demand(model, prediction_request)

    decision = intelligent_replenishment(
        current_cash=payload.current_cash,
        predicted_demand=predicted,
        safety_stock=payload.safety_reserve,
        atm_capacity=payload.cash_capacity,
        coverage_days=payload.coverage_days,
    )

    recommended_refill = round(float(decision["replenishment"]), 2)
    cash_after_refill = round(payload.current_cash + recommended_refill, 2)
    projected_closing = round(max(0.0, cash_after_refill - predicted), 2)
    days_remaining = (
        round(payload.current_cash / predicted, 1)
        if predicted > 0
        else None
    )

    return DailyForecastResponse(
        forecast_date=payload.forecast_date.isoformat(),
        weekday_name=meta["weekday_name"],
        is_weekend=meta["is_weekend"],
        predicted_withdrawal=predicted,
        current_cash=round(payload.current_cash, 2),
        required_cash=round(float(decision["required_cash"]), 2),
        recommended_refill=recommended_refill,
        needs_refill=bool(decision["needs_replenishment"]),
        projected_closing_cash=projected_closing,
        projected_cash_after_refill=cash_after_refill,
        days_of_cash_remaining=days_remaining,
        history_days_used=meta["history_days_used"],
        recent_7_day_average=meta["recent_7_day_average"],
        recent_30_day_average=meta["recent_30_day_average"],
        data_quality=meta["data_quality"],
        data_quality_message=meta["data_quality_message"],
    )


def load_sample_atm() -> dict:
    if not SAMPLE_DATA_PATH.is_file():
        raise FileNotFoundError("Sample ATM data file not found.")
    with open(SAMPLE_DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def get_model_insights() -> dict:
    """
    Verified evaluation metrics from the project's completed holdout test
    and replenishment simulation reports.
    """
    return {
        "dataset": {
            "primary_atm": "Mount Road ATM",
            "date_range": "2011-01-01 to 2017-09-29",
            "calendar_days": 2464,
            "observed_days": 2256,
            "missing_days": 208,
            "modeling_period": "2011-01-01 to 2015-12-31",
            "drift_period": "2016-01-01 to 2017-09-29",
            "splits": [
                {"name": "Training", "period": "2011-01-01 to 2014-07-01", "observed_days": 1262},
                {"name": "Validation", "period": "2014-07-02 to 2015-04-01", "observed_days": 274},
                {"name": "Holdout Test", "period": "2015-04-02 to 2015-12-05", "observed_days": 245},
            ],
        },
        "final_model": {
            "name": "Tuned XGBoost",
            "test_days": 245,
            "average_error_inr": 156948.77,
            "rmse_inr": 207025.48,
            "wape_percent": 26.17,
            "baseline_average_error_inr": 178310.99,
            "improvement_over_baseline_percent": 11.98,
        },
        "model_comparison_validation": [
            {"model": "Tuned XGBoost", "mae_inr": 129653.93, "rmse_inr": 166092.65, "wape_percent": 19.12},
            {"model": "Tuned LightGBM", "mae_inr": 130721.61, "rmse_inr": 166300.96, "wape_percent": 19.28},
            {"model": "7-Day Average Baseline", "mae_inr": 174584.10, "rmse_inr": 216528.19, "wape_percent": 25.74},
            {"model": "Previous Day Baseline", "mae_inr": 204937.23, "rmse_inr": 258725.71, "wape_percent": 30.22},
            {"model": "Same Day Last Week", "mae_inr": 225425.55, "rmse_inr": 275464.82, "wape_percent": 33.24},
        ],
        "policy_comparison": [
            {
                "policy": "Smart Coverage Plan",
                "key": "intelligent",
                "refill_trips": 164,
                "stockout_days": 0,
                "unmet_demand_inr": 0.0,
                "delivery_cost_inr": 164000,
                "holding_cost_inr": 49250.63,
                "shortage_cost_inr": 0.0,
                "total_cost_inr": 213250.63,
            },
            {
                "policy": "Fixed Threshold Rule",
                "key": "fixed",
                "refill_trips": 81,
                "stockout_days": 17,
                "unmet_demand_inr": 3019800.0,
                "delivery_cost_inr": 81000,
                "holding_cost_inr": 34051.76,
                "shortage_cost_inr": 301980.0,
                "total_cost_inr": 417031.76,
            },
            {
                "policy": "Single-Day Forecast Rule",
                "key": "forecast",
                "refill_trips": 240,
                "stockout_days": 28,
                "unmet_demand_inr": 2620148.71,
                "delivery_cost_inr": 240000,
                "holding_cost_inr": 9363.92,
                "shortage_cost_inr": 262014.87,
                "total_cost_inr": 511378.79,
            },
        ],
        "top_drivers": [
            {"label": "Day of the Month (salary & bill cycles)", "share_percent": 21.8},
            {"label": "Day of the Week", "share_percent": 19.1},
            {"label": "Weekend vs. Weekday", "share_percent": 12.3},
            {"label": "Previous Day Withdrawal", "share_percent": 7.4},
            {"label": "Recent 7-Day Trend", "share_percent": 6.6},
            {"label": "Recent 30-Day Average", "share_percent": 6.4},
        ],
        "currency": "INR",
    }
