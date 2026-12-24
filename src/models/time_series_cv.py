
from pathlib import Path
import numpy as np
import pandas as pd

from sklearn.metrics import mean_absolute_error
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

from xgboost import XGBRegressor
from lightgbm import LGBMRegressor

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = (
    BASE_DIR / "data" / "processed" / "train_features.csv"
)

REPORT_DIR = BASE_DIR / "reports"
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

df = pd.read_csv(DATA_PATH, parse_dates=["date"])
df = df.sort_values("date").reset_index(drop=True)

FOLDS = [
    ("Fold 1", "2012-09-30", "2012-10-01", "2012-12-31"),
    ("Fold 2", "2013-03-31", "2013-04-01", "2013-06-30"),
    ("Fold 3", "2013-12-31", "2014-01-01", "2014-03-31")
]

def make_models():
    return {
        "XGBoost": XGBRegressor(
            n_estimators=400,
            learning_rate=0.03,
            max_depth=4,
            min_child_weight=5,
            subsample=0.8,
            colsample_bytree=0.9,
            reg_lambda=5.0,
            objective="reg:squarederror",
            tree_method="hist",
            random_state=42,
            n_jobs=-1
        ),

        "LightGBM": LGBMRegressor(
            n_estimators=400,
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
    }

results = []

print("\n========== TIME-SERIES CROSS-VALIDATION ==========")

for fold_name, train_end, val_start, val_end in FOLDS:

    train = df[df["date"] <= train_end].copy()

    val = df[
        (df["date"] >= val_start) &
        (df["date"] <= val_end)
    ].copy()

    assert len(train) > 0
    assert len(val) > 0
    assert train["date"].max() < val["date"].min()

    print(f"\n========== {fold_name.upper()} ==========")
    print("Training samples:", len(train))
    print("Validation samples:", len(val))
    print(
        "Validation dates:",
        val["date"].min().date(),
        "to",
        val["date"].max().date()
    )

    X_train = train[FEATURES]
    y_train = train[TARGET]

    X_val = val[FEATURES]
    y_val = val[TARGET]

    for name, estimator in make_models().items():

        # Fit imputation on training data only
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

        wape = (
            np.abs(actual - predictions).sum()
            / np.abs(actual).sum() * 100
        )

        results.append({
            "fold": fold_name,
            "model": name,
            "train_samples": len(train),
            "validation_samples": len(val),
            "mae": mae,
            "wape_percent": wape
        })

        print(
            f"{name}: "
            f"MAE = Rs. {mae:,.2f}, "
            f"WAPE = {wape:.2f}%"
        )

results_df = pd.DataFrame(results)

print("\n========== CROSS-VALIDATION SUMMARY ==========")

summary = results_df.groupby("model").agg(
    mean_mae=("mae", "mean"),
    std_mae=("mae", "std"),
    mean_wape=("wape_percent", "mean")
).sort_values("mean_mae")

print(summary.round(2).to_string())

results_df.to_csv(
    REPORT_DIR / "time_series_cv_results.csv",
    index=False
)

summary.to_csv(
    REPORT_DIR / "time_series_cv_summary.csv"
)

print("\nCross-validation reports saved successfully.")
