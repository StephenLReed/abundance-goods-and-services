"""Replay E-114's market sizes, supplier contracts and independent operator cash."""

from csv import DictReader
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import operations

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE / "assumptions.json").read_text())
START, END, DISCOUNT, WC = (P[k] for k in ("program_start", "report_year", "discount_rate",
                                         "working_capital_fraction_of_revenue"))


def preopen(first, budget):
    years = list(range(START, first))
    weights = list(range(3, len(years) + 3))
    return [
        {"year": year, "cash_spend": round(budget * factor / sum(weights)), "receipts": 0}
        for year, factor in zip(years, weights, strict=True)
    ]


def full_cash(rows, development):
    cumulative = -sum(p["cash_spend"] for p in development)
    pv = -sum(p["cash_spend"] / (1 + DISCOUNT)**(p["year"] - START) for p in development)
    prior_working = 0
    peak = -cumulative
    for row in rows:
        working = row["receipts"] * WC
        net = row["receipts"] - row["cash_cost_before_working_capital"] - working + prior_working
        prior_working = working
        cumulative += net
        peak = max(peak, -cumulative)
        pv += net / (1 + DISCOUNT)**(row["year"] - START)
        yield {
            **row, "net_cash": round(net), "cumulative_cash": round(cumulative),
            "peak_financing_to_date": round(peak), "npv_at_2027": round(pv),
        }


def supplier_cash(spec, case, first, orders):
    us = export = 0
    accepted = []
    for year, (us_request, export_request) in enumerate(zip(*orders, strict=True), first):
        us, export = (round(value * (1 - case["churn"])) for value in (us, export))
        ready = year >= case["robot_year"]
        capacity = spec["qualified_delivery_limit"] if ready else spec["manual_delivery_limit"]
        new_us = min(us_request, capacity, spec["us_sam"] - us)
        new_export = min(export_request, capacity - new_us, spec["export_sam"] - export)
        us += new_us
        export += new_export
        accepted.append((new_us, new_export, capacity, ready))

    term = {**P, "first_year": first, "working_capital_fraction_of_revenue": 0}
    out = simulate(term, spec, case, [n[0] for n in accepted], [n[1] for n in accepted])
    for row, (new_us, new_export, capacity, ready) in zip(out, accepted, strict=True):
        installation = spec["price"] * case["price_multiplier"] * (new_us + new_export * spec["export_price_fraction"])
        physical = (new_us + new_export) * spec["qualified_delivery_cash" if ready else "manual_delivery_cash"]
        recurring = row["revenue_us"] + row["revenue_non_us"]
        expense = row["variable_cash_cost"] + row["fixed_cash_opex"] + row["ongoing_cash_capex"]
        yield {
            "year": row["calendar_year"], "qualified_physical_automation": ready, "implementation_limit": capacity,
            "new_us": new_us, "new_export": new_export, "us_active_end": row["us_active_end"],
            "export_active_end": row["non_us_active_end"], "one_time_setup_receipts": round(installation),
            "recurring_receipts": recurring, "implementation_cash": round(physical * case["cost_multiplier"]),
            "recurring_service_cash": expense, "receipts": round(installation + recurring),
            "cash_cost_before_working_capital": round(expense + physical * case["cost_multiplier"]),
        }


def route_orders(spec, case, years_before_2036, target):
    plan = spec["central_us_new"]
    if target:
        survivors = sum(amount * (1 - case["churn"]) ** (years_before_2036 - i)
                        for i, amount in enumerate(plan[:years_before_2036], 1))
        return [ceil(amount * target / survivors) for amount in plan]
    return [round(amount * case["new_account_multiplier"]) for amount in plan]


