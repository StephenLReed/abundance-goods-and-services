#!/usr/bin/env python3
"""Run monthly settlement tests and public or vendor financial plans."""

import json
from pathlib import Path
import sys

from settlement import coverage, cpi_fixture, fixture, inherited, settle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def public(settings, ratio):
    annual, summary = [], []
    for name, plan in inherited(settings["plans"]).items():
        model = []
        one_time = plan["kind"] == "once"
        for year in range(settings["start_year"], settings["start_year"] + settings["years"]):
            elapsed = year - 2036
            ongoing = 12 if year > plan["first_year"] and not one_time else 0
            active_months = (1 if one_time else 13 - plan["first_month"]) if year == plan["first_year"] else ongoing
            eligible = round(plan["scope"] * (1 + settings["annual_population_growth"]) ** elapsed) if active_months else 0
            operations = plan["annual_overhead"] * (active_months / (1 if one_time else 12))
            implementation = plan["setup"] * .5 if year in (plan["first_year"] - 1, plan["first_year"]) else 0
            fee = plan["payment_admin"] * eligible * active_months
            field = eligible * plan["field_fraction"] * (
                settings["automated_field_contact_unit"] if year >= plan["robot_field_year"] else settings["manual_field_contact_unit"]
            )
            monthly_2026 = plan["amount_2025"] * ratio
            nominal_real = eligible * active_months * monthly_2026
            award_cost = round(nominal_real * plan.get("benefit_cost_fraction", 1))
            on_time_headcount = round(eligible * plan["provisional_on_time"])
            first_time_cost = round(award_cost * plan["provisional_on_time"])
            cost_reserve = round(settings["cost_reserve_fraction"] * (operations + implementation + fee + field))
            budget = round(award_cost + operations + implementation + fee + field + cost_reserve)
            gdp = plan["gdp_2036"] * (1 + settings["annual_gdp_growth"]) ** elapsed
            proportional_revenue = plan["general_revenue_2036"] * (gdp / plan["gdp_2036"])
            voted_revenues = round(proportional_revenue * active_months / (1 if one_time else 12))
            already_allocated_law = round(plan["dedicated_residual_assessment"] * active_months / 12)
            sources = voted_revenues + already_allocated_law
            total = budget - sources
            model.append({
                "embodiment": name, "year": year, "planned_delivery_periods": active_months, "people_owed_per_period": eligible,
                "provisional_people_served_on_time_per_period": on_time_headcount,
                "benefit_amount_2025": plan["amount_2025"], "benefit_amount_2026": round(monthly_2026, 3),
                "gross_authorized_benefit_cost": award_cost, "provisional_on_time_benefit_cost": first_time_cost,
                "implementation": round(implementation), "annual_overhead": round(operations),
                "payment_and_service_administration": round(fee), "physical_field_cost": round(field),
                "operating_reserve": cost_reserve, "appropriation_needed": budget,
                "planned_general_revenue": voted_revenues, "planned_available_assessment_contribution": already_allocated_law,
                "fiscal_gap": total, "program_cost_as_share_real_gdp": round(budget / gdp, 8),
                "gap_as_rate_of_taxable_baseline": round(max(0, total) / (settings["new_revenue_base_share_of_gdp"] * gdp), 8),
            })
        annual.extend(model)
        target = next(row for row in model if row["year"] == 2036)
        decade = [row for row in model if 2036 <= row["year"] <= 2045]
        summary.append({
            **target,
            "launch_and_preparation_appropriation_before_2036": sum(
                y["appropriation_needed"] for y in model if y["year"] < 2036
            ),
            "ten_year_appropriation": sum(y["appropriation_needed"] for y in decade),
            "ten_year_present_fiscal_cost": round(sum(y["appropriation_needed"] / (1 + settings["real_discount"]) ** i
                                                       for i, y in enumerate(decade, 1))),
            "ten_year_gap": sum(y["fiscal_gap"] for y in decade),
        })
    return annual, summary


def prices(settings):
    ratio = settings["2026_price_per_2025_dollar"]
    population = sum(settings["provisional_cohort"].values())
    for amount in (25, 100, 250, 500, 1000):
        annual = round(amount * 12 * ratio * population)
        yield {
            "eligible_people": population, "standard_2025_amount": amount,
            "planning_monthly_2026_amount": round(amount * ratio, 3),
            "annual_full_cash_no_administration_2025": amount * 12 * population,
            "annual_full_cash_no_administration_2026": annual,
            "required_share_42tn_real_gdp": round(annual / 42_000_000_000_000, 8),
        }


def private(config):
    term, offer = config["term"], config["offer"]
    target = 2036 - term["first_year"] + 1
    annual, summary = [], []
    for case_name, case in config["cases"].items():
        us, exports = plan_account_sales(
            offer, case, target, active_target=config["depicted_high_target"] if case_name == "depicted_high" else None,
            robotics_delay=case_name == "robotics_delay"
        )
        years = list(simulate(term, offer, case, us, exports))
        annual.extend({"scenario": case_name, **r} for r in years)
        current, year_ten = years[target - 1], years[-1]
        summary.append({
            "scenario": case_name, "us_active_2036": current["us_active_end"], "non_us_active_2036": current["non_us_active_end"],
            "revenue_2036": current["revenue_us"] + current["revenue_non_us"], "cash_2036": current["cash_flow_before_tax_debt"],
            "ten_year_npv": year_ten["npv_including_year_zero"], "peak_cash_deficit": year_ten["peak_cash_deficit"],
        })
    return annual, summary


def main():
    assumptions = json.loads((HERE / "assumptions.json").read_text())
    monthly, result = coverage(assumptions)
    public_years, public_cases = public(assumptions["fiscal"], assumptions["2026_price_per_2025_dollar"])
    vendor_annual, vendor_summary = private(assumptions["vendor"])
    for name, rows in {
        "monthly_channel_coverage": monthly, "monthly_path_minima": result,
        "settlement_fixture": list(settle(*fixture())), "standard_amounts": list(prices(assumptions)),
        "cpi_fixture": list(cpi_fixture()),
        "public_annual": public_years, "public_summary": public_cases,
        "vendor_annual": vendor_annual, "vendor_summary": vendor_summary,
    }.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)
    print("Passing monthly examples:", ", ".join(r["scenario"] for r in result if r["passes_100"]))


if __name__ == "__main__":
    main()
