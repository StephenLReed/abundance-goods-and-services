#!/usr/bin/env python3
"""Replay signed handoff evidence, route economics and ten-year site cohorts."""
import json
import sys
from math import ceil, comb, floor, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, O = (A[key] for key in ("term", "source", "operations"))
CASES = {name: A["cases"].get(c.get("inherit"), {}) | c for name, c in A["cases"].items()}


def site_economics(offer_name, case_name, site_name):
    offer, case, site = A["offers"][offer_name], CASES[case_name], A["sites"][site_name]
    travel = offer["distance_m"] / O["speed_mps"] / 60
    one_way = travel + offer["wait_min"] + offer["handle_min"]
    cycle = one_way + travel * O["empty_return_travel_fraction"]
    planned = round(site["daily_requests"] * case["request_factor"])
    capacity = planned if offer.get("staffed") else floor(site["carts"] * O["site_minutes_per_robot_day"] / cycle)
    allowed = min(1, capacity / planned)
    effective = prod(min(0.999, max(0, rate + case["chain_add"])) for rate in offer["chain"]) * allowed
    capital = site["setup_cost_multiplier"] * (
        offer["install_billed"] * case["price"] + offer["buyer_extra_per_install"] * case["cost"]
    )
    floor_use = offer["internal_space_sqft"] * site["space_multiplier"]
    fees = offer["service_billed"] * case["price"] * site["setup_cost_multiplier"]
    annual_cost = capital * O["annualized_capital_share"] + floor_use * O["opportunity_cost_sqft"] + fees
    new_carts_capital = site["carts"] * O["external_site_robot_capital_per_cart"] if not offer.get("staffed") else 0
    potential_value = planned * O["service_days"] * O["buyer_value_per_scheduled_transfer"]
    n = G["minimum_scheduled"]
    threshold = ceil(n * G["minimum_pass_fraction"])
    tail = sum(comb(n, k) * effective**k * (1 - effective)**(n - k) for k in range(threshold, n + 1))
    return {
        "offer": offer_name, "case": case_name, "site": site_name, "daily_scheduled_requests": planned,
        "daily_handlers_capacity": capacity, "route_only_min": round(one_way, 4), "cycle_with_empty_return_min": round(cycle, 4),
        "modeled_timely_accepted_share": round(effective, 6),
        "with_all_three_features": int(offer["core"]), "hypothetical_100_request_pass_probability": round(tail, 5),
        "buyer_total_initial_install": round(capital), "buyer_allocated_space_sqft": round(floor_use, 2),
        "buyer_recurring_and_annualized_cost": round(annual_cost), "buyer_additional_cart_capex_if_greenfield": new_carts_capital,
        "incremental_value_assuming_1_50_net_per_request": round(potential_value - annual_cost),
        "daily_calls_for_buyer_parity_at_1_50": round(annual_cost / (O["service_days"] * O["buyer_value_per_scheduled_transfer"]), 2),
        "yearly_potential_value_at_nominal_mission_cadence": round(potential_value),
        "buyer_value_after_modeled_completion_adjustment": round(potential_value * min(1, effective / G["minimum_pass_fraction"]) - annual_cost)
    }


def rollout(offer_name, case_name, sites):
    offer, case = A["offers"][offer_name], CASES[case_name]
    new_curve = offer["high_new"] if case_name.startswith("depicted") else offer["central_new"]
    sale = sites[offer_name, case_name, "nonresidential"]
    home = sites[offer_name, case_name, "residential_complex"]
    support_year = O["robot_prep_qualified_year"] + case.get("delay", False) * O["physical_delay_years"]
    customers = residential = wc = 0
    cumulative = npv = -offer["startup_capex"]
    peak = -cumulative
    records = []
    for index, planned in enumerate(new_curve):
        year = T["first_year"] + index
        delayed = O["robot_prep_qualified_year"] <= year < support_year
        qualified = year >= support_year
        new = round(planned * case["scale"] * (O["delayed_output_fraction"] if delayed else 1))
        renewed = round(customers * case["renewal"])
        eligible_residences = round(residential * case["renewal"])
        residential = eligible_residences + round(new * case["residential_share"])
        customers = renewed + new
        operating_avg = renewed + new / 2
        installation_hours = offer["install_hours_qualified" if qualified else "install_hours_staffed"]
        work_factor = 1 - case["residential_share"] * (1 - A["sites"]["residential_complex"]["setup_cost_multiplier"])
        revenue = case["price"] * (new * offer["install_billed"] + operating_avg * offer["service_billed"]) * work_factor
        cash_opex = case["cost"] * (new * (offer["fixed_install_items"] + installation_hours * O["cost_per_site_hour"])
                    + operating_avg * offer["annual_support_cost"]) * work_factor + offer["base_opex"]
        change_wc = revenue * T["receivables_share"] - wc
        wc += change_wc
        cash = revenue - cash_opex - change_wc
        cumulative += cash
        npv += cash / (1 + T["real_discount"])**(index + 1)
        peak = max(peak, -cumulative)
        residential_can = home["modeled_timely_accepted_share"] >= G["minimum_pass_fraction"]
        institutional_can = sale["modeled_timely_accepted_share"] >= G["minimum_pass_fraction"]
        if delayed:
            residential_can = residential_can and home["modeled_timely_accepted_share"] >= 0.925
            institutional_can = institutional_can and sale["modeled_timely_accepted_share"] >= 0.925
        site_candidates = (eligible_residences * residential_can + (renewed - eligible_residences) * institutional_can) if offer["core"] else 0
        records.append({
            "offer": offer_name, "case": case_name, "year": year, "new_paid_buildings": new, "active_site_contracts": customers,
            "active_residential_contracts": residential, "staffed_or_robot_supported_install_labor_hours": new * installation_hours,
            "modeled_core_site_candidates": site_candidates,
            "modeled_residential_candidates_strict": eligible_residences if case.get("all_rooms_packaged") and residential_can and offer["core"] else 0,
            "modeled_nonresidential_candidates_strict": renewed - eligible_residences if case.get("all_rooms_packaged") and institutional_can and offer["core"] else 0,
            "revenue": round(revenue), "cash_opex": round(cash_opex),
            "initial_capital": offer["startup_capex"] if not index else 0, "cash": round(cash - (offer["startup_capex"] if not index else 0)),
            "npv_to_date": round(npv), "peak_sponsor_funding": round(peak)
        })
        assert 0 <= site_candidates <= customers and 0 <= residential <= customers
    return records


