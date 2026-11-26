#!/usr/bin/env python3
"""Replay network capacity, single- and multi-leg cohorts, contracts and infrastructure cash."""
import json
import sys
from math import ceil, floor, pi, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, E = (A[k] for k in ("term", "source", "engineering"))
CASES = {name: A["cases"].get(c.get("inherit"), {}) | c for name, c in A["cases"].items()}


def rate(values, addition=0):
    return prod(min(0.998, max(0, p + addition)) for p in values)


def route(name, case):
    offer = A["offers"][name]
    joined = offer["operating_class"] == "joined"
    cap = offer["locker_banks"] * E["locker_slots"] * E["mean_occupancy"] / case["dwell"] if offer["locker_banks"] else float("inf")
    scheduled = offer["eligible_cart_calls_day"] * case["requests_scale"]
    load_share = min(1, cap / scheduled)
    current = offer["conditional_legs"]
    quality = rate(current[:2] if not joined else (current[0], current[-1]), case["leg_add"]) * load_share
    four_leg = 0
    if joined:
        qualified = case.get("route_handoff_qualified")
        four_leg = (rate(offer["qualified_four_leg_chain"]) if qualified else rate(current, case["leg_add"])) * load_share
        fraction = offer["share_four_leg_orders"]
        assert fraction <= E["daily_shared_grocery_route_max_fraction"]
        quality = (1 - fraction) * quality + fraction * four_leg
    return scheduled, load_share, quality, four_leg


def simulate(name, case_name):
    spec, case = A["offers"][name], CASES[case_name]
    exact = spec["operating_class"] == "joined"
    start = T["first_year"]
    ready = E["support_readiness_year"] + E["robotics_delay_years"] * case.get("delay", False)
    calls, cap, good, four_leg = route(name, case)
    schedule = spec["high_build" if case_name.startswith("depicted") else "central_build"]
    installations = [round(q * (1 if exact else case["scale"])) for q in schedule]
    if exact and (case_name in ("base", "downside")):
        installations = [0 for _ in installations]
    if exact and case.get("delay"):
        installations = [0] + installations[:-1]
    lag = spec["commission_lag_years"]
    wc = active = 0
    cumulative = npv = -spec["site_setup"]
    peak = -cumulative
    output = []
    for index in range(T["years"]):
        year = start + index
        retained = active if exact else round(active * case["paid_retention"])
        new = installations[index - lag] if index >= lag else 0
        active = retained + new
        avg_active = retained + new * 0.50
        affected = E["support_readiness_year"] <= year < ready
        offered = round(avg_active * calls * T["workdays"] * (E["affected_throughput_fraction"] if affected else 1))
        accepted = round(offered * good)
        original_joined = round(offered * spec["share_four_leg_orders"]) if exact else 0
        accepted_joined = round(original_joined * four_leg)
        minutes = spec["qualified_site_minutes" if year >= ready else "supervised_site_minutes_per_scheduled"]
        labor_cost = offered * minutes * E["loaded_staff_hour"] / 60
        provider = case["price"] * (accepted * spec["price_per_accepted_order"] + avg_active * spec["availability_contract_annual"])
        opex = case["cost"] * (avg_active * spec["annual_fixed_site_cost"] + offered * spec["variable_nonlabor_per_order"] + labor_cost + spec["annual_provider_overhead"])
        if lag:
            progress = sum(installations[k] / (lag + 1) for k in range(max(0, index - lag), index + 1))
        else:
            progress = installations[index]
        capex = spec["asset_unit_cost"] * case["cost"] * progress
        new_wc = provider * T["working_capital_share"]
        cash = provider - opex - capex - (new_wc - wc)
        wc = new_wc
        cumulative += cash
        peak = max(-cumulative, peak)
        npv += cash / (1 + T["real_discount"])**(index + 1)
        recurring = calls * G["observation_days"] * T["workdays"] / 365
        trunk_cohort = (
            exact and retained >= 1 and spec["trunk_length_km"] >= G["trunk_km"]
            and recurring >= G["trunk_orders"] and rate((spec["conditional_legs"][0],), case["leg_add"]) >= G["lowest_acceptance"]
        )
        exact_cohort = trunk_cohort and recurring * spec["share_four_leg_orders"] >= G["joined_orders"] and four_leg >= G["lowest_acceptance"]
        local_cohort = spec["operating_class"] == "local" and retained >= G["min_independent_local"] and recurring >= G["local_orders"] and good >= G["lowest_acceptance"]
        tube_cohort = spec["operating_class"] == "tube" and retained >= G["min_independent_tubes"] and recurring >= G["tube_orders"] and good >= G["lowest_acceptance"]
        output.append({
            "offer": name, "case": case_name, "year": year, "active_site_or_corridor_units": active, "scheduled_orders": offered,
            "accepted_endpoint_orders": accepted, "original_scheduled_four_leg_orders": original_joined, "accepted_four_leg_orders": accepted_joined,
            "admitted_at_locker_capacity_fraction": round(cap, 6), "matched_endpoint_acceptance_assumed": round(good, 6),
            "conditional_joined_accepted_share_assumed": round(four_leg, 6), "local_cohort_plan": int(local_cohort),
            "tube_cohort_plan": int(tube_cohort), "trunk_only_rate_and_history_plan": int(trunk_cohort), "trunk_and_joined_cohort_plan": int(exact_cohort),
            "provider_revenue": round(provider), "cash_opex": round(opex), "line_and_site_capex": round(capex),
            "unlevered_cash": round(cash - (spec["site_setup"] if not index else 0)),
            "cumulative_cash": round(cumulative), "npv_to_date": round(npv), "peak_funding_gap": round(peak)
        })
        assert 0 <= accepted_joined <= original_joined <= offered and accepted <= offered
    return output


