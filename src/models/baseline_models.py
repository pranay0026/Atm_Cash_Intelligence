
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data" / "processed"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

TARGET = "Total amount Withdrawn"

BASELINES = {
    "Previous Day": "lag_1",
    "Same Day Last Week": "lag_7",
    "7-Day Moving Average": "rolling_mean_7"
}

def evaluate(actual, predicted):
    mae = mean_absolute_error(actual, predicted)
    rmse = np.sqrt(mean_squared_error(actual, predicted))

    total_actual = np.abs(actual).sum()
    wape = (
        np.abs(actual - predicted).sum() / total_actual * 100
        if total_actual > 0 else np.nan
    )

    return mae, rmse, wape


results = []

for split in ["validation", "test"]:
    path = DATA_DIR / f"{split}_features.csv"
    df = pd.read_csv(path)

    print(f"\n========== {split.upper()} BASELINES ==========")

    for name, column in BASELINES.items():
        # Only evaluate rows where this baseline can predict
        valid = df[[TARGET, column]].dropna()

        actual = valid[TARGET].to_numpy()
        predicted = valid[column].to_numpy()

        if len(valid) == 0:
            print(f"{name}: No valid predictions")
            continue

        mae, rmse, wape = evaluate(actual, predicted)

        results.append({
            "split": split,
            "model": name,
            "evaluated_days": len(valid),
            "total_observed_days": len(df),
            "mae": mae,
            "rmse": rmse,
            "wape_percent": wape
        })

        print(f"\n{name}")
        print(f"Evaluated days: {len(valid)} / {len(df)}")
        print(f"MAE: Rs. {mae:,.2f}")
        print(f"RMSE: Rs. {rmse:,.2f}")
        print(f"WAPE: {wape:.2f}%")

results_df = pd.DataFrame(results)

output = REPORT_DIR / "baseline_results.csv"
results_df.to_csv(output, index=False)

print("\n========== BASELINE COMPARISON ==========")

for split in ["validation", "test"]:
    subset = results_df[results_df["split"] == split]

    if not subset.empty:
        print(f"\n{split.upper()}")
        print(
            subset[
                ["model", "evaluated_days", "mae",
                 "rmse", "wape_percent"]
            ].to_string(index=False)
        )

print("\nResults saved to:", output)
