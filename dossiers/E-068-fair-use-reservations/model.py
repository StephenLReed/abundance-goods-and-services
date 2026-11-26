#!/usr/bin/env python3
"""Replay coverage, reservation rules and contracted slot economics."""

import json
from pathlib import Path
import sys

from allocation import coverage, geographic_fixtures, inherited, matched_allocation, reservation_fixtures

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def slots_and_funding(config, audit_rows, scores):
    term, contracts = config["public"], config["categories"]
    scores = {r["case"]: r for r in scores}
    annual, summary = [], []
    for name, plan in inherited(term["plans"]).items():
        scope = plan["case"]
        classes = [r for r in audit_rows if r["case"] == scope]
        records = []
        for i in range(term["years"]):
            year = term["start"] + i
            ramp = (.15, .27, .49, .76, 1.0, 1.045, 1.09, 1.135, 1.18, 1.225)[i]
            offers = sum(round(r["signed_public_slots_released"] * ramp) for r in classes)
            served = round(sum(r["independently_fulfilled_lower"] for r in classes) * ramp * plan.get("realized_fulfillment_multiplier", 1))
            purchased = sum(round(r["signed_public_slots_released"] * ramp) * contracts[r["asset_class"]]["cost_per_committed_slot"]
                            for r in classes) * plan.get("slot_cost_multiplier", 1)
            fees = round(served * scores[scope]["user_fee_if_any"])
            local = round(served * plan["field_share"])
            cash_for_field = local * (term["robot_field_cost"] if year >= plan["qualified_robot_year"] else term["manual_field_cost"])
            operations = plan["fixed"] * (.72 + .28 * ramp) * 1.018 ** i + served * plan["receipt_cost"] + cash_for_field
            startup = plan["capital"] * (.44, .37, .19)[i] if i < 3 else 0
            appropriation = round(purchased + operations * (1 + term["reserve"]) + startup)
            dedicated = round(plan["funding_2036"] * (.48 + .52 * ramp))
            records.append({
                "path": name, "year": year, "committed_offers": offers,
                "forecast_verified_fulfilled": served, "value_of_inventory_contracts": round(purchased),
                "field_attempts": local, "field_audit_cash": round(cash_for_field),
                "operating_cash_excluding_slot_contracts": round(operations),
                "startup_capital": round(startup), "uniform_fee_recovery": fees,
                "appropriation_needed_with_reserve": appropriation, "modeled_public_available": dedicated,
                "gap_after_public_and_uniform_fee_recovery": appropriation - dedicated - fees,
                "cost_for_each_fulfillment": round(appropriation / served, 2),
            })
        annual.extend(records)
        point = next(r for r in records if r["year"] == 2036)
        summary.append({
            **point,
            "ten_year_program_cost": sum(r["appropriation_needed_with_reserve"] for r in records),
            "ten_year_net_funding_gap": sum(r["gap_after_public_and_uniform_fee_recovery"] for r in records),
            "ten_year_present_cost": round(sum(r["appropriation_needed_with_reserve"]/(1 + term["rate"])**i
                                              for i, r in enumerate(records, 1))),
        })
    return annual, summary


def commissioning(config, audit):
    public = config["commissioning"]
    selection = [r for r in audit if r["case"] == public["central_provider"]]
    years = range(public["first_certified_year"], public["first_score_year"])
    target = sum(r["signed_public_slots_released"] for r in selection)
    for year, provisioned in zip(years, public["supplier_slots_each_year"], strict=True):
        yield {
            "capacity_year": year, "annual_commitments_secured_assumed_at_checkpoint": provisioned,
            "required_annual_signed_slots": target, "additional_signed_slots_needed": max(0, target-provisioned),
            "target_nonoutdoor_annual_signed_slots": sum(r["signed_public_slots_released"] for r in selection if r["outside_outdoor_recreation"]),
        }


def empirical_calculation():
    """Advisory commission provides booked count and two group no-show rates."""
    offered, booked = 235_817, 199_631
    for rate in (.19, .22):
        visitors = booked * (1-rate)
        recover = booked * rate * .50 * .80
        yield {
            "local_case": "Cadillac Summit Road 2021", "released": offered, "booked": booked,
            "assumed_no_show_for_all_bookings": rate, "estimated_used": round(visitors),
            "estimated_supply_utilization": round(visitors/offered, 6),
            "illustrative_additional_rebook_uses": round(recover),
            "assumed_rebook_utilization": round((visitors + recover)/offered, 6),
        }


def private(config):
    term, offer = config["term"], config["offer"]
    point = 2036 - term["first_year"] + 1
    annual, summaries = [], []
    for name, case in config["cases"].items():
        us, export = plan_account_sales(
            offer, case, point, active_target=config["high_target"] if name == "depicted_high" else None,
            robotics_delay=name == "robotics_delay"
        )
        rows = list(simulate(term, offer, case, us, export))
        annual.extend({"scenario": name, **r} for r in rows)
        now, end = rows[point-1], rows[-1]
        summaries.append({
            "scenario": name, "us_active_2036": now["us_active_end"], "export_active_2036": now["non_us_active_end"],
            "revenue_2036": now["revenue_us"] + now["revenue_non_us"], "cash_2036": now["cash_flow_before_tax_debt"],
            "ten_year_npv": end["npv_including_year_zero"], "peak_cash_deficit": end["peak_cash_deficit"],
        })
    return annual, summaries


def main():
    config = json.loads((HERE / "assumptions.json").read_text())
    in_kind = HERE.parent / "E-066-free-in-kind-baseline" / "assumptions.json"
    geography = json.loads(in_kind.read_text())["regions"]
    reach, supplied, outcomes = coverage(config, geography)
    public, summary = slots_and_funding(config, supplied, outcomes)
    vendor_annual, vendor_summary = private(config["vendor"])
    for name, rows in {
        "geographic_reach": reach, "asset_class_outcomes": supplied, "original_scores": outcomes,
        "policy_comparison": list(matched_allocation(config["rotation_simulation"])),
        "reservation_fixtures": list(reservation_fixtures()), "geographic_fixtures": list(geographic_fixtures()),
        "commissioning_slots": list(commissioning(config, supplied)),
        "acadia_usage_example": list(empirical_calculation()), "public_annual": public, "public_summary": summary,
        "vendor_annual": vendor_annual, "vendor_summary": vendor_summary,
    }.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)
    print("National mixed cases:", ", ".join(r["case"] for r in outcomes if r["top_scored_branch"] == "national_mixed"))


if __name__ == "__main__":
    main()
