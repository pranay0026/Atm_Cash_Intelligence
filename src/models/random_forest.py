
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error
import joblib

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data" / "processed"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports"

MODEL_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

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

train = pd.read_csv(DATA_DIR / "train_features.csv")
val = pd.read_csv(DATA_DIR / "validation_features.csv")

X_train = train[FEATURES]
y_train = train[TARGET]

X_val = val[FEATURES]
y_val = val[TARGET]

model = Pipeline([
    ("imputer", SimpleImputer(strategy="median")),
    ("regressor", RandomForestRegressor(
        n_estimators=300,
        max_depth=12,
        min_samples_leaf=3,
        random_state=42,
        n_jobs=-1
    ))
])

print("\n========== RANDOM FOREST TRAINING ==========")
print("Training samples:", len(X_train))
print("Validation samples:", len(X_val))

model.fit(X_train, y_train)

predictions = model.predict(X_val)
predictions = np.maximum(predictions, 0)

mae = mean_absolute_error(y_val, predictions)
rmse = np.sqrt(mean_squared_error(y_val, predictions))
wape = (
    np.abs(y_val.to_numpy() - predictions).sum()
    / np.abs(y_val.to_numpy()).sum() * 100
)

print("\n========== VALIDATION RESULTS ==========")
print(f"MAE: Rs. {mae:,.2f}")
print(f"RMSE: Rs. {rmse:,.2f}")
print(f"WAPE: {wape:.2f}%")

baseline_mae = 174584.10

improvement = (
    (baseline_mae - mae) / baseline_mae * 100
)

print("\n========== BASELINE COMPARISON ==========")
print(f"7-Day Moving Average MAE: Rs. {baseline_mae:,.2f}")
print(f"Random Forest MAE: Rs. {mae:,.2f}")
print(f"MAE improvement: {improvement:.2f}%")

# Feature importance
importance = pd.DataFrame({
    "feature": FEATURES,
    "importance": model.named_steps[
        "regressor"
    ].feature_importances_
}).sort_values("importance", ascending=False)

print("\n========== FEATURE IMPORTANCE ==========")
print(importance.to_string(index=False))

# Save experiment artifacts
joblib.dump(model, MODEL_DIR / "random_forest.joblib")

importance.to_csv(
    REPORT_DIR / "rf_feature_importance.csv",
    index=False
)

pd.DataFrame({
    "date": val["date"],
    "actual": y_val,
    "predicted": predictions
}).to_csv(
    REPORT_DIR / "rf_validation_predictions.csv",
    index=False
)

print("\nModel and reports saved successfully.")
