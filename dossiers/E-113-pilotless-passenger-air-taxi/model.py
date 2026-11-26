"""Write auditable operation, gross-capacity and discounted cash tables."""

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
START = P["program_start"]
END = P["report_year"]
DISCOUNT = P["discount_rate"]
WC = P["working_capital_fraction_of_revenue"]


def supplier_capacity(offer, case, first, requests):
    us = export = tool_slots = 0
    for year, (us_request, export_request) in enumerate(zip(*requests, strict=True), first):
        us = round(us * (1 - case["churn"]))
        export = round(export * (1 - case["churn"]))
        ready = year >= case["robot_year"]
        capacity, hours = offer["qualified_capacity"] if ready else offer["manual_capacity"]
        hours_new = offer["robot_hours_new"] if ready else offer["hours_new"]
        retained_hours = (us + export) * offer["hours_retained"]
        free = max(0, min(floor(capacity * case["yield"]), (hours - retained_hours) // hours_new))
        new_us = min(us_request, free, offer["us_sam"] - us)
        new_export = min(export_request, free - new_us, offer["export_sam"] - export)
        delivered = new_us + new_export
        inputs = ceil(delivered / case["yield"])
        new_tools = max(0, inputs - offer["manual_capacity"][0] - tool_slots)
        tool_slots += new_tools
        us += new_us
        export += new_export
        assert inputs <= capacity and retained_hours + delivered * hours_new <= hours
        yield {
            "year": year, "qualified_physical_automation": ready, "requested_us": us_request,
            "requested_export": export_request, "new_us": new_us, "new_export": new_export,
            "inputs_started": inputs, "input_capacity": capacity,
            "field_hours_used": retained_hours + delivered * hours_new, "field_hours_available": hours,
            "additional_tool_slots": new_tools,
        }


def preauthority(first_year, spending):
    years = list(range(START, first_year))
    weights = list(range(3, len(years) + 3))
    return [
        {"year": year, "development_cash": round(spending * weight / sum(weights)), "earned_receipts": 0}
        for year, weight in zip(years, weights, strict=True)
    ]


def initial_cash(spending):
    deficit = sum(r["development_cash"] for r in spending)
    pv = sum(r["development_cash"] / (1 + DISCOUNT)**(r["year"] - START) for r in spending)
    return -deficit, -pv, deficit


def supplier_cash(offer, case, first, caps, pre):
    cumulative, present, peak = initial_cash(pre)
    term = {**P, "first_year": first, "working_capital_fraction_of_revenue": 0}
    volumes = ([r["new_us"] for r in caps], [r["new_export"] for r in caps])
    prior_wc = 0
    for r, cap in zip(simulate(term, offer, case, *volumes), caps, strict=True):
        k = case["cost_multiplier"]
        hardware = offer["price"] * case["price_multiplier"] * (
            cap["new_us"] + cap["new_export"] * offer["export_price_fraction"]
        )
        labor = offer["qualified_assembly"] if cap["qualified_physical_automation"] else offer["manual_assembly"]
        direct = cap["inputs_started"] * (offer["materials"] + labor) * k
        field = (cap["new_us"] + cap["new_export"]) * offer["site_delivery"] * k
        tooling = offer["extra_slot_cost"] * cap["additional_tool_slots"] * k
        receipts = hardware + r["revenue_us"] + r["revenue_non_us"]
        outlay = direct + field + tooling + r["variable_cash_cost"] + r["fixed_cash_opex"] + r["ongoing_cash_capex"]
        working = receipts * WC
        net = receipts - outlay - working + prior_wc
        prior_wc = working
        cumulative += net
        present += net / (1 + DISCOUNT)**(cap["year"] - START)
        peak = max(peak, -cumulative)
        yield {
            "year": cap["year"], "us_supported_equipment_or_accounts": r["us_active_end"],
            "international_supported_equipment_or_accounts": r["non_us_active_end"],
            "hardware_installation": round(hardware), "support_receipts": r["revenue_us"] + r["revenue_non_us"],
            "factory_inputs_and_labor": round(direct), "commissioning": round(field), "tooling": round(tooling),
            "support_and_fixed_opex": r["variable_cash_cost"] + r["fixed_cash_opex"], "support_capex": r["ongoing_cash_capex"],
            "total_receipts": round(receipts), "total_cash_cost_before_wc": round(outlay), "net_cash": round(net),
            "cumulative_cash": round(cumulative), "peak_cash_required": round(peak), "npv_at_2027": round(present),
        }


def at_report(rows, pre):
    r = next((r for r in rows if r["year"] == END), {})
    cost = next((r["development_cash"] for r in pre if r["year"] == END), 0)
    return {
        "receipts_2036": r.get("total_receipts", 0),
        "spend_2036_before_wc": r.get("total_cash_cost_before_wc", 0) + cost,
        "net_cash_2036": r.get("net_cash", 0) - cost,
        "full_program_peak_cash_required": rows[-1]["peak_cash_required"],
        "ten_operating_year_npv": rows[-1]["npv_at_2027"],
    }


def supplier_tables():
    data = {key: [] for key in ("market_terms", "supplier_summary", "ten_paid_years", "supply_capacity", "preauthority_spending")}
    keys = "unit annual_us_tam us_sam export_sam price annual_us_fee initial_investment".split()
    for name, offer in P["offers"].items():
        data["market_terms"].append({
            "offer": name, **{key: offer[key] for key in keys},
            "annual_installation_revenue_opportunity": offer["annual_us_tam"] * offer["price"],
            "full_us_service_stock_revenue_ceiling": offer["us_sam"] * offer["annual_us_fee"],
        })
        for label, case in P["cases"].items():
            first = offer["first_by_case"][label]
            ids = {"offer": name, "case": label}
            target = offer["series_target"] if label.startswith("series_") else None
            orders = plan_account_sales(offer, case, END - first + 1, active_target=target)
            caps = list(supplier_capacity(offer, case, first, orders))
            pre = preauthority(first, offer["initial_investment"] * case["cost_multiplier"])
            cash = list(supplier_cash(offer, case, first, caps, pre))
            for table, rows in (("ten_paid_years", cash), ("supply_capacity", caps), ("preauthority_spending", pre)):
                data[table].extend({**ids, **row} for row in rows)
            r = next((row for row in cash if row["year"] == END), {})
            active = r.get("us_supported_equipment_or_accounts", 0)
            data["supplier_summary"].append({
                **ids, "first_paid_year": first, "us_active_2036": active,
                "international_active_2036": r.get("international_supported_equipment_or_accounts", 0),
                **at_report(cash, pre), "series_target": target or "",
                "series_target_gap": max(0, target - active) if target else "",
            })
    return data


def operator_cash(kind, case, first, utilization, fare, new_tails, new_sites, funded_share, pre, high):
    util = operations.UTILIZATION[utilization]
    days, _, _, _, occupancy, fill = util
    departures, _ = operations.leg_rate(util)
    pilotless = kind == "pilotless"
    product = P["offers"]["partner_pilotless_airframe_and_continued_airworthiness" if pilotless
                          else "partner_piloted_battery_aircraft"]
    seats = 5 if pilotless else 4
    tails = sites = prior_wc = 0
    cumulative, present, peak = initial_cash(pre)
    for index, (tail_order, site_order) in enumerate(zip(new_tails, new_sites, strict=True)):
        year = first + index
        retained = round(tails * (1 - case["churn"]))
        robots = year >= case["robot_year"]
        sites_opened = min(site_order, 30 if robots else 9)
        sites += sites_opened
        capacity = (120 if robots else 27) if pilotless else (120 if robots else 36)
        received = min(tail_order, capacity, max(0, sites * (5 if high else 3) - retained))
        next_tails = retained + received
        tail_years = (tails + next_tails) / 2
        tails = next_tails
        circuit_limit = sites * days * 10 * (8 if high else 5) * .70 / 2
        dispatched = floor(min(tail_years * departures, circuit_limit))
        funded_legs = floor(dispatched * occupancy * funded_share)
        private_legs = floor(dispatched * occupancy) - funded_legs
        private_riders = round(private_legs * seats * fill)
        funded_riders = round(funded_legs * seats * fill)
        receipts = private_riders * fare + funded_riders * 180
        fleet = received * product["price"] * case["price_multiplier"]
        stations = sites_opened * (850000 if high else 1150000)
        crew = (115000 if high else 270000) if pilotless else 310000
        fixed = tail_years * (crew + product["annual_us_fee"] * case["price_multiplier"] + 143000) + 4000000
        flight_cost = dispatched * (190 + operations.trip_energy(40) * .20 / .91)
        site_cost = sites * 95000
        gross_cost = fleet + stations + (fixed + flight_cost + site_cost) * case["cost_multiplier"]
        working = receipts * WC
        net = receipts - gross_cost - working + prior_wc
        prior_wc = working
        cumulative += net
        peak = max(peak, -cumulative)
        present += net / (1 + DISCOUNT)**(year - START)
        yield {
            "year": year, "tail_orders": tail_order, "sites_requested": site_order,
            "qualified_physical_automation": robots, "new_tails_accepted": received, "year_end_active_tails": tails,
            "year_end_qualified_sites": sites, "tail_years_available": tail_years,
            "site_dispatched_leg_cap": floor(circuit_limit), "all_dispatched_legs": dispatched,
            "payer_carrying_unique_flights_proxy": private_legs, "funded_only_unique_flights_proxy": funded_legs,
            "independently_paying_boardings": private_riders, "zero_fare_funded_boardings": funded_riders,
            "rider_receipts": round(private_riders * fare), "funded_receipts": funded_riders * 180,
            "total_receipts": round(receipts), "aircraft_capex": round(fleet), "site_share_capex": round(stations),
            "operator_fixed_cash_before_cost_multiplier": round(fixed), "flight_cash_before_cost_multiplier": round(flight_cost),
            "site_opex_before_cost_multiplier": round(site_cost), "total_cash_cost_before_wc": round(gross_cost),
            "net_cash": round(net), "cumulative_cash": round(cumulative),
            "peak_cash_required": round(peak), "npv_at_2027": round(present),
        }


def operator_tables():
    data = {key: [] for key in ("operator_ten_year_cash", "operator_preauthority_spending", "operator_summary")}
    central_tails = (3, 4, 7, 11, 16, 22, 28, 37, 44, 52)
    central_sites = (3, 2, 2, 3, 4, 5, 6, 7, 8, 9)
    high_tails = (4, 8, 14, 22, 34, 51, 65, 81, 96, 120)
    high_sites = (4, 3, 4, 5, 8, 12, 14, 18, 24, 30)
    for label, case in P["cases"].items():
        high = label.startswith("series_")
        weak = label == "late_authority_and_weak_orders"
        slow = label == "base" or weak
        for kind in ("pilotless", "piloted"):
            starts = P["offers"]["partner_pilotless_airframe_and_continued_airworthiness" if kind == "pilotless"
                                 else "partner_piloted_battery_aircraft"]["first_by_case"]
            first = starts[label]
            scale = .37 if weak else .55 if slow else 1
            recruits = high_tails if high else tuple(max(1, round(v * scale)) for v in central_tails)
            sites = high_sites if high else tuple(max(1, round(v * scale)) for v in central_sites)
            pre = preauthority(first, (46000000 if kind == "pilotless" else 22000000) * case["cost_multiplier"])
            util = "series_network" if high else "low" if slow else "mature_reference"
            fare = 225 if high else 309 if weak else 385 if slow else 365
            share = .65 if high else 0
            cash = list(operator_cash(kind, case, first, util, fare, recruits, sites, share, pre, high))
            ids = {"embodiment": kind, "case": label}
            data["operator_ten_year_cash"].extend({**ids, **r} for r in cash)
            data["operator_preauthority_spending"].extend({**ids, **r} for r in pre)
            year = next((r for r in cash if r["year"] == END), {})
            data["operator_summary"].append({
                **ids, "first_paid_year": first, "fare": fare, "funded_boarding_share": share,
                "active_tails_2036": year.get("year_end_active_tails", 0),
                "qualified_sites_2036": year.get("year_end_qualified_sites", 0),
                "passenger_paid_flights_2036_proxy": year.get("payer_carrying_unique_flights_proxy", 0),
                **at_report(cash, pre),
            })
    return data


def qualification_budget():
    lines = (
        ("agency preapplication, independent evidence plan and applicant data access", 6, 1200000),
        ("production-representative instrumented aircraft and conformity inspection", 4, 3800000),
        ("formal independent representative safety and compliance work packages", 17, 950000),
        ("three prototype and independently operated field sites, access excluded", 3, 2850000),
        ("ground center validated monitoring, redundancy and training", 2, 5200000),
        ("normal-route corridor, community, evacuation and supported operation trials", 8, 870000),
        ("cost reserve on site and conformity integration", 1, 11800000),
    )
    for label, quantity, unit in lines:
        yield {"validation_packet": label, "quantity": quantity, "unit_usd": unit, "total_usd": quantity * unit}


def main():
    tables = {
        "approved_forecast": list(adoption.forecast()), "deployment_scenarios": list(adoption.reach()),
        "series_access_backcast": list(adoption.series_backcast()), "energy_and_grid": list(operations.energy()),
        "airline_unit_economics": list(operations.airline_units()), "site_turn_limits": list(operations.site_capacity()),
        "validation_budget": list(qualification_budget()),
        "matched_alternatives": list(operations.matched_alternatives()),
        "original_ledger_examples": [{"case": k, **v} for k, v in acceptance.examples().items()],
        **supplier_tables(), **operator_tables(),
    }
    for key, rows in tables.items():
        write_rows(HERE / "projections" / f"{key}.csv", rows)


if __name__ == "__main__":
    main()
