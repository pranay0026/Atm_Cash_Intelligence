
from pathlib import Path
from datetime import timedelta

import pandas as pd
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.operations_service import DailyWithdrawalEntry, build_prediction_request
from src.api.prediction_service import FEATURES

BASE_DIR = Path(__file__).resolve().parents[1]


def test_frontend_and_static_served():
    with TestClient(app) as client:
        r = client.get("/")
        assert r.status_code == 200
        assert "ATM Cash Intel" in r.text

        r_dash = client.get("/dashboard")
        assert r_dash.status_code == 200

        r_css = client.get("/static/styles.css")
        assert r_css.status_code == 200

        r_js = client.get("/static/app.js")
        assert r_js.status_code == 200


def test_feature_computation_matches_training_pipeline():
    daily_df = pd.read_csv(
        BASE_DIR / "data" / "processed" / "mount_road_daily.csv",
        parse_dates=["date"],
    )
    test_feat = pd.read_csv(
        BASE_DIR / "data" / "processed" / "test_features.csv",
        parse_dates=["date"],
    )

    row = test_feat.iloc[50]
    forecast_date = row["date"].date()
    start_date = forecast_date - timedelta(days=35)

    sub = daily_df[
        (daily_df["date"].dt.date >= start_date)
        & (daily_df["date"].dt.date < forecast_date)
    ]
    history = [
        DailyWithdrawalEntry(
            date=d.date(),
            amount=None if pd.isna(a) else float(a),
        )
        for d, a in zip(sub["date"], sub["Total amount Withdrawn"])
    ]

    req, meta = build_prediction_request(forecast_date, history)
    computed = req.model_dump()

    for col in FEATURES:
        expected = row[col]
        actual = computed[col]
        if pd.isna(expected):
            assert actual is None, f"Expected None for {col}, got {actual}"
        else:
            assert abs(float(expected) - float(actual)) < 1e-6, (
                f"Mismatch on {col}: expected {expected}, got {actual}"
            )

    assert meta["data_quality"] == "full"


def test_daily_plan_with_sample_atm():
    with TestClient(app) as client:
        sample = client.get("/api/sample-atm").json()
        resp = client.post(
            "/api/daily-plan",
            json={
                "forecast_date": sample["default_forecast_date"],
                "current_cash": sample["current_cash"],
                "safety_reserve": sample["safety_reserve"],
                "cash_capacity": sample["cash_capacity"],
                "coverage_days": sample["coverage_days"],
                "daily_history": sample["daily_history"],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["predicted_withdrawal"] > 0
        assert data["data_quality"] == "full"
        assert data["projected_cash_after_refill"] <= sample["cash_capacity"] + 0.01


def test_daily_plan_starter_atm_empty_history():
    with TestClient(app) as client:
        resp = client.post(
            "/api/daily-plan",
            json={
                "forecast_date": "2026-12-25",
                "current_cash": 400000,
                "safety_reserve": 200000,
                "cash_capacity": 2000000,
                "coverage_days": 2,
                "daily_history": [],
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["predicted_withdrawal"] >= 0
        assert data["data_quality"] == "starter"
        assert "lag" not in data["data_quality_message"].lower()


def test_daily_plan_rejects_excess_cash_and_duplicates():
    with TestClient(app) as client:
        r_over = client.post(
            "/api/daily-plan",
            json={
                "forecast_date": "2026-12-25",
                "current_cash": 2500000,
                "safety_reserve": 200000,
                "cash_capacity": 2000000,
                "coverage_days": 2,
                "daily_history": [],
            },
        )
        assert r_over.status_code == 422

        r_dup = client.post(
            "/api/daily-plan",
            json={
                "forecast_date": "2026-12-25",
                "current_cash": 500000,
                "daily_history": [
                    {"date": "2026-12-24", "amount": 500000},
                    {"date": "2026-12-24", "amount": 600000},
                ],
            },
        )
        assert r_dup.status_code == 422


def test_insights_endpoint():
    with TestClient(app) as client:
        resp = client.get("/api/insights")
        assert resp.status_code == 200
        data = resp.json()
        assert data["final_model"]["test_days"] == 245
        assert len(data["policy_comparison"]) == 3