def custody_fixture():
    n = A["audit_fixture"]["assignment_rows"]
    rows = []
    for order in range(1, n + 1):
        group = (order - 1) * 3 // n + 1
        trunk = order not in (4, 53)
        local_tube = order not in (19, 68)
        curb_locker = order not in (37, 76)
        powered_cart_end = order not in (32, 87)
        rows.append({"synthetic_id": f"DEMO-{order:03d}", "thirty_day_group": group, "dedicated_trunk_record": int(trunk),
                     "independent_local_tube_record": int(local_tube), "curbside_locker_verified": int(curb_locker),
                     "final_paid_cart_destination_on_time": int(powered_cart_end),
                     "complete_original_custody": int(trunk and local_tube and curb_locker and powered_cart_end), "kind": "synthetic"})
    assert n >= G["joined_orders"] and sum(row["complete_original_custody"] for row in rows) == A["audit_fixture"]["joint_expected_passes"]
    return rows


def main():
    annual, market, economics = [], [], []
    usd = A["market"]["usps_fy2026_shipping_and_packages"]
    lines = [
        "# E-153 replay", "", "Real 2026 USD. Station, route and custody scores need operational measurement. Each offer is a competing scope.", "",
        "| Offer | Case | 2036 active sites/lines | Scheduled orders | Local / tube / corridor proof plan | 2036 revenue $m | 10-year NPV $m | Peak cash $m |",
        "|---|---|---:|---:|---|---:|---:|---:|"
    ]
    for name, spec in A["offers"].items():
        for case_name, case in CASES.items():
            y = simulate(name, case_name)
            annual.extend(y)
            row = y[-1]
            calls, cap, good, joint = route(name, case)
            assert row["year"] == G["year"]
            lines.append(f"| {name} | {case_name} | {row['active_site_or_corridor_units']} | {row['scheduled_orders']:,} | "
                         f"{row['local_cohort_plan']} / {row['tube_cohort_plan']} / {row['trunk_and_joined_cohort_plan']} | "
                         f"{row['provider_revenue']/1e6:.2f} | {row['npv_to_date']/1e6:.2f} | {row['peak_funding_gap']/1e6:.2f} |")
            annuity = T["real_discount"] / (1 - (1 + T["real_discount"])**-spec["asset_life_years"])
            annual_fixed = spec["asset_unit_cost"] * case["cost"] * annuity + spec["annual_fixed_site_cost"] * case["cost"]
            business_day = max(1, floor(calls * good))
            charge = spec["price_per_accepted_order"] * case["price"]
            cover = spec["availability_contract_annual"] * case["price"]
            economics.append({
                "offer": name, "case": case_name, "scheduled_per_operating_day": round(calls, 4),
                "allowed_fraction": round(cap, 6), "matched_service_acceptance": round(good, 6),
                "joined_all_leg_acceptance": round(joint, 6), "nominal_charge": round(charge, 4),
                "annualized_fixed_per_expected_accepted": round(annual_fixed / (business_day * T["workdays"]), 4),
                "annual_cash_contracts_per_asset_before_usage": round(cover)
            })
        if "market_package_fit" in spec:
            proxy_volume = usd * spec["market_package_fit"]
            accessible = proxy_volume * spec["market_can_serve_share"]
            price = spec["price_per_accepted_order"]
            market.append({"offer": name, "reference_unit": "shipping_and_package_pieces_per_year", "reference_count": usd,
                           "modeled_fit_units": round(proxy_volume), "initial_reachable_units": round(accessible),
                           "gross_tam_proxy": round(proxy_volume * price), "gross_initial_sam_proxy": round(accessible * price)})
        else:
            reference = spec["institutional_inventory_proxy"]
            fit = reference * spec["institutional_fit"]
            accessible = fit * spec["institutional_initial_reach"]
            price = spec["asset_unit_cost"]
            market.append({"offer": name, "reference_unit": "institutional_health_buildings", "reference_count": reference,
                           "modeled_fit_units": round(fit), "initial_reachable_units": round(accessible),
                           "gross_tam_proxy": round(fit * price), "gross_initial_sam_proxy": round(accessible * price)})
    high = next(r for r in annual if r["offer"] == "joined_four_leg_corridor" and r["case"] == "depicted_high" and r["year"] == 2036)
    assert high["trunk_and_joined_cohort_plan"] == 1
    assert any(r["local_cohort_plan"] for r in annual if r["case"] == "depicted_high" and r["year"] == 2036)
    size = pi * (E["tube_internal_diameter_m"]/2)**2 * E["tube_usable_length_m"] * 1000
    bank = [round(E["locker_slots"] * E["mean_occupancy"] / dwell) for dwell in E["dwell_cases_days"]]
    lines.extend([
        "", f"At half-day, 1.5-day and three-day mean dwell the 60-slot locker arithmetic is {bank[0]}, {bank[1]} and {bank[2]} orders per day. "
        f"The illustrative tube carrier is {size:.2f} L gross versus {prod(E['large_carton_m'])*1000:.0f} L in an example household shipping carton.",
        "", f"The high corridor reserves {high['original_scheduled_four_leg_orders']:,} annual qualifying cargo assignments "
        f"and models {high['conditional_joined_accepted_share_assumed']:.2%} joint leg pass. "
        "Separate paid programs, permissions, named endpoint and linked custody records still need verification.",
        "", "The 100-order synthetic four-leg ledger records 92 complete chains. "
        "Existing modes and software intentions do not establish any shipment in its real destination.", ""
    ])
    write_rows(HERE / "projections/annual.csv", annual)
    write_rows(HERE / "projections/route_economics.csv", economics)
    write_rows(HERE / "projections/markets.csv", market)
    write_rows(HERE / "projections/custody_example.csv", custody_fixture())
    simple = [
        {"corridor_asset_usd": capital, "hypothetical_paid_per_day": demand,
         "simple_fixed_cost_per_consign": round((capital * E["simple_trunk_capital_recovery"] + E["simple_trunk_fixed_opex"]) / (demand * T["workdays"]), 2)}
        for capital in E["simple_trunk_capital_usd"] for demand in E["simple_trunk_daily_demand"]
    ]
    write_rows(HERE / "projections/trunk_cost_grid.csv", simple)
    (HERE / "projections/summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
