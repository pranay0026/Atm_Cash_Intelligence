
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "processed" / "mount_road_daily.csv"
OUTPUT_DIR = BASE_DIR / "data" / "processed"

TARGET = "Total amount Withdrawn"

df = pd.read_csv(DATA_PATH, parse_dates=["date"])
df = df.sort_values("date").reset_index(drop=True)

# Primary modeling period: 2011-2015
stable = df[
    (df["date"] >= "2011-01-01") &
    (df["date"] < "2016-01-01")
].copy()

# Separate later period for drift analysis
drift = df[df["date"] >= "2016-01-01"].copy()

# Chronological 70/15/15 split by calendar rows
n = len(stable)
train_end = int(n * 0.70)
val_end = int(n * 0.85)

train = stable.iloc[:train_end].copy()
val = stable.iloc[train_end:val_end].copy()
test = stable.iloc[val_end:].copy()

# Validate split boundaries
assert len(train) > 0 and len(val) > 0 and len(test) > 0
assert train["date"].max() < val["date"].min()
assert val["date"].max() < test["date"].min()
assert test["date"].max() < drift["date"].min()

def report(name, data):
    total = len(data)
    observed = data[TARGET].notna().sum()
    missing = data[TARGET].isna().sum()

    print(f"\n{name}")
    print("Start:", data["date"].min().date())
    print("End:", data["date"].max().date())
    print("Calendar days:", total)
    print("Observed targets:", observed)
    print("Missing targets:", missing)
    print("Coverage:", round(observed / total * 100, 2), "%")

print("\n========== DATASET SPLITS ==========")

report("TRAIN", train)
report("VALIDATION", val)
report("TEST", test)
report("DRIFT PERIOD", drift)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

train.to_csv(OUTPUT_DIR / "train.csv", index=False)
val.to_csv(OUTPUT_DIR / "validation.csv", index=False)
test.to_csv(OUTPUT_DIR / "test.csv", index=False)
drift.to_csv(OUTPUT_DIR / "drift_period.csv", index=False)

print("\nAll split files saved successfully.")
print("No random shuffling was performed.")
print("Missing withdrawal targets were preserved.")