def operator_cash(spec, case, first, route_plan, high):
    active = 0
    flight_rate = spec["days"] * spec["daily_rotations_per_vehicle"] * spec["weather"] * spec["technical"]
    fill = min(.95, spec["central_fill"] * case["fill_multiplier"])
    fare = (spec["high_fare"] if high else spec["central_fare"]) * case["price_multiplier"]
    funded = spec["high_funded_fraction"] if high else 0
    units = spec["vehicles_per_pair"]
    for age, ask in enumerate(route_plan):
        year = first + age
        robots = year >= case["robot_year"]
        cap = spec["annual_qualified_new_pairs"] if robots else spec["annual_manual_new_pairs"]
        retained = round(active * (1 - case["churn"]))
        left = active - retained
        new = min(ask, cap, spec["addressable_us_pairs"] - retained)
        end = retained + new
        exposure = (active + end) / 2
        active = end
        vehicle_years = exposure * units
        legs = floor(flight_rate * vehicle_years)
        riders = floor(legs * spec["occupied_legs"] * spec["seats"] * fill)
        public_riders = round(riders * funded)
        private_riders = riders - public_riders
        variable = legs * spec["variable_per_rotation"]
        support = spec["annual_pair_overhead"] * exposure
        retained_field_fraction = .68 if robots else 1
        support *= 1 - spec["human_field_fraction_of_annual_pair_cost"] * (1 - retained_field_fraction)
        common = spec["first_year_common_opex"] * 1.045**age
        opex = variable + vehicle_years * spec["annual_per_vehicle"] + support + common
        capital = new * (units * spec["capital_per_vehicle"] + spec["site_cofinancing_per_pair"])
        # Conservative residual for retired service allocations. Site fit-out has no assumed recovery.
        residue = left * units * spec["capital_per_vehicle"] * .28
        # Sustaining fleet capital continues even when annual ownership churn rounds to zero.
        sustain = vehicle_years * spec["capital_per_vehicle"] / 12
        private_receipts = private_riders * fare
        public_receipts = public_riders * spec["public_rate"]
        weight = case["cost_multiplier"]
        yield {
            "year": year, "qualified_physical_automation": robots, "new_pairs_requested": ask,
            "qualified_new_pair_limit": cap, "new_pairs_opened": new, "existing_pairs_exited": left,
            "active_pairs_end": active, "vehicle_years_exposed": vehicle_years,
            "dispatched_legs": legs, "occupied_boardings": riders, "privately_funded_boardings": private_riders,
            "publicly_funded_boardings": public_riders, "private_receipts": round(private_receipts),
            "public_receipts": round(public_receipts), "new_fleet_and_site_capital": round(capital * weight),
            "sustaining_fleet_capital": round(sustain * weight), "fleet_redeployment_recovery": round(residue * weight),
            "operating_cash_cost": round(opex * weight), "receipts": round(private_receipts + public_receipts),
            "cash_cost_before_working_capital": round((opex + capital + sustain - residue) * weight),
            "cost_per_rider_excluding_growth_and_nonrecurring": round((opex + sustain) * weight / riders, 2) if riders else "",
        }


def at_2036(cash, pre):
    status = next((r for r in cash if r["year"] == END), {})
    pre_cost = next((r["cash_spend"] for r in pre if r["year"] == END), 0)
    return {
        "receipts_2036": status.get("receipts", 0),
        "cost_2036_before_working_capital": status.get("cash_cost_before_working_capital", 0) + pre_cost,
        "cash_2036": status.get("net_cash", 0) - pre_cost,
        "peak_financing": cash[-1]["peak_financing_to_date"], "paid_ten_year_npv_at_2027": cash[-1]["npv_at_2027"],
    }


def finance():
    layout = ("supplier_market", "supplier_summary", "supplier_ten_year_cash", "supplier_development",
              "operator_market", "operator_summary", "operator_ten_year_cash", "operator_development")
    data = {table: [] for table in layout}
    for name, spec in P["suppliers"].items():
        keys = ("unit", "annual_us_tam", "us_sam", "export_sam", "price", "annual_us_fee", "initial_investment")
        data["supplier_market"].append({
            "offer": name, **{k: spec[k] for k in keys},
            "annual_us_list_installation_tam": spec["annual_us_tam"] * spec["price"],
            "recurring_fee_serviceable_us_stock_ceiling": spec["us_sam"] * spec["annual_us_fee"],
        })
        for label, case in P["cases"].items():
            ids = {"offer": name, "case": label}
            first = spec["first_years"][label]
            target = spec["series_target"] if label.startswith("series_") else None
            plan = plan_account_sales(spec, case, END - first + 1, active_target=target)
            pre = preopen(first, spec["initial_investment"] * case["cost_multiplier"])
            paid = list(full_cash(supplier_cash(spec, case, first, plan), pre))
            year = next((r for r in paid if r["year"] == END), {})
            active = year.get("us_active_end", 0)
            data["supplier_summary"].append({
                **ids, "first_paid_year": first, "us_active_2036": active,
                "export_active_2036": year.get("export_active_end", 0), **at_2036(paid, pre),
                "2036_series_target": target or "", "series_gap": max(0, target - active) if target else "",
            })
            data["supplier_ten_year_cash"].extend({**ids, **r} for r in paid)
            data["supplier_development"].extend({**ids, **r} for r in pre)

    for name, spec in P["operators"].items():
        keys = ("addressable_us_pairs", "addressable_abroad_pairs", "annual_boardings_per_pair_tam", "central_fare")
        us_sam = spec["addressable_us_pairs"] * spec["annual_boardings_per_pair_tam"]
        data["operator_market"].append({
            "offer": name, **{k: spec[k] for k in keys},
            "annual_us_addressable_boardings": us_sam, "annual_us_nominal_gross_fare_ceiling": us_sam * spec["central_fare"],
            "annual_later_abroad_addressable_boardings": spec["addressable_abroad_pairs"] * spec["annual_boardings_per_pair_tam"],
        })
        for label, case in P["cases"].items():
            ids = {"offer": name, "case": label}
            first = spec["first_years"][label]
            high = label.startswith("series_")
            target = spec["series_target"] if high else None
            orders = route_orders(spec, case, END - first + 1, target)
            pre = preopen(first, spec["initial_investment"] * case["cost_multiplier"])
            paid = list(full_cash(operator_cash(spec, case, first, orders, high), pre))
            year = next((r for r in paid if r["year"] == END), {})
            active = year.get("active_pairs_end", 0)
            data["operator_summary"].append({
                **ids, "first_paid_year": first, "us_active_pairs_2036": active,
                "boardings_2036": year.get("occupied_boardings", 0),
                "steady_service_cost_per_boarding_2036": year.get("cost_per_rider_excluding_growth_and_nonrecurring", ""),
                **at_2036(paid, pre), "2036_series_target": target or "", "series_gap": max(0, target - active) if target else "",
            })
            data["operator_ten_year_cash"].extend({**ids, **r} for r in paid)
            data["operator_development"].extend({**ids, **r} for r in pre)
    return data


