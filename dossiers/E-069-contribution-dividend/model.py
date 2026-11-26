#!/usr/bin/env python3
"""Replay contribution policy gates, appropriations and adjacent institutional cash."""

import json
import sys
from pathlib import Path

from rules import evidence_fixtures, inherited, outcomes

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def policy_budget(settings):
    config = settings["public"]
    deflator = settings["bridge_2026_per_2025"]
    annual, summary = [], []
    for name, p in inherited(config["paths"]).items():
        rows = []
        for year in range(config["first"], config["last"] + 1):
            age = year - p["first_pay"]
            active = age >= 0
            ramp = 0 if not active else (1 + .012 * (year-2036)) if p["first_pay"] <= 2034 else (1 + .021 * age)
            people = round(p["headcount"] * ramp)
            cycles = 1 if p["phase"] == "annual_credit" else 12
            assessed = people * cycles
            work = assessed * p["review_fraction"] * p["review_minutes"] / 60
            field = round(people * p["field_fraction"])
            field_cost = field * (config["field_robot"] if year >= p["robot_year"] else config["field_manual"])
            technology = p["startup"] * (.65 if age == -1 else .35 if age == 0 else 0)
            if p["first_pay"] == config["first"] and age == 0:
                technology = p["startup"]
            admin = p["annual_fixed"] * (1 + max(0, age) * .018) * (1 if active else .23)
            admin += assessed * p["month_variable"] + work * 63 + field_cost
            modeled_positive_awards = assessed * p["real_amount"] * deflator
            reductions = min(modeled_positive_awards, modeled_positive_awards if p["phase"] == "replacement" else 0)
            asked = round(technology + admin * (1 + config["reserve_rate"]) + modeled_positive_awards - reductions)
            revenue = round(p["public_funding_2036"] * ramp) if active else 0
            rows.append({
                "path": name, "year": year, "active_people": people, "assessment_transactions": assessed,
                "human_review_hours": round(work), "field_verifications": field,
                "field_verification_cost": field_cost, "gross_additions_2026": round(modeled_positive_awards),
                "other_payment_reductions_in_replacement": round(reductions), "annual_admin": round(admin),
                "startup_capital": round(technology), "appropriation_asked": asked,
                "indicative_available_funding": revenue, "gap_after_modeled_funding": asked-revenue,
            })
        annual.extend(rows)
        point = next(r for r in rows if r["year"] == 2036)
        decade = [r for r in rows if p["first_pay"] <= r["year"] < p["first_pay"] + 10]
        summary.append({
            **point, "first_active_year": p["first_pay"],
            "ten_year_appropriation": sum(r["appropriation_asked"] for r in decade),
            "ten_year_gap": sum(r["gap_after_modeled_funding"] for r in decade),
            "ten_year_present_cost": round(sum(r["appropriation_asked"]/(1+config["discount"])**i for i,r in enumerate(decade,1))),
        })
    return annual, summary


def amount_comparisons(settings):
    ratio = settings["bridge_2026_per_2025"]
    for count in (25_000_000, 38_000_000, 62_000_000):
        for amount in (25, 50, 100):
            yield {
                "people": count, "monthly_amount_2025": amount, "payments_2025": count*amount*12,
                "payments_2026": round(count*amount*12*ratio),
                "staff_hours_at_point_five_pct_and_20_min": round(count*12*.005*20/60),
                "staff_hours_at_two_pct_and_20_min": round(count*12*.02*20/60),
            }


def private(config):
    annual, summary = [], []
    tick = 2036 - config["term"]["first_year"] + 1
    for name, spec in config["cases"].items():
        offer = config["offer"]
        us, ex = plan_account_sales(
            offer, spec, tick, active_target=config["high_target"] if name=="depicted_high" else None,
            robotics_delay=name=="robotics_delay"
        )
        rows = list(simulate(config["term"], offer, spec, us, ex))
        annual.extend({"case":name, **r} for r in rows)
        now, last = rows[tick-1], rows[-1]
        summary.append({
            "case": name, "us_active_2036": now["us_active_end"], "export_active_2036": now["non_us_active_end"],
            "revenue_2036": now["revenue_us"]+now["revenue_non_us"], "cash_2036": now["cash_flow_before_tax_debt"],
            "ten_year_npv": last["npv_including_year_zero"], "peak_cash_deficit": last["peak_cash_deficit"],
        })
    return annual, summary


def main():
    settings = json.loads((HERE/"assumptions.json").read_text())
    geography = json.loads((HERE.parent/"E-066-free-in-kind-baseline"/"assumptions.json").read_text())["regions"]
    people, map_rows, scores = outcomes(settings, geography)
    public, budget = policy_budget(settings)
    vendor, sales = private(settings["vendor"])
    for label, records in {
        "recipient_profiles": people, "division_and_territory": map_rows, "source_gates": scores,
        "evidence_examples": list(evidence_fixtures()), "amount_and_review_sensitivity": list(amount_comparisons(settings)),
        "public_annual": public, "public_summary": budget, "vendor_annual": vendor, "vendor_summary": sales
    }.items():
        write_rows(HERE/"projections"/f"{label}.csv", records)
    print("Passing conditional cash scenarios:", ", ".join(r["case"] for r in scores if r["operating_result"]))


if __name__ == "__main__":
    main()
