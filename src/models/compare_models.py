
from pathlib import Path
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]
REPORT_DIR = BASE_DIR / "reports"

files = {
    "Random Forest": "rf_validation_predictions.csv",
    "LightGBM": "lightgbm_validation_predictions.csv",
    "XGBoost": "xgboost_validation_predictions.csv"
}

combined = None

for name, filename in files.items():
    df = pd.read_csv(
        REPORT_DIR / filename,
        parse_dates=["date"]
    )

    df = df[["date", "actual", "predicted"]].copy()
    df = df.rename(columns={"predicted": name})

    if combined is None:
        combined = df
    else:
        combined = combined.merge(
            df[["date", name]],
            on="date",
            how="inner",
            validate="one_to_one"
        )

assert len(combined) == 274, (
    f"Expected 274 common validation dates, "
    f"found {len(combined)}"
)

for name in files:
    combined[f"{name}_error"] = (
        combined["actual"] - combined[name]
    ).abs()

combined["month"] = combined["date"].dt.to_period("M")

print("\n========== MONTHLY MAE COMPARISON ==========")

monthly = combined.groupby("month")[
    [f"{name}_error" for name in files]
].mean()

monthly.columns = list(files.keys())

print(monthly.round(2).to_string())

print("\n========== DAILY MODEL COMPARISON ==========")

for name in files:
    print(
        f"{name}: "
        f"Rs. {combined[f'{name}_error'].mean():,.2f}"
    )

print("\n========== XGBOOST VS LIGHTGBM ==========")

xgb_error = combined["XGBoost_error"]
lgb_error = combined["LightGBM_error"]

print("Days XGBoost performed better:",
      int((xgb_error < lgb_error).sum()))

print("Days LightGBM performed better:",
      int((lgb_error < xgb_error).sum()))

print("Days tied:",
      int((xgb_error == lgb_error).sum()))

print(
    "Mean absolute-error difference (LightGBM - XGBoost):",
    f"Rs. {(lgb_error - xgb_error).mean():,.2f}"
)

monthly.to_csv(
    REPORT_DIR / "monthly_model_comparison.csv"
)

combined.to_csv(
    REPORT_DIR / "validation_model_comparison.csv",
    index=False
)

print("\nComparison reports saved successfully.")
