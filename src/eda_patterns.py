
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "processed" / "mount_road_daily.csv"
REPORT_DIR = BASE_DIR / "reports" / "figures"

REPORT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA_PATH, parse_dates=["date"])
target = "Total amount Withdrawn"

observed = df.dropna(subset=[target]).copy()

observed["weekday_num"] = observed["date"].dt.day_of_week
observed["month_num"] = observed["date"].dt.month
observed["year_num"] = observed["date"].dt.year

weekday_names = [
    "Mon", "Tue", "Wed", "Thu",
    "Fri", "Sat", "Sun"
]

# Weekly pattern
weekly = (
    observed.groupby("weekday_num")[target]
    .agg(["mean", "count"])
    .reindex(range(7))
)

print("\n========== WEEKLY PATTERN ==========")
print(weekly)

plt.figure(figsize=(10, 5))
plt.bar(weekday_names, weekly["mean"])
plt.title("Average Withdrawal by Weekday")
plt.xlabel("Weekday")
plt.ylabel("Average Withdrawal Amount")
plt.tight_layout()
plt.savefig(REPORT_DIR / "weekly_pattern.png", dpi=150)
plt.close()

# Monthly pattern
monthly = (
    observed.groupby("month_num")[target]
    .agg(["mean", "count"])
    .reindex(range(1, 13))
)

print("\n========== MONTHLY PATTERN ==========")
print(monthly)

plt.figure(figsize=(10, 5))
plt.bar(monthly.index, monthly["mean"])
plt.title("Average Withdrawal by Month")
plt.xlabel("Month")
plt.ylabel("Average Withdrawal Amount")
plt.xticks(range(1, 13))
plt.tight_layout()
plt.savefig(REPORT_DIR / "monthly_pattern.png", dpi=150)
plt.close()

# Yearly pattern
yearly = (
    observed.groupby("year_num")[target]
    .agg(["mean", "count"])
)

print("\n========== YEARLY PATTERN ==========")
print(yearly)

plt.figure(figsize=(10, 5))
plt.plot(yearly.index, yearly["mean"], marker="o")
plt.title("Average Withdrawal by Year")
plt.xlabel("Year")
plt.ylabel("Average Withdrawal Amount")
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(REPORT_DIR / "yearly_pattern.png", dpi=150)
plt.close()

print("\nCharts saved to:", REPORT_DIR)
print("EDA patterns completed.")
