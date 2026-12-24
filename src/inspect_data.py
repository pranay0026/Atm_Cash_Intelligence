
from pathlib import Path
import pandas as pd

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "raw" / "AggregatedData.csv"

ATM_NAME = "Mount Road ATM"

# Load dataset
df = pd.read_csv(DATA_PATH)

print("\n========== DATASET OVERVIEW ==========")
print("Total rows:", len(df))
print("Total columns:", len(df.columns))
print("\nColumn names:")
print(df.columns.tolist())

print("\n========== DATA QUALITY ==========")
print("Missing values:")
print(df.isnull().sum())

print("\nExact duplicate rows:", df.duplicated().sum())

print("\n========== ATM SELECTION ==========")
print("Available ATMs:")
print(df["ATM Name"].value_counts())

atm = df[df["ATM Name"] == ATM_NAME].copy()

print("\nSelected ATM:", ATM_NAME)
print("Selected records:", len(atm))

# Parse mixed date separators using day-month-year
date_text = atm["Transaction Date"].astype(str).str.strip()
date_text = date_text.str.replace("/", "-", regex=False)

atm["date"] = pd.to_datetime(
    date_text,
    format="%d-%m-%Y",
    errors="coerce"
)

print("\n========== DATE VALIDATION ==========")
print("Invalid dates:", atm["date"].isna().sum())

valid = atm.dropna(subset=["date"]).copy()
valid = valid.sort_values("date")

if valid.empty:
    raise ValueError("No valid dates found. Check date format.")

print("First date:", valid["date"].min().date())
print("Last date:", valid["date"].max().date())

duplicate_dates = valid["date"].duplicated().sum()
print("Duplicate ATM dates:", duplicate_dates)

calendar = pd.date_range(
    start=valid["date"].min(),
    end=valid["date"].max(),
    freq="D"
)

missing_dates = calendar.difference(valid["date"])

print("Expected calendar days:", len(calendar))
print("Missing calendar days:", len(missing_dates))
print("First 15 missing dates:")
print(missing_dates[:15].strftime("%Y-%m-%d").tolist())

print("\n========== WEEKDAY VALIDATION ==========")
actual_weekday = valid["date"].dt.day_name()
recorded_weekday = valid["Weekday"].astype(str).str.strip()

mismatch = actual_weekday.str.lower() != recorded_weekday.str.lower()

print("Weekday mismatches:", mismatch.sum())
print("\nMismatch examples:")
print(
    valid.loc[
        mismatch,
        ["Transaction Date", "Weekday", "date"]
    ].head(10).to_string(index=False)
)

print("\n========== WITHDRAWAL ANALYSIS ==========")
target = "Total amount Withdrawn"

print(valid[target].describe())

print("\nZero withdrawal days:", (valid[target] == 0).sum())
print("Negative withdrawal values:", (valid[target] < 0).sum())

print("\n========== VALIDATION COMPLETE ==========")
print("Original CSV was not modified.")
