
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "processed" / "mount_road_daily.csv"
OUTPUT_DIR = BASE_DIR / "data" / "processed"

TARGET = "Total amount Withdrawn"

df = pd.read_csv(DATA_PATH, parse_dates=["date"])
df = df.sort_values("date").reset_index(drop=True)

# Validate continuous calendar
expected = pd.date_range(
    df["date"].min(),
    df["date"].max(),
    freq="D"
)

assert df["date"].equals(pd.Series(expected))

# Calendar features
df["day_of_week"] = df["date"].dt.day_of_week
df["day_of_month"] = df["date"].dt.day
df["month"] = df["date"].dt.month
df["is_weekend"] = df["day_of_week"].isin([5, 6]).astype(int)

# Historical lag features
for lag in [1, 7, 14]:
    column = f"lag_{lag}"
    df[column] = df[TARGET].shift(lag)
    df[f"{column}_missing"] = df[column].isna().astype(int)

# Historical rolling features
history = df[TARGET].shift(1)

df["rolling_mean_7"] = history.rolling(
    window=7, min_periods=5
).mean()

df["rolling_mean_30"] = history.rolling(
    window=30, min_periods=20
).mean()

df["rolling_std_7"] = history.rolling(
    window=7, min_periods=5
).std()

df["rolling_count_7"] = history.rolling(
    window=7, min_periods=1
).count()

df["rolling_count_30"] = history.rolling(
    window=30, min_periods=1
).count()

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

# Preserve existing chronological boundaries
splits = {
    "train": df[df["date"] <= "2014-07-01"],
    "validation": df[
        (df["date"] >= "2014-07-02") &
        (df["date"] <= "2015-04-01")
    ],
    "test": df[
        (df["date"] >= "2015-04-02") &
        (df["date"] <= "2015-12-31")
    ]
}

print("\n========== UPDATED FEATURE ENGINEERING ==========")

for name, part in splits.items():
    part = part.copy()

    # Drop only unknown targets.
    # Missing feature values are preserved for now.
    ready = part.dropna(subset=[TARGET]).copy()

    output_path = OUTPUT_DIR / f"{name}_features.csv"
    ready.to_csv(output_path, index=False)

    print(f"\n{name.upper()}")
    print("Calendar rows:", len(part))
    print("Observed targets:", len(ready))
    print("Missing feature cells:", ready[FEATURES].isna().sum().sum())
    print("Rows with incomplete features:",
          ready[FEATURES].isna().any(axis=1).sum())
    print("Saved:", output_path)

print("\nFeature engineering completed.")