def finance_sensitivity(data):
    groups = {}
    for row in data["operator_ten_year_cash"]:
        groups.setdefault((row["offer"], row["case"]), []).append(row)
    for (name, label), rows in groups.items():
        previous = 0
        discounted_receipt_share = 0
        growth_capex_pv = 0
        for r in rows:
            z = (1 + DISCOUNT)**(r["year"] - START)
            incremental = r["occupied_boardings"]
            discounted_receipt_share += (incremental - WC * (incremental - previous)) / z
            growth_capex_pv += r["new_fleet_and_site_capital"] / z
            previous = incremental
        npv = rows[-1]["npv_at_2027"]
        yield {
            "offer": name, "case": label,
            "ten_paid_year_npv_as_modeled": npv,
            "constant_uplift_per_boarding_to_zero_npv_if_demand_unchanged": round(max(0, -npv / discounted_receipt_share), 2),
            "share_of_growth_capex_pv_to_be_paid_by_counterparty": round(max(0, -npv/growth_capex_pv), 3),
        }


def validation_budget():
    for work, qty, expense in (
        ("multimode independent four-pair collection with household weights", 4, 425000),
        ("two reference market authorities, independent site data and incident readiness", 2, 645000),
        ("paid ground and pad access linked field series under existing approvals", 2, 575000),
        ("operator-approved timing, load, reserve and binding data access", 3, 270000),
        ("pre-registration, privacy, independent scoring and midseason audit", 1, 650000),
        ("instrumented accessibility, seasonal holdout and survey nonresponse", 1, 920000),
    ):
        yield {"work_item": work, "units": qty, "cost_per_unit": expense, "total": qty * expense}


def linked_roster():
    path = HERE.parent / "E-113-pilotless-passenger-air-taxi" / "projections" / "series_access_backcast.csv"
    with path.open() as file:
        short_values = {int(row["year"]): row for row in DictReader(file)}
    rows = list(adoption.rollout())
    for idx, row in enumerate(rows):
        earlier = rows[idx-1] if idx else {}
        year = row["year"]
        upstream = short_values[year]
        assert row["e113_short_tail_ceiling_at_year_end"] == int(upstream["end_us_pilotless_tails"])
        yield {
            **row, "first_day_e114_short_tails_brought_forward": earlier.get("allocated_short_tails", 0),
            "first_day_e114_long_tails_brought_forward": earlier.get("separately_qualified_long_tails", 0),
            "first_day_gap_short_for_full_year_target": max(0, row["minimum_short_tails"] - earlier.get("allocated_short_tails", 0)),
            "first_day_gap_long_for_full_year_target": max(0, row["minimum_long_tails"] - earlier.get("separately_qualified_long_tails", 0)),
            "previous_year_released_sites_including_diversions": earlier.get(
                "released_sites_including_diversions_and_ordinary_routes_outside_majority_panel", 0),
            "earlier_e113_national_underwritten_short_boardings_same_year": int(upstream["conditional_boardings_on_paid_legs"]),
        }


def main():
    business = finance()
    tables = {
        "approved_forecast": list(adoption.forecast()), "market_reach_cases": list(adoption.reach()),
        "series_rollout_and_short_fleet_link": list(linked_roster()), "timed_flight_geometry": list(operations.stage_replay()),
        "fast_battery_sensitivity": list(operations.battery_replay()), "matching_doors_and_prices": list(operations.journey_replay()),
        "approved_majority_capacity_examples": list(operations.source_capacity()),
        "network_market_capacity_and_in_kind_funding": list(operations.network()),
        "national_diary_denominator_stress": list(operations.national_denominator_stress()),
        "acceptance_examples": [{"fixture": name, **row} for name, row in acceptance.examples().items()],
        "validation_budget": list(validation_budget()), "mode_survey_precision": list(operations.mode_survey_precision()), "operator_financing_sensitivity": list(finance_sensitivity(business)),
        **business,
    }
    for name, rows in tables.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)


if __name__ == "__main__":
    main()
