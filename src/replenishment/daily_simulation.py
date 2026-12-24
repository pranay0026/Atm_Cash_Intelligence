
from pathlib import Path
import pandas as pd

from replenishment_engine import (
    calculate_replenishment,
    update_cash_balance
)

BASE_DIR = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    BASE_DIR / "reports" / "final_test_predictions.csv"
)

OUTPUT_FILE = (
    BASE_DIR / "reports" / "daily_cash_simulation.csv"
)

INITIAL_CASH = 1_000_000
ATM_CAPACITY = 2_000_000
SAFETY_STOCK = 200_000


def simulate():
    df = pd.read_csv(INPUT_FILE, parse_dates=["date"])
    df = df.sort_values("date").reset_index(drop=True)

    cash = INITIAL_CASH
    previous_date = None
    segment = 0
    results = []

    for row in df.itertuples(index=False):
        date = row.date

        if (
            previous_date is None
            or (date - previous_date).days != 1
        ):
            segment += 1
            cash = INITIAL_CASH

        opening_cash = cash

        decision = calculate_replenishment(
            current_cash=opening_cash,
            predicted_demand=row.predicted,
            safety_stock=SAFETY_STOCK,
            atm_capacity=ATM_CAPACITY
        )

        balance = update_cash_balance(
            opening_cash=opening_cash,
            replenishment=decision["replenishment"],
            demand=row.actual
        )

        results.append({
            "date": date,
            "segment": segment,
            "opening_cash": opening_cash,
            "predicted_demand": row.predicted,
            "actual_demand": row.actual,
            "replenishment": decision["replenishment"],
            "closing_cash": balance["closing_cash"],
            "unmet_demand": balance["unmet_demand"],
            "stockout": balance["stockout"]
        })

        cash = balance["closing_cash"]
        previous_date = date

    output = pd.DataFrame(results)
    output.to_csv(OUTPUT_FILE, index=False)

    print("\n========== DAILY SIMULATION ==========")
    print("Simulated days:", len(output))
    print("Segments:", output["segment"].nunique())
    print(
        "Replenishment events:",
        int((output["replenishment"] > 0).sum())
    )
    print("Stockout days:", int(output["stockout"].sum()))
    print(
        "Total unmet demand: Rs.",
        f"{output['unmet_demand'].sum():,.2f}"
    )
    print(
        "Average closing cash: Rs.",
        f"{output['closing_cash'].mean():,.2f}"
    )

    print("\nSaved:", OUTPUT_FILE)



if __name__ == "__main__":
    simulate()
