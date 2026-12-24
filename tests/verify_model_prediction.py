
from pathlib import Path

import joblib
import pandas as pd

from src.api.prediction_service import (
    FEATURES,
    predict_demand
)
from src.api.schemas import PredictionRequest


ROOT = Path(__file__).resolve().parents[1]

model = joblib.load(
    ROOT / "models" / "final_xgboost.joblib"
)

df = pd.read_csv(
    ROOT / "data" / "processed" / "test_features.csv"
)

row = df.iloc[0][FEATURES]

payload = {
    key: None if pd.isna(value)
    else value.item() if hasattr(value, "item")
    else value
    for key, value in row.items()
}

request = PredictionRequest(**payload)

direct_prediction = float(
    model.predict(pd.DataFrame([payload], columns=FEATURES))[0]
)

api_prediction = predict_demand(model, request)

print("Direct model prediction:", direct_prediction)
print("API prediction:", api_prediction)

assert abs(
    max(0, direct_prediction) - api_prediction
) < 0.02

print("Prediction consistency verified!")
