
import math
import pandas as pd

from .schemas import PredictionRequest


FEATURES = [
    "day_of_week",
    "day_of_month",
    "month",
    "is_weekend",
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_1_missing",
    "lag_7_missing",
    "lag_14_missing",
    "rolling_mean_7",
    "rolling_mean_30",
    "rolling_std_7",
    "rolling_count_7",
    "rolling_count_30"
]


def prepare_features(request: PredictionRequest):
    data = request.model_dump(include=set(FEATURES))

    for lag in [1, 7, 14]:
        value = data[f"lag_{lag}"]
        missing = data[f"lag_{lag}_missing"]

        if (value is None) != (missing == 1):
            raise ValueError(
                f"lag_{lag} and lag_{lag}_missing disagree"
            )

    frame = pd.DataFrame([data], columns=FEATURES)

    return frame


def predict_demand(model, request: PredictionRequest):
    features = prepare_features(request)

    prediction = float(model.predict(features)[0])

    if not math.isfinite(prediction):
        raise ValueError("Model returned an invalid prediction")

    # ATM withdrawal demand cannot be negative.
    return round(max(0.0, prediction), 2)
