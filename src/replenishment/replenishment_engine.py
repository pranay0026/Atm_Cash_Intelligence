
def update_cash_balance(opening_cash, replenishment, demand):
    available_cash = opening_cash + replenishment

    fulfilled = min(available_cash, demand)
    unmet_demand = max(0, demand - available_cash)

    closing_cash = available_cash - fulfilled

    return {
        "closing_cash": closing_cash,
        "fulfilled": fulfilled,
        "unmet_demand": unmet_demand,
        "stockout": unmet_demand > 0
    }

def calculate_replenishment(current_cash,predicted_demand,safety_stock,atm_capacity):
    if(min(current_cash,predicted_demand,safety_stock,atm_capacity)<0):
        raise ValueError("All input values must be non-negative.")
    if(current_cash>atm_capacity):
        raise ValueError("Current cash cannot exceed ATM capacity.")
    target_cash=min(predicted_demand+safety_stock,atm_capacity)
    replenishment=max(0,target_cash-current_cash)
    return {
        "target_cash": target_cash,
        "replenishment": replenishment,
        "needs_replenishment": replenishment > 0
    }


def fixed_threshold_replenishment(
    current_cash,
    threshold,
    atm_capacity
):
    if min(current_cash, threshold, atm_capacity) < 0:
        raise ValueError("Cash values cannot be negative")

    if current_cash > atm_capacity:
        raise ValueError("Current cash exceeds ATM capacity")

    if threshold > atm_capacity:
        raise ValueError("Threshold cannot exceed ATM capacity")

    if current_cash <= threshold:
        replenishment = atm_capacity - current_cash
    else:
        replenishment = 0

    return {
        "replenishment": replenishment,
        "needs_replenishment": replenishment > 0
    }

def calculate_operational_cost(
    replenishment_events,
    total_unmet_demand,
    average_cash,
    days,
    delivery_cost=1000,
    annual_holding_rate=0.06,
    shortage_penalty_rate=0.10
):
    if min(
        replenishment_events,
        total_unmet_demand,
        average_cash,
        days,
        delivery_cost,
        annual_holding_rate,
        shortage_penalty_rate
    ) < 0:
        raise ValueError("Cost inputs cannot be negative")

    delivery_total = replenishment_events * delivery_cost

    holding_total = (
        average_cash * annual_holding_rate * days / 365
    )

    shortage_total = (
        total_unmet_demand * shortage_penalty_rate
    )

    total = delivery_total + holding_total + shortage_total

    return {
        "delivery_cost": round(delivery_total, 2),
        "holding_cost": round(holding_total, 2),
        "shortage_cost": round(shortage_total, 2),
        "total_cost": round(total, 2)
    }

def intelligent_replenishment(
    current_cash,
    predicted_demand,
    safety_stock,
    atm_capacity,
    coverage_days=2
):
    if min(
        current_cash,
        predicted_demand,
        safety_stock,
        atm_capacity
    ) < 0 or coverage_days <= 0:
        raise ValueError("Invalid replenishment inputs")

    if current_cash > atm_capacity:
        raise ValueError("Current cash exceeds ATM capacity")

    required_cash = (
        predicted_demand * coverage_days + safety_stock
    )

    if current_cash < required_cash:
        replenishment = atm_capacity - current_cash
    else:
        replenishment = 0

    return {
        "required_cash": required_cash,
        "replenishment": replenishment,
        "needs_replenishment": replenishment > 0
    }

def schedule_replenishment(
    order_date,
    replenishment_amount,
    lead_time_days=1
):
    from datetime import timedelta

    if replenishment_amount < 0:
        raise ValueError("Replenishment cannot be negative")

    if lead_time_days < 1:
        raise ValueError("Lead time must be at least one day")

    arrival_date = order_date + timedelta(
        days=lead_time_days
    )

    return {
        "order_date": order_date,
        "arrival_date": arrival_date,
        "amount": replenishment_amount
    }


if __name__ == "__main__":
     result = calculate_operational_cost(
        replenishment_events=240,
        total_unmet_demand=2620148.71,
        average_cash=232505.47,
        days=245
    )
     print(result)
