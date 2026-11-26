#!/usr/bin/env python3
"""Replay assessment operations, appropriations and private account economics."""

import json
from math import ceil, floor
from pathlib import Path
import sys

from valuation import YEARS, daily_example, run_audits

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

CASES = ("base", "central", "depicted_high", "downside", "robotics_delay", "appeal_wave")


def owner_plans(settings):
    frame = settings["in_scope_wealth_owners_planning"]
    high = settings["depicted_high"]
    target = ceil(frame * high["target_owner_coverage"])
    reachable = floor(frame * high["intake_authority_coverage"])
    visits = ceil(target / high["roll_forward_retention"])
    if visits > reachable:
        raise ValueError("Depicted owner target exceeds the legally reachable intake plan.")
    plans = {}
    for name in ("base", "central", "depicted_high"):
        case = dict(settings[name])
        if name == "depicted_high":
            case.update(
                outreach_target_2036=visits, authorized_cases_2035=target, authorized_cases_2036=target
            )
        plans[name] = case
    public = settings["public_planning"]
    central = plans["central"]
    plans["downside"] = {
        **central,
        "authorized_cases_2035": round(central["authorized_cases_2035"] * public["downside_assessments_relative_to_central"]),
        "authorized_cases_2036": round(central["authorized_cases_2036"] * public["downside_assessments_relative_to_central"]),
        "cost_multiplier": public["downside_cost_multiplier"], "appeal_rate": public["downside_appeal_rate"],
    }
    plans["robotics_delay"] = {**central, "robotics_ready_year": public["inspection_delay_year"]}
    plans["appeal_wave"] = {**plans["depicted_high"], "appeal_rate": 0.24, "cost_multiplier": 1.12}
    intake = []
    for name in CASES:
        case = plans[name]
        for year in YEARS:
            people = case[f"authorized_cases_{year}"]
            assets = people * case["reference_assets_per_owner"]
            intake.append({
                "case": name, "source_year": year, "us_frame_planning": frame,
                "outreach_target_2036": case["outreach_target_2036"], "modeled_authorized_owners": people,
                "owner_coverage": round(people / frame, 6), "modeled_unique_reference_assets": assets,
                "passes_size_test_if_verified": people >= 500 or people >= 50 and assets >= 100_000_000_000,
            })
    return plans, intake


def public_budget(settings, plans):
    first = settings["first_year"]
    operations = settings["public_planning"]
    frame = settings["in_scope_wealth_owners_planning"]
    annual, totals = [], []
    for name, variant in settings["variants"].items():
        for case in CASES:
            plan = plans[case]
            costs = plan["cost_multiplier"]
            people_2035 = plan["authorized_cases_2035"]
            people_2036 = plan["authorized_cases_2036"]
            total_spent = total_appropriations = present_cost = 0
            ramp = [round(people_2035 * share) for share in (.04, .12, .25, .58, 1.0)]
            ramp += [min(frame, round(people_2036 * factor)) for factor in (1.0, 1.08, 1.14, 1.20, 1.25)]
            if len(ramp) != settings["years"]:
                raise ValueError("The case needs one cohort size for each budget year.")
            projected = []
            for index, people in enumerate(ramp):
                year = first + index
                qualified_robots = year >= plan["robotics_ready_year"]
                field_cost = variant["field_evidence_after_robot_per_owner" if qualified_robots else "field_evidence_pre_robot_per_owner"] * people
                reviews = ceil(people * plan["appeal_rate"])
                reserved = operations["reserved_discrepancy_review_slots"]
                slots = round(variant["staffed_panel_2036_slots"] * (0.64 + min(index, 8) * 0.072))
                overflow = max(0, reviews + reserved - slots)
                fixed = variant["fixed_annual_opex"] * (1 + operations["fixed_growth_real"]) ** index
                owner_work = (variant["intake_and_attribution_per_owner"] + variant["private_appraisal_per_owner"]) * people
                independent_review = (reviews + reserved) * variant["review_cost_per_appeal"]
                overflow_cost = overflow * variant["review_cost_per_appeal"] * .45
                operating = costs * (
                    fixed + owner_work + field_cost + independent_review + overflow_cost + variant["annual_independent_sample"]
                )
                capital = costs * (variant["annual_replacement_capex"] + (variant["startup_cash"] if index == 0 else 0))
                spent = operating + capital
                budget = spent + operating * operations["annual_operating_reserve_rate"]
                present_cost += spent / (1 + operations["discount_rate"]) ** (index + 1)
                total_spent += spent
                total_appropriations += budget
                projected.append({
                    "variant": name, "case": case, "year": year, "modeled_authorized_owners": people,
                    "positions_processed": people * operations["annual_positions_reviewed_per_owner"],
                    "dual_appraiser_benchmark_hours": operations["annual_benchmark_positions"] * operations["benchmark_appraiser_hours_per_position"],
                    "appeal_demand": reviews, "reserved_qa_reviews": reserved,
                    "staffed_review_slots": slots, "contracted_overflow_slots_required": overflow,
                    "robotics_ready": qualified_robots, "field_evidence_cost": round(field_cost * costs),
                    "operating_cost": round(operating), "capital": round(capital),
                    "program_cash_cost": round(spent), "appropriation_request": round(budget),
                    "program_cost_per_owner": round(spent / people),
                })
            annual.extend(projected)
            score_year = next(row for row in projected if row["year"] == 2036)
            totals.append({
                "variant": name, "case": case, "year": score_year["year"],
                "owners_2036": score_year["modeled_authorized_owners"],
                "demanded_reviews_2036": score_year["appeal_demand"] + score_year["reserved_qa_reviews"],
                "review_slots_needed_2036": score_year["contracted_overflow_slots_required"],
                "cash_cost_2036": score_year["program_cash_cost"],
                "requested_funding_2036": score_year["appropriation_request"],
                "cost_per_owner_2036": score_year["program_cost_per_owner"],
                "ten_year_cash_cost": round(total_spent), "ten_year_appropriation_requests": round(total_appropriations),
                "ten_year_pv_cost": round(present_cost),
            })
    return annual, totals


