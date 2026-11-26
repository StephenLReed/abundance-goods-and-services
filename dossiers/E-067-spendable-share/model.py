#!/usr/bin/env python3
"""Replay portable cash, recipient-months and financial delivery."""

import csv
import json
from pathlib import Path
import sys

from usage import evaluate, inherited, use_fixtures

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def read_rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def public(config, scores):
    paths = {r["case"]: r for r in scores}
    annual, summaries = [], []
    for name, p in inherited(config["paths"]).items():
        budget = []
        for fy in range(config["start"], config["end"] + 1):
            active = fy >= p["active_fy"]
            pay_months = p.get("annualized_paid_people", 0) * 12 or paths[p["score_case"]]["successfully_paid_original_person_months"]
            paid = round(pay_months * (1 + config["annual_growth"]) ** (fy - 2036)) if active else 0
            local_cases = round(paid / 12 * p["local_contact_fraction"])
            local_cost = local_cases * (config["robot_unit"] if fy >= p["robot_fy"] else config["manual_unit"])
            if p["scope"] == "targeted":
                start, fraction = p["active_fy"], (0.55, 0.45)
            else:
                start, fraction = p["active_fy"] - 2, (0.55, 0.45)
            capital = p["start_capital"] * fraction[fy - start] if start <= fy < start + len(fraction) else 0
            fixed = p["fixed"] * (1.018 ** (fy - 2036)) * (1 if active else .20)
            operating = fixed + local_cost + paid * p["variable_cents"] / 100
            protection = p.get("protected_participants", 0) * p.get("mean_protection_cost_per_year", 0) if active else 0
            appropriation = round(capital + operating * (1 + config["reserve"]) + protection)
            available = round(p["available_annual_funding"] * 1.018 ** (fy - 2036)) if active else 0
            budget.append({
                "path": name, "fy": fy, "scope": p["scope"], "annual_paid_person_months": paid, "field_cases": local_cases,
                "startup_capital": round(capital), "field_cost": round(local_cost), "annual_overlay_opex": round(operating),
                "supplemental_means_tested_protection_cost": protection,
                "annual_appropriation_required": appropriation, "modeled_available_funding": available,
                "remaining_funding_gap": appropriation - available,
            })
        annual.extend(budget)
        checkpoint = next(r for r in budget if r["fy"] == 2036)
        first = p["active_fy"]
        horizon = [r for r in budget if first <= r["fy"] < first + 10]
        summaries.append({
            **checkpoint, "first_active_year": first,
            "predeployment_cost": sum(r["annual_appropriation_required"] for r in budget if r["fy"] < first),
            "ten_year_appropriations": sum(r["annual_appropriation_required"] for r in horizon),
            "ten_year_funding_gap": sum(r["remaining_funding_gap"] for r in horizon),
            "ten_year_present_cost": round(sum(r["annual_appropriation_required"] / (1 + config["real_discount"])**i
                                              for i, r in enumerate(horizon, 1))),
        })
    return annual, summaries


def private(config):
    term, offer = config["term"], config["offer"]
    window = 2036 - term["first_year"] + 1
    annual, summaries = [], []
    for name, case in config["cases"].items():
        us, ex = plan_account_sales(
            offer, case, window, active_target=config["high_target"] if name == "depicted_high" else None,
            robotics_delay=name == "robotics_delay",
        )
        rows = list(simulate(term, offer, case, us, ex))
        annual.extend({"case": name, **r} for r in rows)
        now, last = rows[window-1], rows[-1]
        summaries.append({
            "case": name, "us_active_2036": now["us_active_end"], "export_active_2036": now["non_us_active_end"],
            "revenue_2036": now["revenue_us"] + now["revenue_non_us"], "cash_2036": now["cash_flow_before_tax_debt"],
            "ten_year_npv": last["npv_including_year_zero"], "peak_cash_deficit": last["peak_cash_deficit"],
        })
    return annual, summaries


def main():
    settings = json.loads((HERE / "assumptions.json").read_text())
    source = HERE.parent / "E-064-universal-federal-monthly-stipend" / "projections"
    months, outcomes = evaluate(
        settings, read_rows(source/"monthly_channel_coverage.csv"), read_rows(source/"monthly_path_minima.csv"),
    )
    years, budget = public(settings["public"], outcomes)
    vendor_annual, vendor_summary = private(settings["vendor"])
    for file, rows in {
        "monthly_paid_access": months, "use_scores": outcomes, "transaction_fixtures": list(use_fixtures()),
        "annual_public": years, "public_summary": budget, "vendor_annual": vendor_annual, "vendor_summary": vendor_summary,
    }.items():
        write_rows(HERE / "projections" / f"{file}.csv", rows)
    print("Passing original combined use:", ", ".join(r["case"] for r in outcomes if r["full_e067_pass"]))


if __name__ == "__main__":
    main()
