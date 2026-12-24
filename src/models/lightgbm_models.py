
from pathlib import Path
import numpy as np
import pandas as pd
import lightgbm as lgb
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

model = lgb.LGBMRegressor(
    n_estimators=500,
    learning_rate=0.03,
    num_leaves=15,
    max_depth=6,
    min_child_samples=20,
    subsample=0.8,
    colsample_bytree=0.9,
    reg_lambda=1.0,
    random_state=42,
    verbosity=-1,
    n_jobs=-1
)

print("\n========== LIGHTGBM TRAINING ==========")
print("Training samples:", len(X_train))
print("Validation samples:", len(X_val))

model.fit(
    X_train,
    y_train,
    eval_X=X_val,
eval_y=y_val,
    eval_metric="l1",
    callbacks=[
        lgb.early_stopping(40, verbose=False)
    ]
)

predictions = np.maximum(model.predict(X_val), 0)

mae = mean_absolute_error(y_val, predictions)
rmse = np.sqrt(mean_squared_error(y_val, predictions))

wape = (
    np.abs(y_val.to_numpy() - predictions).sum()
    / np.abs(y_val.to_numpy()).sum() * 100
)

print("\n========== VALIDATION RESULTS ==========")
print(f"Best iteration: {model.best_iteration_}")
print(f"MAE: Rs. {mae:,.2f}")
print(f"RMSE: Rs. {rmse:,.2f}")
print(f"WAPE: {wape:.2f}%")

rf_mae = 135521.45
improvement = (rf_mae - mae) / rf_mae * 100

print("\n========== RANDOM FOREST COMPARISON ==========")
print(f"Random Forest MAE: Rs. {rf_mae:,.2f}")
print(f"LightGBM MAE: Rs. {mae:,.2f}")
print(f"Improvement: {improvement:.2f}%")

importance = pd.DataFrame({
    "feature": FEATURES,
    "importance": model.feature_importances_
}).sort_values("importance", ascending=False)

print("\n========== FEATURE IMPORTANCE ==========")
print(importance.to_string(index=False))

joblib.dump(model, MODEL_DIR / "lightgbm.joblib")

importance.to_csv(
    REPORT_DIR / "lightgbm_feature_importance.csv",
    index=False
)

pd.DataFrame({
    "date": val["date"],
    "actual": y_val,
    "predicted": predictions
}).to_csv(
    REPORT_DIR / "lightgbm_validation_predictions.csv",
    index=False
)

print("\nModel and reports saved successfully.")
