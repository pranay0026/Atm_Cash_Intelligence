
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from src.api.main import app
from src.api.prediction_service import FEATURES


BASE_DIR = Path(__file__).resolve().parents[1]


def sample_payload():
    path = (
        BASE_DIR / "data" / "processed" / "test_features.csv"
    )

    df = pd.read_csv(path)
    row = df.iloc[0][FEATURES]

    return {
        key: None if pd.isna(value)
        else value.item() if hasattr(value, "item")
        else value
        for key, value in row.items()
    }


def test_health():
    with TestClient(app) as client:
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json()["model_loaded"] is True


def test_prediction():
    with TestClient(app) as client:
        response = client.post(
            "/predict",
            json=sample_payload()
        )

        assert response.status_code == 200

        data = response.json()
        assert data["predicted_withdrawal"] >= 0
        assert data["currency"] == "INR"


def test_invalid_month():
    payload = sample_payload()
    payload["month"] = 15

    with TestClient(app) as client:
        response = client.post(
            "/predict",
            json=payload
        )

        assert response.status_code == 422


def test_replenishment():
    payload = sample_payload()
    payload.update({
        "current_cash": 400000,
        "safety_stock": 200000,
        "atm_capacity": 2000000,
        "coverage_days": 2
    })

    with TestClient(app) as client:
        response = client.post(
            "/recommend-replenishment",
            json=payload
        )

        assert response.status_code == 200

        data = response.json()

        assert data["recommended_replenishment"] >= 0
        assert (
            data["current_cash"]
            + data["recommended_replenishment"]
            <= payload["atm_capacity"] + 0.01
        )
