
from pathlib import Path
from itertools import product

import numpy as np
import pandas as pd

from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline

from xgboost import XGBRegressor

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_PATH = BASE_DIR / "data" / "processed" / "train_features.csv"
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
    ("2012-09-30", "2012-10-01", "2012-12-31"),
    ("2013-03-31", "2013-04-01", "2013-06-30"),
    ("2013-12-31", "2014-01-01", "2014-03-31")
]

# Small search space to control training time
PARAM_GRID = {
    "max_depth": [3, 4, 5],
    "min_child_weight": [3, 5],
    "learning_rate": [0.03, 0.05],
    "n_estimators": [300, 500]
}

combinations = list(product(
    PARAM_GRID["max_depth"],
    PARAM_GRID["min_child_weight"],
    PARAM_GRID["learning_rate"],
    PARAM_GRID["n_estimators"]
))

print("\n========== XGBOOST HYPERPARAMETER TUNING ==========")
print("Configurations:", len(combinations))
print("CV folds:", len(FOLDS))
print("Total model fits:", len(combinations) * len(FOLDS))

results = []

for index, (depth, child, lr, trees) in enumerate(
    combinations, start=1
):
    fold_maes = []

    for train_end, val_start, val_end in FOLDS:
        train = df[df["date"] <= train_end]
        val = df[
            (df["date"] >= val_start) &
            (df["date"] <= val_end)
        ]

        model = Pipeline([
            ("imputer", SimpleImputer(
                strategy="median",
                keep_empty_features=True
            )),
            ("regressor", XGBRegressor(
                n_estimators=trees,
                learning_rate=lr,
                max_depth=depth,
                min_child_weight=child,
                subsample=0.8,
                colsample_bytree=0.9,
                reg_lambda=5.0,
                objective="reg:squarederror",
                tree_method="hist",
                random_state=42,
                n_jobs=-1
            ))
        ])

        model.fit(train[FEATURES], train[TARGET])

        predictions = np.maximum(
            model.predict(val[FEATURES]), 0
        )

        mae = mean_absolute_error(
            val[TARGET], predictions
        )

        fold_maes.append(mae)

    results.append({
        "max_depth": depth,
        "min_child_weight": child,
        "learning_rate": lr,
        "n_estimators": trees,
        "mean_mae": np.mean(fold_maes),
        "std_mae": np.std(fold_maes, ddof=1),
        "fold_1_mae": fold_maes[0],
        "fold_2_mae": fold_maes[1],
        "fold_3_mae": fold_maes[2]
    })

    print(
        f"[{index}/{len(combinations)}] "
        f"depth={depth}, child={child}, "
        f"lr={lr}, trees={trees} "
        f"=> MAE: Rs. {np.mean(fold_maes):,.2f}"
    )

results_df = pd.DataFrame(results)
results_df = results_df.sort_values(
    "mean_mae"
).reset_index(drop=True)

output = REPORT_DIR / "xgboost_tuning_results.csv"
results_df.to_csv(output, index=False)

print("\n========== TOP 5 CONFIGURATIONS ==========")
print(results_df.head(5).round(2).to_string(index=False))

print("\n========== BEST PARAMETERS ==========")
best = results_df.iloc[0]

for parameter in PARAM_GRID:
    print(f"{parameter}: {best[parameter]}")

print(f"Mean CV MAE: Rs. {best['mean_mae']:,.2f}")
print(f"CV MAE std: Rs. {best['std_mae']:,.2f}")

print("\nResults saved to:", output)
