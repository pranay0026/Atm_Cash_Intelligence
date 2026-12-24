
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_PATH = (
    BASE_DIR / "data" / "processed" / "mount_road_daily.csv"
)

df = pd.read_csv(DATA_PATH, parse_dates=["date"])
df = df.sort_values("date").reset_index(drop=True)

TARGET = "Total amount Withdrawn"

# Restrict diagnostics to the primary modeling period
df = df[df["date"] < "2016-01-01"].copy()

history = df[TARGET].shift(1)

for lag in [1, 7, 14]:
    df[f"lag_{lag}"] = df[TARGET].shift(lag)

for window in [7, 30]:
    df[f"rolling_mean_{window}"] = history.rolling(
        window=window,
        min_periods=window
    ).mean()

df["rolling_std_7"] = history.rolling(
    window=7,
    min_periods=7
).std()

features = [
    "lag_1",
    "lag_7",
    "lag_14",
    "rolling_mean_7",
    "rolling_mean_30",
    "rolling_std_7"
]

print("\n========== FEATURE MISSING VALUES ==========")
print(df[features].isna().sum().to_string())

print("\n========== EXCLUSION ANALYSIS ==========")

for name, start, end in [
    ("TRAIN", "2011-01-01", "2014-07-01"),
    ("VALIDATION", "2014-07-02", "2015-04-01"),
    ("TEST", "2015-04-02", "2015-12-31")
]:
    part = df[
        (df["date"] >= start) &
        (df["date"] <= end)
    ].copy()

    missing_target = part[TARGET].isna()
    missing_features = part[features].isna().any(axis=1)

    print(f"\n{name}")
    print("Calendar rows:", len(part))
    print("Missing targets:", missing_target.sum())
    print(
        "Observed targets with incomplete features:",
        ((~missing_target) & missing_features).sum()
    )
    print(
        "Model-ready rows:",
        ((~missing_target) & (~missing_features)).sum()
    )

print("\n========== DIAGNOSTICS COMPLETE ==========")
