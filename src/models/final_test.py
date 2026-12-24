
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor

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

validation = pd.read_csv(
    DATA_DIR / "validation_features.csv",
    parse_dates=["date"]
)

test = pd.read_csv(
    DATA_DIR / "test_features.csv",
    parse_dates=["date"]
)

development = pd.concat(
    [train, validation],
    ignore_index=True
).sort_values("date")

test = test.sort_values("date")

assert development[TARGET].notna().all()
assert test[TARGET].notna().all()
assert development["date"].max() < test["date"].min()
assert development["date"].is_unique
assert test["date"].is_unique
assert len(test) == 245

X_train = development[FEATURES]
y_train = development[TARGET]

X_test = test[FEATURES]
y_test = test[TARGET]

print("\n========== FINAL HOLDOUT TEST ==========")
print("Development samples:", len(development))
print("Test samples:", len(test))
print("Test start:", test["date"].min().date())
print("Test end:", test["date"].max().date())

model = Pipeline([
    ("imputer", SimpleImputer(
        strategy="median",
        keep_empty_features=True
    )),
    ("regressor", XGBRegressor(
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
    ))
])

model.fit(X_train, y_train)

predictions = np.maximum(
    model.predict(X_test), 0
)

actual = y_test.to_numpy()

mae = mean_absolute_error(actual, predictions)
rmse = np.sqrt(mean_squared_error(actual, predictions))
wape = np.abs(actual - predictions).sum() / actual.sum() * 100

print("\n========== XGBOOST TEST METRICS ==========")
print(f"MAE: Rs. {mae:,.2f}")
print(f"RMSE: Rs. {rmse:,.2f}")
print(f"WAPE: {wape:.2f}%")

# Evaluate the historical baseline on exactly the same
# test dates for a fair comparison.
baseline = test["rolling_mean_7"].to_numpy()
valid = ~np.isnan(baseline)

baseline_mae = mean_absolute_error(
    actual[valid], baseline[valid]
)

model_common_mae = mean_absolute_error(
    actual[valid], predictions[valid]
)

improvement = (
    (baseline_mae - model_common_mae)
    / baseline_mae * 100
)

print("\n========== BASELINE COMPARISON ==========")
print("Common evaluated days:", int(valid.sum()))
print(f"7-day baseline MAE: Rs. {baseline_mae:,.2f}")
print(f"XGBoost common-date MAE: Rs. {model_common_mae:,.2f}")
print(f"MAE improvement: {improvement:.2f}%")

predictions_df = pd.DataFrame({
    "date": test["date"].to_numpy(),
    "actual": actual,
    "predicted": predictions,
    "baseline": baseline,
    "absolute_error": np.abs(actual - predictions)
})

predictions_df.to_csv(
    REPORT_DIR / "final_test_predictions.csv",
    index=False
)

metrics_df = pd.DataFrame([{
    "model": "Tuned XGBoost",
    "test_samples": len(test),
    "mae": mae,
    "rmse": rmse,
    "wape_percent": wape,
    "baseline_mae_common_dates": baseline_mae,
    "model_mae_common_dates": model_common_mae,
    "improvement_percent": improvement
}])

metrics_df.to_csv(
    REPORT_DIR / "final_test_metrics.csv",
    index=False
)

joblib.dump(
    model,
    MODEL_DIR / "final_xgboost.joblib"
)

print("\nFinal model and reports saved successfully.")
