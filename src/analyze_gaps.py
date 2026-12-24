
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "raw" / "AggregatedData.csv"

df = pd.read_csv(DATA_PATH)

atm = df[df["ATM Name"] == "Mount Road ATM"].copy()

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

atm = atm.sort_values("date")

calendar = pd.date_range(
    atm["date"].min(),
    atm["date"].max(),
    freq="D"
)

missing = calendar.difference(atm["date"])

print("\n========== MISSING DATE ANALYSIS ==========")
print("Total missing days:", len(missing))

if len(missing) > 0:
    gaps = pd.DataFrame({"date": missing})

    gaps["group"] = (
        gaps["date"].diff().dt.days.ne(1).cumsum()
    )

    summary = gaps.groupby("group").agg(
        start=("date", "min"),
        end=("date", "max"),
        days=("date", "count")
    )

    summary = summary.sort_values(
        "days", ascending=False
    )

    print("\nTop 15 longest missing periods:")
    print(summary.head(15).to_string(index=False))

    print("\nNumber of missing periods:", len(summary))
    print("Longest missing period:", summary["days"].max())

    print("\nMissing days by year:")
    print(
        gaps.groupby(gaps["date"].dt.year)
        .size()
        .to_string()
    )

print("\n========== ANALYSIS COMPLETE ==========")