def evidence_fixture():
    """Synthetic accepted-handoff ledger showing where downstream dock evidence matters."""
    rows = []
    n = G["minimum_scheduled"]
    for index in range(n):
        day = index * G["days"] // n + 1
        trip = index + 1
        dispatch = index // 4 + 1
        passage = trip != 5
        sensor = trip not in (11, 50)
        dock_cycle = dispatch != 7
        on_time = trip not in (21, 78)
        rows.append({
            "scheduled_trip": f"FIXTURE-{trip:03d}", "day": day, "thirty_day_block": (day - 1) // 30 + 1,
            "dispatch_id": f"EXAMPLE-{dispatch:02d}", "dedicated_passage": int(passage),
            "overhead_assistance_observed": int(sensor), "verified_recharge_and_dispatch_link": int(dock_cycle),
            "on_time_handoff_observed": int(on_time), "accepted_for_score": int(passage and sensor and dock_cycle and on_time),
            "data_kind": "synthetic"
        })
    assert sum(row["accepted_for_score"] for row in rows) == 91
    assert {row["thirty_day_block"] for row in rows} == set(range(1, G["blocks"] + 1))
    return rows


def main():
    sites = {(name, case, site): site_economics(name, case, site) for name in A["offers"] for case in CASES for site in A["sites"]}
    annual = {(name, case): rollout(name, case, sites) for name in A["offers"] for case in CASES}
    lines = [
        "# E-150 replay", "", "Cash in real 2026 USD. Simulated operating rates and a synthetic ledger exercise the attribution and cost model.", "",
        "| Offer | Case | Active sites in 2036 | Integrated planning candidates | Revenue $m | Ten-year NPV $m | Peak sponsor cash $m |",
        "|---|---|---:|---:|---:|---:|---:|"
    ]
    for rows in annual.values():
        y = rows[-1]
        assert y["year"] == G["target_year"]
        lines.append(f"| {y['offer']} | {y['case']} | {y['active_site_contracts']:,} | {y['modeled_core_site_candidates']:,} | "
                     f"{y['revenue']/1e6:.2f} | {y['npv_to_date']/1e6:.2f} | {y['peak_sponsor_funding']/1e6:.2f} |")
    high = [annual[name, "depicted_high"][-1] for name in A["offers"] if A["offers"][name]["core"]]
    assert all(row["modeled_core_site_candidates"] >= G["min_independent_sites"] for row in high)
    assert all(row["modeled_residential_candidates_strict"] >= 1 and row["modeled_nonresidential_candidates_strict"] >= 1 for row in high)
    market = A["market"]
    eligible = market["u_s_nonres_buildings_2018"] * market["stock_fit_fraction"]
    annual_flow = eligible * market["eligible_stock_annual_renewal"]
    price = A["offers"]["integrated_occupied_retrofit"]["install_billed"]
    new = market["u_s_2010_2018_built_stock"] / market["years_in_construction_band"] * market["new_stock_fit_fraction"]
    new_price = A["offers"]["integrated_new_building"]["install_billed"]
    lines.extend([
        "", f"New-build TAM proxy is {new:,.0f} annual sites or ${new * new_price / 1e6:.2f}m in installations "
        f"with {new * market['initial_regional_share']:,.0f} initially serviceable annual sites.",
        "", f"Nonresidential retrofit stock TAM proxy is {eligible:,.0f} screened buildings or ${eligible * price/1e9:.2f}bn for one installation each. "
        f"At a {market['eligible_stock_annual_renewal']:.1%} annual renewal opportunity, initial reachable SAM is "
        f"{annual_flow*market['initial_regional_share']:,.0f} annual sites or ${annual_flow*market['initial_regional_share']*price/1e6:.2f}m in install revenue.",
        "", "The high plan reserves one prospective residential and one nonresidential all-room site and separate candidates for two paid new buildings and two paid retrofits. "
        "Each paid, occupied building needs independent observation of 100 original requests and all three integrated features.",
        "", "The synthetic fixture accepts 91 of 100 original requests. One missing dock-cycle record invalidates four otherwise scheduled requests. "
        "No evidence here establishes an observed operator or incident.", ""
    ])
    write_rows(HERE / "projections/annual.csv", [row for records in annual.values() for row in records])
    write_rows(HERE / "projections/routes.csv", list(sites.values()))
    write_rows(HERE / "projections/example_handoffs.csv", evidence_fixture())
    (HERE / "projections/summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
