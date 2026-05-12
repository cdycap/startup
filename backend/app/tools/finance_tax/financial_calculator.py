def calculate_bep(
    monthly_fixed_cost: float, average_order_value: float, variable_cost_rate: float
) -> dict[str, float]:
    contribution_margin = average_order_value * (1 - variable_cost_rate)
    monthly_bep_units = monthly_fixed_cost / contribution_margin
    monthly_bep_sales = monthly_bep_units * average_order_value
    return {
        "monthly_bep_units": monthly_bep_units,
        "monthly_bep_sales": monthly_bep_sales,
    }


def calculate_runway(
    initial_cash: float, monthly_net_burn: float
) -> dict[str, float | str]:
    if monthly_net_burn <= 0:
        return {"runway_months": 999.0, "risk_level": "low"}
    months = initial_cash / monthly_net_burn
    risk = "high" if months < 3 else "medium" if months < 9 else "low"
    return {"runway_months": round(months, 1), "risk_level": risk}
