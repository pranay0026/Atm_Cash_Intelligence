
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error
)

from xgboost import XGBRegressor
from lightgbm import LGBMRegressor

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data" / "processed"
REPORT_DIR = BASE_DIR / "reports"
MODEL_DIR = BASE_DIR / "models"

REPORT_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)

TARGET = "Total amount Withdrawn"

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

train = pd.read_csv(
    DATA_DIR / "train_features.csv",
    parse_dates=["date"]
)

val = pd.read_csv(
    DATA_DIR / "validation_features.csv",
    parse_dates=["date"]
)

train = train.sort_values("date")
val = val.sort_values("date")

assert train[TARGET].notna().all()
assert val[TARGET].notna().all()
assert train["date"].max() < val["date"].min()
assert len(train) == 1262
assert len(val) == 274

X_train = train[FEATURES]
y_train = train[TARGET]

X_val = val[FEATURES]
y_val = val[TARGET]

models = {
    "Tuned XGBoost": XGBRegressor(
        n_estimators=300,
        learning_rate=0.03,
        max_depth=3,
        min_child_weight=5,
        subsample=0.8,
        colsample_bytree=0.9,
        reg_lambda=5.0,
        objective="reg:squarederror",
        tree_method="hist",
        random_state=42,
        n_jobs=-1
    ),

    "Tuned LightGBM": LGBMRegressor(
        n_estimators=300,
        learning_rate=0.03,
        num_leaves=7,
        max_depth=6,
        min_child_samples=10,
        subsample=0.8,
        colsample_bytree=0.9,
        reg_lambda=1.0,
        random_state=42,
        verbosity=-1,
        n_jobs=-1
    )
}

results = []

print("\n========== TUNED MODEL VALIDATION ==========")
print("Training samples:", len(train))
print("Validation samples:", len(val))

for name, estimator in models.items():

    model = Pipeline([
        ("imputer", SimpleImputer(
            strategy="median",
            keep_empty_features=True
        )),
        ("regressor", estimator)
    ])

    model.fit(X_train, y_train)

    predictions = np.maximum(
        model.predict(X_val), 0
    )

    actual = y_val.to_numpy()

    mae = mean_absolute_error(actual, predictions)

    rmse = np.sqrt(
        mean_squared_error(actual, predictions)
    )

    wape = (
        np.abs(actual - predictions).sum()
        / np.abs(actual).sum() * 100
    )

    results.append({
        "model": name,
        "mae": mae,
        "rmse": rmse,
        "wape_percent": wape
    })

    print(f"\n{name}")
    print(f"MAE: Rs. {mae:,.2f}")
    print(f"RMSE: Rs. {rmse:,.2f}")
    print(f"WAPE: {wape:.2f}%")

    filename = (
        "tuned_xgboost.joblib"
        if name == "Tuned XGBoost"
        else "tuned_lightgbm.joblib"
    )

    joblib.dump(model, MODEL_DIR / filename)

    prediction_file = (
        "tuned_xgboost_validation_predictions.csv"
        if name == "Tuned XGBoost"
        else "tuned_lightgbm_validation_predictions.csv"
    )

    pd.DataFrame({
        "date": val["date"].to_numpy(),
        "actual": actual,
        "predicted": predictions,
        "absolute_error": np.abs(actual - predictions)
    }).to_csv(
        REPORT_DIR / prediction_file,
        index=False
    )

results_df = pd.DataFrame(results)
results_df = results_df.sort_values("mae")

results_df.to_csv(
    REPORT_DIR / "tuned_validation_results.csv",
    index=False
)

print("\n========== FINAL VALIDATION COMPARISON ==========")
print(results_df.round(2).to_string(index=False))

print("\nOriginal model reference:")
print("Original XGBoost MAE: Rs. 131,719.19")
print("Original LightGBM MAE: Rs. 132,496.87")

print("\nModels and reports saved successfully.")
