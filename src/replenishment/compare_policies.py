
from pathlib import Path
import pandas as pd

from replenishment_engine import (
    calculate_replenishment,
    fixed_threshold_replenishment,
    update_cash_balance,
    calculate_operational_cost,
    intelligent_replenishment
)

BASE_DIR = Path(__file__).resolve().parents[2]
INPUT_FILE = BASE_DIR / "reports" / "final_test_predictions.csv"
OUTPUT_FILE = BASE_DIR / "reports" / "policy_comparison.csv"

INITIAL_CASH = 1_000_000
ATM_CAPACITY = 2_000_000
SAFETY_STOCK = 200_000
FIXED_THRESHOLD = 500_000


def run_policy(df, policy_name):
    cash = INITIAL_CASH
    previous_date = None
    results = []

    for row in df.itertuples(index=False):
        # Reset after missing calendar dates.
        if (
            previous_date is None
            or (row.date - previous_date).days != 1
        ):
            cash = INITIAL_CASH

        if policy_name == "forecast":
            decision = calculate_replenishment(
                current_cash=cash,
                predicted_demand=row.predicted,
                safety_stock=SAFETY_STOCK,
                atm_capacity=ATM_CAPACITY
            )
        
        elif policy_name == "fixed":
            decision = fixed_threshold_replenishment(
                current_cash=cash,
                threshold=FIXED_THRESHOLD,
                atm_capacity=ATM_CAPACITY
            )

        elif policy_name == "intelligent":
            decision = intelligent_replenishment(
                current_cash=cash,
                predicted_demand=row.predicted,
                safety_stock=SAFETY_STOCK,
                atm_capacity=ATM_CAPACITY,
                coverage_days=2
            )

        else:
            raise ValueError("Unknown policy")


        balance = update_cash_balance(
            opening_cash=cash,
            replenishment=decision["replenishment"],
            demand=row.actual
        )

        available_cash = cash + decision["replenishment"]

        if available_cash > ATM_CAPACITY + 0.01:
            raise ValueError(
                f"ATM capacity exceeded on {row.date}"
            )

        accounted_cash = (
            balance["fulfilled"] + balance["closing_cash"]
        )

        if abs(available_cash - accounted_cash) > 0.01:
            raise ValueError(
                f"Cash accounting mismatch on {row.date}"
            )

        results.append({
            "replenishment": decision["replenishment"],
            "closing_cash": balance["closing_cash"],
            "unmet_demand": balance["unmet_demand"],
            "stockout": balance["stockout"]
        })

        cash = balance["closing_cash"]
        previous_date = row.date

    return pd.DataFrame(results)


def main():
    df = pd.read_csv(INPUT_FILE, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    summaries = []

    for policy_name in ["forecast", "fixed","intelligent"]:
        result = run_policy(df, policy_name)

        costs = calculate_operational_cost(
            replenishment_events=int(
                (result["replenishment"] > 0).sum()
            ),
            total_unmet_demand=result["unmet_demand"].sum(),
            average_cash=result["closing_cash"].mean(),
            days=len(result)
        )


        summaries.append({
            "policy": policy_name,
            "days": len(result),
            "replenishment_events": int(
                (result["replenishment"] > 0).sum()
            ),
            "stockout_days": int(result["stockout"].sum()),
            "total_unmet_demand": round(
                result["unmet_demand"].sum(), 2
            ),
            "average_closing_cash": round(
                result["closing_cash"].mean(), 2
            ),

            "total_replenished_cash": round(
                result["replenishment"].sum(), 2
            ),
            "average_refill_amount": round(
                result.loc[
                    result["replenishment"] > 0,
                    "replenishment"
                ].mean(), 2
            ),

            "delivery_cost": costs["delivery_cost"],
            "holding_cost": costs["holding_cost"],
            "shortage_cost": costs["shortage_cost"],
            "total_operational_cost": costs["total_cost"]
        })

    summary = pd.DataFrame(summaries)
    summary.to_csv(OUTPUT_FILE, index=False)

    print("\n===== POLICY COMPARISON =====")
    print(summary.to_string(index=False))
    print("\nSaved:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
