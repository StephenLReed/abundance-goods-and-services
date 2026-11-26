#!/usr/bin/env python3
"""Replay shared ranch land operation and incremental cash in real 2026 dollars."""
import csv
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORTFOLIO = HERE.parents[1] / "portfolio"
sys.path.insert(0, str(PORTFOLIO))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T = A["term"]
TEST = A["source_test"]
LAND = A["land"]
OPS = A["operations"]
UPSTREAM = next(HERE.parent.glob("E-099-*/projections/annual.csv"))
CASES = {
    name: A["cases"].get(case.get("inherit"), {}) | case
    for name, case in A["cases"].items()
}


def load_field():
    with UPSTREAM.open() as exported:
        return {
            (row["case"], int(row["calendar_year"])): float(row["year_end_gw_dc"])
            for row in csv.DictReader(exported)
            if row["offer"] == "compact"
        }


def simulate(offer_name, case_name, field):
    offer = A["offers"][offer_name]
    case = CASES[case_name]
    rows = []
    ready = 0
    receivables = 0
    cumulative_cash = 0
    peak_need = 0
    npv = 0
    for step in range(T["years"]):
        year = T["first_year"] + step
        gw = field[case["field"], year]
        block_acres = gw * 1000 / LAND["direct_mw_dc_per_acre"]
        floor = max(TEST["minimum_acres"], math.ceil(TEST["grazed_share"] * block_acres))
        requested = (
            round(case["grazed_share"][step] * block_acres)
            if "grazed_share" in case else case["grazed_acres"][step]
        )
        if "grazed_share" in case and not offer["in_row"] and year in (2035, 2036):
            requested = max(requested, floor)
        ready_target = math.ceil(requested / LAND["coverage_of_ready_acres"])
        robot_ready = year >= OPS["first_robot_year"] + OPS["delay_years"] * case.get("delay", False)
        new_ready = max(0, ready_target - ready)
        if case.get("delay") and OPS["first_robot_year"] <= year < OPS["first_robot_year"] + OPS["delay_years"]:
            new_ready = math.floor(new_ready * OPS["delay_readiness_multiplier"])
        ready += new_ready
        cut = min(block_acres, ready) if offer["in_row"] else ready
        grazed = min(requested, math.floor(cut * LAND["coverage_of_ready_acres"] * case["coverage"]))
        verified_floor_plan = grazed >= floor and case["blocks"][step] >= TEST["minimum_blocks"]
        revenue = case["price"] * (
            grazed * offer["annual_price"] + new_ready * offer["mobilization_fee_per_ready_acre"]
        )
        physical = offer["annual_physical_robot" if robot_ready else "annual_physical_staffed"]
        operating_cost = case["cost"] * (
            offer["minimum_opex"] + new_ready * offer["mobilization_cost_per_ready_acre"]
            + grazed * (physical + offer["annual_other"])
        )
        capital = new_ready * offer["ready_capex_per_acre"] * case["cost"]
        operator_capital = capital * offer["operator_capex_share"] + (offer["startup"] if not step else 0)
        buyer_capital = capital * (1 - offer["operator_capex_share"])
        buyer_repeat = ready * offer["buyer_area_om"] + grazed * offer.get("conventional_tracker_om_per_matched_acre", 0)
        new_receivables = revenue * T["receivables_share"]
        cash = revenue - operating_cost - operator_capital - (new_receivables - receivables)
        receivables = new_receivables
        cumulative_cash += cash
        peak_need = max(peak_need, -cumulative_cash)
        npv += cash / (1 + T["real_discount"]) ** (step + 1)
        sheep_days = grazed * OPS["sheep_days_per_acre"]
        productivity = A["staffed_productivity"]["acres_per_field_fte_with_robot_support" if robot_ready else "acres_per_field_fte_staffed"]
        rows.append({
            "offer": offer_name, "case": case_name, "year": year, "compact_gw_dc": gw,
            "direct_block_acres": round(block_acres), "observed_acre_floor": floor,
            "new_ready_acres": new_ready, "ready_acres": ready, "in_row_grazed_acres": grazed if offer["in_row"] else 0,
            "external_grazed_acres": grazed if not offer["in_row"] else 0, "scheduled_blocks": case["blocks"][step],
            "season_area_block_gate_modeled": int(verified_floor_plan),
            "sheep_days": sheep_days, "average_concurrent_sheep": round(sheep_days / OPS["season_days"]),
            "drinking_water_gal": round(sheep_days * OPS["drinking_gallons_per_sheep_day"]),
            "field_fte_equivalent": math.ceil(grazed / productivity),
            "licensed_approvals_stay_required": 1, "physical_robot_qualified_assumed": int(robot_ready),
            "revenue": round(revenue), "cash_opex": round(operating_cost), "operator_capital": round(operator_capital),
            "annual_cash": round(cash), "ending_receivables": round(receivables),
            "cumulative_cash": round(cumulative_cash), "peak_deficit": round(peak_need), "npv_cash_to_date": round(npv),
            "buyer_capital": round(buyer_capital), "buyer_recurrent_internal_opex": round(buyer_repeat),
            "buyer_total_service_and_site_cost": round(buyer_capital + buyer_repeat + revenue)
        })
    return rows