def private_business(settings):
    term, offer = settings["term"], settings["offer"]
    score_index = 2036 - term["first_year"]
    annual, totals = [], []
    for case, parameters in settings["cases"].items():
        target = settings["depicted_high_paying_us_groups"] if case == "depicted_high" else None
        us, exports = plan_account_sales(
            offer, parameters, score_index + 1, active_target=target, robotics_delay=case == "robotics_delay"
        )
        rows = list(simulate(term, offer, parameters, us, exports))
        annual.extend({"case": case, **row} for row in rows)
        now, last = rows[score_index], rows[-1]
        totals.append({
            "case": case, "us_active_2036": now["us_active_end"], "export_active_2036": now["non_us_active_end"],
            "revenue_2036": now["revenue_us"] + now["revenue_non_us"],
            "cash_2036": now["cash_flow_before_tax_debt"], "ten_year_npv": last["npv_including_year_zero"],
            "peak_cash_deficit": last["peak_cash_deficit"],
        })
    return annual, totals


def main():
    settings = json.loads((HERE / "assumptions.json").read_text())
    plans, intake = owner_plans(settings)
    public_annual, public_totals = public_budget(settings, plans)
    private_annual, private_totals = private_business(settings["private"])
    audit, reviews, cycles, outcomes = run_audits()
    days = [row for year in YEARS for row in daily_example(year)]
    quarter = []
    for year in YEARS:
        original = [r for r in days if r["date"].year == year]
        quarter.append({
            "year": year, "calendar_days": len(original),
            "quoted_position_average": round(sum(r["quoted_position"] for r in original) / len(original)),
            "private_person_right_average": round(sum(r["private_terminal_person_right"] for r in original) / len(original)),
            "cash_dividend_average": round(sum(r["related_dividend_cash"] for r in original) / len(original)),
        })
    for name, rows in {
        "owner_intake": intake, "public_annual": public_annual, "public_summary": public_totals,
        "private_annual": private_annual, "private_summary": private_totals,
        "daily_fixture": days, "quarter_averages": quarter, "audit_fixture": audit, "appeal_fixture": reviews,
        "cycle_scores": cycles, "two_cycle_results": outcomes,
    }.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)
    print("Passing synthetic cases:", ", ".join(r["case"] for r in outcomes if r["both_original_cycles_passed"]))


if __name__ == "__main__":
    main()
