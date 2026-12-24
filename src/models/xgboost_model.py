
from pathlib import Path
import numpy as np
import pandas as pd
import joblib

from xgboost import XGBRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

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

model = XGBRegressor(
    n_estimators=1000,
    learning_rate=0.03,
    max_depth=4,
    min_child_weight=5,
    subsample=0.8,
    colsample_bytree=0.9,
    reg_lambda=5.0,
    objective="reg:squarederror",
    eval_metric="mae",
    early_stopping_rounds=40,
    tree_method="hist",
    random_state=42,
    n_jobs=-1
)

print("\n========== XGBOOST TRAINING ==========")
print("Training samples:", len(X_train))
print("Validation samples:", len(X_val))

model.fit(
    X_train,
    y_train,
    eval_set=[(X_val, y_val)],
    verbose=False
)

predictions = model.predict(X_val)
predictions = np.maximum(predictions, 0)

actual = y_val.to_numpy()

mae = mean_absolute_error(actual, predictions)
rmse = np.sqrt(mean_squared_error(actual, predictions))
wape = (
    np.abs(actual - predictions).sum()
    / np.abs(actual).sum() * 100
)

print("\n========== VALIDATION RESULTS ==========")
print("Best iteration:", model.best_iteration)
print(f"MAE: Rs. {mae:,.2f}")
print(f"RMSE: Rs. {rmse:,.2f}")
print(f"WAPE: {wape:.2f}%")

lightgbm_mae = 132496.87

improvement = (
    (lightgbm_mae - mae) / lightgbm_mae * 100
)

print("\n========== LIGHTGBM COMPARISON ==========")
print(f"LightGBM MAE: Rs. {lightgbm_mae:,.2f}")
print(f"XGBoost MAE: Rs. {mae:,.2f}")
print(f"Improvement: {improvement:.2f}%")

importance = pd.DataFrame({
    "feature": FEATURES,
    "importance": model.feature_importances_
}).sort_values("importance", ascending=False)

print("\n========== FEATURE IMPORTANCE ==========")
print(importance.to_string(index=False))

joblib.dump(model, MODEL_DIR / "xgboost.joblib")

importance.to_csv(
    REPORT_DIR / "xgboost_feature_importance.csv",
    index=False
)

pd.DataFrame({
    "date": val["date"],
    "actual": actual,
    "predicted": predictions
}).to_csv(
    REPORT_DIR / "xgboost_validation_predictions.csv",
    index=False
)

print("\nModel and reports saved successfully.")
