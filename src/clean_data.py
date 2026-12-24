
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_PATH = BASE_DIR / "data" / "raw" / "AggregatedData.csv"
OUTPUT_PATH = BASE_DIR / "data" / "processed" / "mount_road_daily.csv"

ATM_NAME = "Mount Road ATM"
TARGET = "Total amount Withdrawn"

df = pd.read_csv(INPUT_PATH)

atm = df[df["ATM Name"] == ATM_NAME].copy()

if atm.empty:
    raise ValueError(f"ATM not found: {ATM_NAME}")

# Normalize date separators
date_text = (
    atm["Transaction Date"]
    .astype(str)
    .str.strip()
    .str.replace("/", "-", regex=False)
)

atm["date"] = pd.to_datetime(
    date_text,
    format="%d-%m-%Y",
    errors="raise"
)

if atm["date"].duplicated().any():
    raise ValueError("Duplicate dates found for selected ATM")

# Create complete calendar
calendar = pd.DataFrame({
    "date": pd.date_range(
        atm["date"].min(),
        atm["date"].max(),
        freq="D"
    )
})

# Keep observed withdrawals and source data
daily = calendar.merge(
    atm,
    on="date",
    how="left",
    validate="one_to_one"
)

# Mark whether original record exists
daily["is_missing_record"] = daily[TARGET].isna().astype(int)

# Calendar-derived features
daily["day_of_week"] = daily["date"].dt.day_of_week
daily["weekday_corrected"] = daily["date"].dt.day_name()
daily["is_weekend"] = daily["day_of_week"].isin([5, 6]).astype(int)
daily["month"] = daily["date"].dt.month
daily["year"] = daily["date"].dt.year

# Chronological ordering
daily = daily.sort_values("date").reset_index(drop=True)

# Validate record counts
assert len(daily) == 2464, "Unexpected calendar length"
assert daily["is_missing_record"].sum() == 208, "Unexpected missing count"
assert daily[TARGET].notna().sum() == 2256, "Observed records changed"

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

daily.to_csv(OUTPUT_PATH, index=False)

print("\n========== CLEANING SUMMARY ==========")
print("ATM:", ATM_NAME)
print("Calendar days:", len(daily))
print("Observed withdrawal days:", daily[TARGET].notna().sum())
print("Missing withdrawal days:", daily["is_missing_record"].sum())
print("First date:", daily["date"].min().date())
print("Last date:", daily["date"].max().date())
print("Negative withdrawal amounts:", (daily[TARGET] < 0).sum())
print("Output:", OUTPUT_PATH)
print("\nOriginal dataset was not modified.")
