
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_PATH = (
    BASE_DIR / "data" / "processed" / "mount_road_daily.csv"
)

REPORT_DIR = BASE_DIR / "reports" / "figures"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA_PATH, parse_dates=["date"])

TARGET = "Total amount Withdrawn"

observed = df.dropna(subset=[TARGET]).copy()

print("\n========== DAILY DEMAND EDA ==========")
print("Total calendar days:", len(df))
print("Observed days:", len(observed))
print("Missing days:", df[TARGET].isna().sum())

print("\nWithdrawal statistics:")
print(observed[TARGET].describe())

# Plot 1: Daily withdrawals over time
plt.figure(figsize=(14, 5))

plt.plot(
    df["date"],
    df[TARGET],
    linewidth=0.8
)

plt.title("Mount Road ATM - Daily Cash Withdrawals")
plt.xlabel("Date")
plt.ylabel("Withdrawal Amount")
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    REPORT_DIR / "daily_withdrawals.png",
    dpi=150
)
plt.close()

# Plot 2: Withdrawal distribution
plt.figure(figsize=(10, 5))

plt.hist(
    observed[TARGET],
    bins=40,
    edgecolor="black"
)

plt.title("Distribution of Daily Cash Withdrawals")
plt.xlabel("Withdrawal Amount")
plt.ylabel("Number of Observed Days")
plt.grid(axis="y", alpha=0.3)
plt.tight_layout()

plt.savefig(
    REPORT_DIR / "withdrawal_distribution.png",
    dpi=150
)
plt.close()

print("\nCharts saved in:", REPORT_DIR)
print("1. daily_withdrawals.png")
print("2. withdrawal_distribution.png")
print("\nEDA script completed.")
