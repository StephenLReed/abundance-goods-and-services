#!/usr/bin/env python3
"""Replay gantry delivery, scheduled move acceptance, buyer economics and seller cash."""
import json
import sys
from math import ceil
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, OPS = (A[k] for k in ("term", "source", "operations"))
CASES = {k: A["cases"].get(v.get("inherit"), {}) | v for k, v in A["cases"].items()}


def run_sector(segment, offer, case, *, late):
    called = segment["moves_per_day"] * case["demand_fraction"]
    max_shift = OPS["minutes_per_shift"] / (segment["cycle_minutes"] * offer["cycle_multiplier"])
    uptime = min(0.99, max(0, segment["availability"] + offer["availability_add"] + case["availability_add"] - (0.02 if late else 0)))
    placement_rate = min(0.99, max(0, segment["successful_per_attempt"] + offer["success_add"] + case["success_add"]))
    scheduled = called * OPS["workdays_per_year"]
    accepted = min(called, max_shift) * uptime * placement_rate * OPS["workdays_per_year"]
    return called, scheduled, accepted, uptime, placement_rate


def run(name, case_name):
    offer, case = A["offers"][name], CASES[case_name]
    paths = []
    years = []
    customers = {s: 0 for s in A["segments"]}
    eligible = {s: 0 for s in A["segments"]}
    cash_accum = npv = -offer["capital"]
    peak = -cash_accum
    receivables = 0
    support_year = OPS["ready_robot_year"] + OPS["delay_years"] * case.get("delay", False)
    for step in range(T["years"]):
        year = T["first_year"] + step
        late = OPS["ready_robot_year"] <= year < support_year
        robot_assisted = year >= support_year
        labor_hours = offer["site_labor_hours_assisted" if robot_assisted else "site_labor_hours_staffed"]
        new_rows = []
        total_cost = round(offer["base_opex"] * case["cost"])
        total_revenue = 0
        for key, sector in A["segments"].items():
            build = sector["high_new"] if case_name.startswith("depicted") else sector["central_new"]
            new = round(build[step] * case["starts_scale"] * (OPS["late_installation_share"] if late else 1))
            retained = round(customers[key] * case["renewal"])
            customers[key] = retained + new
            service_equivalent = retained + new * 0.5
            requested_daily, scheduled, accepted, available, conditional_pass = run_sector(sector, offer, case, late=late)
            rate = accepted / scheduled if scheduled else 0
            enough_span = all((
                sector["tonnes"] >= G["minimum_tonne"], sector["span_m"] >= G["minimum_span_m"],
                sector["loaded_distance_m"] >= G["minimum_loaded_travel_m"]
            ))
            window_calls = round(requested_daily * G["working_days_in_window"])
            qualified_pattern = (
                offer["automated"] and enough_span and window_calls >= G["scheduled_moves"]
                and rate * window_calls >= ceil(window_calls * G["minimum_success"])
            )
            # Only retained installations can support a complete current-year window in this conservative plan.
            eligible[key] = retained if qualified_pattern else 0
            bill = new * offer["vehicle_and_controls_price"] * sector["price_factor"] + service_equivalent * offer["annual_support_price"] * sector["price_factor"]
            cost = new * (offer["purchase_and_fab_cost"] + labor_hours * OPS["loaded_hourly_technical"]) * sector["delivery_cost_factor"] + service_equivalent * offer["annual_support_cost"] * sector["delivery_cost_factor"]
            total_revenue += round(bill * case["price"])
            total_cost += round(cost * case["cost"])
            buyer_capex = offer["vehicle_and_controls_price"] * sector["price_factor"] * case["price"] + sector["site_work_capex"] * case["cost"]
            buyer_recurrent = offer["annual_support_price"] * sector["price_factor"] * case["price"] + sector["customer_annual_offset_cost"] * case["cost"]
            per_accepted = sector["labor_and_time_savings_each"] * offer.get("savings_fraction", 1)
            gross_value = accepted * per_accepted
            net_value = gross_value - buyer_recurrent
            annualization = T["real_discount"] / (1 - (1 + T["real_discount"])**-OPS["asset_economic_life_years"])
            cost_equivalent = buyer_capex * annualization + buyer_recurrent
            daily_parity = cost_equivalent / (available * conditional_pass * per_accepted * OPS["workdays_per_year"])
            cycle_cap = OPS["minutes_per_shift"] / (sector["cycle_minutes"] * offer["cycle_multiplier"])
            assert 0 <= accepted <= scheduled and total_cost >= 0
            new_rows.append({
                "offer": name, "case": case_name, "sector": key, "year": year, "new_paid_cells": new,
                "active_paid_cells": customers[key], "available_cell_candidates_full_window": eligible[key],
                "minimum_load_kg_planned": sector["tonnes"] * 1000, "minimum_span_m_planned": sector["span_m"],
                "loaded_travel_m_planned": sector["loaded_distance_m"], "scheduled_moves_per_representative_cell": round(scheduled),
                "scheduled_moves_per_90d_planned": round(window_calls, 2),
                "accepted_moves_per_representative_cell": round(accepted), "attempted_availability": round(available, 4),
                "conditional_success": round(conditional_pass, 4), "all_scheduled_success": round(rate, 4),
                "autonomy_planning_rate_pass": int(qualified_pattern),
                "buyer_installed_capital": round(buyer_capex), "buyer_annual_recurring_cost": round(buyer_recurrent),
                "buyer_recurrent_value_after_cost": round(net_value), "buyer_net_value_after_annualizing_capital": round(gross_value - cost_equivalent),
                "buyer_simple_payback_years": round(buyer_capex / net_value, 2) if net_value > 0 else None,
                "scheduled_moves_per_workday_for_parity": round(daily_parity, 2),
                "parity_reachable_at_full_cycle_capacity": int(daily_parity <= cycle_cap)
            })
        paths.extend(new_rows)
        working_capital = total_revenue * T["working_capital_fraction"]
        cash = total_revenue - total_cost - (working_capital - receivables)
        cash_accum += cash
        npv += cash / (1 + T["real_discount"]) ** (step + 1)
        receivables = working_capital
        peak = max(peak, -cash_accum)
        core = eligible["factory"] >= G["independent_plan_sites"]
        years.append({
            "offer": name, "case": case_name, "year": year, "active_paid_cells": sum(customers.values()),
            "new_paid_cells": sum(row["new_paid_cells"] for row in new_rows),
            "core_2036_form_planning_screen": int(core),
            "core_or_iso_container_screen": int(core or eligible["iso_container"] >= G["independent_plan_sites"]),
            "core_plus_construction_screen": int(core and eligible["construction"] >= 1),
            "core_plus_farm_screen": int(core and eligible["farm"] >= 1),
            "all_three_sectors_screen": int(core and eligible["construction"] >= 1 and eligible["farm"] >= 1),
            "new_cell_deployment_technical_fte": ceil(sum(row["new_paid_cells"] for row in new_rows) * labor_hours / OPS["staff_hours_per_fte"]),
            "robot_assisted_setup_assumed": int(robot_assisted),
            "gross_revenue": total_revenue, "cash_opex": total_cost, "setup_capex": offer["capital"] if not step else 0,
            "annual_sponsor_cash": round(cash - (offer["capital"] if not step else 0)),
            "cumulative_sponsor_cash": round(cash_accum), "npv_to_date_real": round(npv), "peak_cash_need": round(peak)
        })
    return years, paths


