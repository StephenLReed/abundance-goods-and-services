"""Replay annual paid customer cohorts for digital services and funded delivery."""

import csv
from math import ceil
from pathlib import Path


def write_rows(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def plan_account_sales(offer, case, target_year, *, active_target=None, robotics_delay=False):
    """Translate a central ramp or a target-date active account requirement into sales."""
    plan = offer["central_us_new"]
    if active_target is None:
        us_new = [round(n * case["new_account_multiplier"]) for n in plan]
    else:
        survivors = sum(
            n * (1 - case["churn"]) ** (target_year - year)
            for year, n in enumerate(plan[:target_year], 1)
        )
        multiplier = active_target / survivors
        us_new = [ceil(n * multiplier) for n in plan]
    if robotics_delay:
        for year in range(target_year, min(target_year + 3, len(us_new) + 1)):
            retained_demand = 1 - offer["robot_dependent_new_account_fraction"]
            us_new[year - 1] = round(us_new[year - 1] * retained_demand)
    export_new = [
        round(n * offer["export_new_fraction_of_us"]) if year >= offer["export_open_year"] else 0
        for year, n in enumerate(us_new, 1)
    ]
    return us_new, export_new


def simulate(term, offer, case, us_new, export_new):
    """Calculate ten years of customer activity and cash from explicit new-account plans."""
    years = term["operating_years"]
    if not (len(us_new) == len(export_new) == years):
        raise ValueError("Each geography needs one account plan per operating year.")
    churn = case["churn"]
    cost_weight = case["cost_multiplier"]
    us_fee = offer["annual_us_fee"] * case["price_multiplier"]
    export_fee = us_fee * offer["export_price_fraction"]
    initial_investment = offer["initial_investment"] * cost_weight
    cumulative_cash = -initial_investment
    npv = cumulative_cash
    peak_deficit = initial_investment
    prior_cash_working_capital = 0
    active_us = active_export = 0
    for yr, (new_us, new_export) in enumerate(zip(us_new, export_new), 1):
        start_us, start_export = active_us, active_export
        retained_us, retained_export = (round(active * (1 - churn)) for active in (start_us, start_export))
        accepted_us = min(new_us, offer["us_sam"] - retained_us)
        accepted_export = min(new_export, offer["export_sam"] - retained_export)
        active_us = retained_us + accepted_us
        active_export = retained_export + accepted_export
        billable_us, billable_export = ((a + b) / 2 for a, b in ((start_us, active_us), (start_export, active_export)))
        active_account_years = billable_us + billable_export
        revenue = us_fee * billable_us + export_fee * billable_export
        variable_cost = cost_weight * (
            offer["annual_account_cost"] * active_account_years
            + offer["acquisition_and_onboarding_cost"] * (accepted_us + accepted_export)
        )
        fixed_cost = cost_weight * offer["first_year_fixed_opex"] * (
            1 + offer["fixed_opex_annual_growth"]
        ) ** (yr - 1)
        capex = cost_weight * offer["ongoing_capex_per_active_account"] * active_account_years
        working_capital = revenue * term["working_capital_fraction_of_revenue"]
        cash_flow = revenue - variable_cost - fixed_cost - capex - (working_capital - prior_cash_working_capital)
        cumulative_cash += cash_flow
        npv += cash_flow / (1 + term["discount_rate"]) ** yr
        peak_deficit = max(peak_deficit, -cumulative_cash)
        prior_cash_working_capital = working_capital
        yield {
            "operating_year": yr,
            "calendar_year": term["first_year"] + yr - 1,
            "us_active_end": active_us,
            "non_us_active_end": active_export,
            "new_us_accounts": accepted_us,
            "new_non_us_accounts": accepted_export,
            "account_years": round(active_account_years, 2),
            "revenue_us": round(us_fee * billable_us),
            "revenue_non_us": round(export_fee * billable_export),
            "variable_cash_cost": round(variable_cost),
            "fixed_cash_opex": round(fixed_cost),
            "ongoing_cash_capex": round(capex),
            "ending_working_capital": round(working_capital),
            "cash_flow_before_tax_debt": round(cash_flow),
            "cumulative_cash_including_year_zero": round(cumulative_cash),
            "peak_cash_deficit": round(peak_deficit),
            "npv_including_year_zero": round(npv),
        }