def checks_and_summary(results):
    lines = [
        "# E-103 replay", "", "Cash is in real 2026 USD. Adoption is scheduled and conditional.", "",
        "| Offer | Case | 2036 GW-DC | 2035 grazed / required ac | 2036 grazed / required ac | Joint operating screen | 2036 customer service revenue $m | 2036 buyer all-in $m | 10-year operator NPV $m | Peak operator funding $m |",
        "|---|---|---:|---:|---:|---|---:|---:|---:|---:|",
    ]
    for (offer, case), rows in results.items():
        plan = CASES[case]
        previous, current = (row for row in rows if row["year"] in (2035, 2036))
        in_row = A["offers"][offer]["in_row"]
        acres_column = "in_row_grazed_acres" if in_row else "external_grazed_acres"
        floors_pass = previous["season_area_block_gate_modeled"] and current["season_area_block_gate_modeled"]
        mineral_pass = (
            plan["continuing_wells"] >= TEST["continuing_wells"] and plan["leases"] >= TEST["leases"]
            and plan["months"] >= TEST["months_per_lease"]
        )
        gate = "fails"
        if floors_pass and mineral_pass and current["compact_gw_dc"] >= TEST["minimum_gw"]:
            gate = "three-way" if in_row else "partitioned only"
            if current["compact_gw_dc"] >= TEST["full_gw"]:
                gate += " at full scale"
        last = rows[-1]
        lines.append(
            f"| {offer} | {case} | {current['compact_gw_dc']:,.2f} | "
            f"{previous[acres_column]:,} / {previous['observed_acre_floor']:,} | "
            f"{current[acres_column]:,} / {current['observed_acre_floor']:,} | {gate} | "
            f"{current['revenue']/1e6:,.2f} | {current['buyer_total_service_and_site_cost']/1e6:,.2f} | "
            f"{last['npv_cash_to_date']/1e6:,.2f} | {last['peak_deficit']/1e6:,.2f} |"
        )
        assert all(row["in_row_grazed_acres"] <= row["direct_block_acres"] + 1 for row in rows)
        assert all(row["season_area_block_gate_modeled"] in (0, 1) for row in rows)
    high = results["ranch_cooperative", "depicted_high"][-2]
    assert high["year"] == 2036 and high["compact_gw_dc"] == TEST["target_gw"]
    assert high["in_row_grazed_acres"] >= high["observed_acre_floor"]
    assert results["ranch_cooperative", "central"][-2]["season_area_block_gate_modeled"] == 0
    low, middle, upper = [math.floor(y * OPS["forage_harvest_fraction"] / OPS["dry_feed_pounds_per_day"] * high["in_row_grazed_acres"] / OPS["season_days"]) for y in OPS["dry_pounds_per_acre_stress"]]
    market = A["market"]
    lines.extend([
        "", f"High cooperative in 2036: {high['in_row_grazed_acres']:,} grazed acres, "
        f"{high['sheep_days']:,} sheep-days, {high['average_concurrent_sheep']:,} seasonal average sheep, "
        f"{high['drinking_water_gal']:,} gallons of animal drinking water, and {high['field_fte_equivalent']} field FTE equivalents.",
        "", f"Forage-only seasonal head capacity under uniform 200/600/1,200 lb dry matter per acre is {low:,} / {middle:,} / {upper:,} at 30% use. "
        "The low case is below the high-case demand. Each site requires separate forage, water and monthly peak planning.",
        "", f"Observed-area TAM proxy at the modeled mean service price: ${market['us_solar_grazed_reference_acres'] * market['price_per_acre_year']/1e6:.2f} million annually. "
        f"Initial Texas serviceable proxy: {round(market['texas_solar_grazed_reference_acres'] * market['texas_initial_serviceable_fraction']):,} acres "
        f"and ${market['texas_solar_grazed_reference_acres'] * market['texas_initial_serviceable_fraction'] * market['price_per_acre_year']/1e6:.2f} million annually.",
        "", "Joint operating screens presume independent confirmation of the compact boundary, two-season records, individual active wells, lease months and access. "
        "They describe what the scenario delivers when those assumptions hold.", ""
    ])
    return "\n".join(lines)


def main():
    field = load_field()
    results = {(offer, case): simulate(offer, case, field) for offer in A["offers"] for case in CASES}
    summary = checks_and_summary(results)
    write_rows(HERE / "projections" / "annual.csv", [row for rows in results.values() for row in rows])
    (HERE / "projections" / "summary.md").write_text(summary)


if __name__ == "__main__":
    main()