def main():
    cash = []
    sectors = []
    lines = [
        "# E-142 replay", "", "Dollar amounts in real 2026 USD. Operating designs require independent commissioning and recurring measured outcomes.", "",
        "| Offer | Case | 2036 paid cells | Core / all-sector plan | 2036 revenue $m | Ten-year NPV $m | Peak funding $m |",
        "|---|---|---:|---|---:|---:|---:|"
    ]
    for name in A["offers"]:
        for case_name in CASES:
            y, by_sector = run(name, case_name)
            cash.extend(y)
            sectors.extend(by_sector)
            now = y[-1]
            lines.append(f"| {name} | {case_name} | {now['active_paid_cells']:,} | "
                         f"{now['core_2036_form_planning_screen']} / {now['all_three_sectors_screen']} | "
                         f"{now['gross_revenue']/1e6:.2f} | {now['npv_to_date_real']/1e6:.2f} | {now['peak_cash_need']/1e6:.2f} |")
            if name == "rail_module_system" and case_name == "depicted_high":
                assert now["year"] == G["year"] and now["all_three_sectors_screen"]
            if name == "attended_guided_gantry":
                assert not now["core_or_iso_container_screen"]
    market = []
    rail = A["offers"]["rail_module_system"]
    for segment, assumptions in A["market"].items():
        gross_sites = assumptions["pool"] * assumptions["eligibility"] * assumptions.get("lanes_per_eligible_site", 1)
        fraction = assumptions["initial_reachable_share"]
        first_year = (rail["vehicle_and_controls_price"] + rail["annual_support_price"]) * A["segments"][segment]["price_factor"]
        market.append({
            "segment": segment, "reference_asset_or_establishments": assumptions["pool"],
            "screened_u_s_candidate_lanes": round(gross_sites),
            "first_year_bundled_price": round(first_year),
            "market_one_turnover_over_selected_sites": round(gross_sites * first_year),
            "serviceable_first_installation_stock": round(gross_sites * first_year * fraction)
        })
    lines.extend([
        "", f"The source requires at least {ceil(G['minimum_success'] * G['scheduled_moves'])} autonomous accepted placements in {G['scheduled_moves']} original scheduled assignments at each industrial site.",
        "", "All-scheduled coverage includes lost and failed assignments. Proof of operator independence and multi-month paid recurrence is external to adoption and hardware capacity.",
        "", "A farm or construction site can pass the modeled reliability threshold and still be uneconomic at its scheduled throughput. Consult the site ledger for utilization and capital parity.", ""
    ])
    write_rows(HERE / "projections" / "annual.csv", cash)
    write_rows(HERE / "projections" / "site_economics.csv", sectors)
    write_rows(HERE / "projections" / "markets.csv", market)
    (HERE / "projections" / "summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
