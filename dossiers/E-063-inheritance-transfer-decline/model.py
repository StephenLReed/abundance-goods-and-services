#!/usr/bin/env python3
"""Run E-063's original-outcome examples and funded delivery plans."""

import json
from pathlib import Path
import sys

from outcomes import dynasty_example, score_transfers, scored_rows, transfer_fixture

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def public_program(settings):
    annual, summary = [], []
    for offer_name, offer in settings["offers"].items():
        for case_name, case in settings["scenarios"].items():
            rows = []
            for i in range(settings["years"]):
                year = settings["start"] + i
                ramp = (.32, .49, .66, .84, 1.00, 1.04, 1.08, 1.12, .88, .56)[i]
                households = round(offer["households_2036"] * case["volumes"] * ramp)
                death_records = round(offer["death_records_2036"] * case["volumes"] * ramp)
                field = round(households * offer["field_fraction"])
                field_fee = offer["robotic_unit"] if year >= case["field_robot_year"] else offer["manual_unit"]
                case_cost = case["unit_cost_multiplier"]
                fixed = offer["yearly_fixed"] * 1.025 ** i
                variable = households * offer["household_unit"] + death_records * offer["death_unit"] + field * field_fee
                capital = offer["annual_capital"] + (offer["startup"] * (.45, .35, .20)[i] if i < 3 else 0)
                operating = round((fixed + variable) * case_cost)
                capital = round(capital * case_cost)
                rows.append({
                    "embodiment": offer_name, "case": case_name, "year": year,
                    "household_records_and_interviews": households, "death_record_attempts": death_records,
                    "qualifying_physical_field_work": field, "field_cost": round(field * field_fee * case_cost),
                    "operating": operating, "capital": capital, "cash_cost": operating + capital,
                    "appropriation_with_reserve": round(operating * (1 + settings["operating_contingency"])) + capital,
                })
            annual.extend(rows)
            checkpoint = next(row for row in rows if row["year"] == 2036)
            summary.append({
                **checkpoint, "ten_year_cash_cost": sum(row["cash_cost"] for row in rows),
                "ten_year_funding_request": sum(row["appropriation_with_reserve"] for row in rows),
                "ten_year_pv_cost": round(sum(row["cash_cost"] / (1 + settings["discount_rate"]) ** i
                                              for i, row in enumerate(rows, 1))),
            })
    return annual, summary


def vendor_program(settings):
    term, offer = settings["term"], settings["offer"]
    checkpoint = 2036 - term["first_year"] + 1
    annual, summary = [], []
    for name, case in settings["cases"].items():
        us, export = plan_account_sales(
            offer, case, checkpoint, active_target=settings["high_target"] if name == "depicted_high" else None,
            robotics_delay=name == "robotics_delay"
        )
        rows = list(simulate(term, offer, case, us, export))
        annual.extend({"case": name, **r} for r in rows)
        current, end = rows[checkpoint - 1], rows[-1]
        summary.append({
            "case": name, "2036_us": current["us_active_end"], "2036_export": current["non_us_active_end"],
            "2036_revenue": current["revenue_us"] + current["revenue_non_us"],
            "2036_cash": current["cash_flow_before_tax_debt"], "ten_year_npv": end["npv_including_year_zero"],
            "peak_cash_deficit": end["peak_cash_deficit"],
        })
    return annual, summary


def main():
    settings = json.loads((HERE / "assumptions.json").read_text())
    years, decomposition, result = scored_rows(settings)
    public, public_summary = public_program(settings["public"])
    vendor, vendor_summary = vendor_program(settings["vendor"])
    for name, rows in {
        "cohort_windows": years, "decomposition": decomposition, "scenario_scores": result,
        "dynastic_high_example": [dynasty_example(settings)],
        "family_receipt_fixture": score_transfers(transfer_fixture()),
        "public_annual": public, "public_summary": public_summary,
        "vendor_annual": vendor, "vendor_summary": vendor_summary,
    }.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)
    print("Passing causal decline fixtures:", ", ".join(r["scenario"] for r in result if r["full_synthetic_gate"]))


if __name__ == "__main__":
    main()
