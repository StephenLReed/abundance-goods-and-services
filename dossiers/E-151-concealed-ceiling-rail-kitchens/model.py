#!/usr/bin/env python3
"""Replay kitchen task gates, supported cohorts and household unit economics."""
import json
import sys
from math import ceil, comb, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, O = (A[k] for k in ("term", "source", "operations"))
CASES = {name: A["cases"].get(c.get("inherit"), {}) | c for name, c in A["cases"].items()}


def stage_rate(stages, add=0):
    return prod(min(0.999, max(0, value + add)) for value in stages)


def binomial_tail(n, minimum, p):
    return sum(comb(n, k) * p**k * (1 - p)**(n - k) for k in range(minimum, n + 1))


def task_economics(name, case_name):
    offer, case = A["offers"][name], CASES[case_name]
    staged = stage_rate(offer["chain_staged"], case["rate_add"])
    high_compatible = case.get("strict_food_transfer_qualified_assumption") and "qualified_high_varied" in offer
    varied = stage_rate(offer["qualified_high_varied"]) if high_compatible else stage_rate(offer["chain_varied"], case["rate_add"])
    restore = offer["qualified_high_restoration"] if high_compatible else min(0.995, max(0, offer["restoration"] + case["rate_add"]))
    accepted = staged * case["orders"]
    buyer_capital = offer["unit_price"] * case["price"] + offer["buyer_ordinary_civils"] * case["cost"]
    direct_annual = buyer_capital * T["buyer_annual_capital_recovery"] + offer["annual_service"] * case["price"]
    full_cost = direct_annual / accepted + offer.get("price_per_meal", 0) * case["price"]
    paired = binomial_tail(G["registered_orders"], G["minimum_passes"], staged)**2
    gross_hours_saved = accepted * O["assisted_minutes_saved_per_accepted_order"] / 60
    return {
        "offer": name, "case": case_name, "registered_orders_per_site": G["registered_orders"],
        "staged_success_share_assumed": round(staged, 6), "varied_success_share_assumed": round(varied, 6),
        "joint_staged_meal_and_restore": round(staged * restore, 6), "joint_varied_meal_and_restore": round(varied * restore, 6),
        "independent_two_site_staged_acceptance_illustration": round(paired, 6),
        "annual_scheduled_orders_per_active": case["orders"], "annual_accepted_orders_per_active": round(accepted, 2),
        "buyer_installed_cost": round(buyer_capital), "annualized_buyer_equipment_and_service": round(direct_annual),
        "buyer_system_cost_per_staged_accepted_order": round(full_cost, 2),
        "maximum_gross_hours_saved_before_remaining_tasks": round(gross_hours_saved, 2),
        "maximum_modeled_gross_time_value": round(gross_hours_saved * O["customer_labor_value_per_hour"])
    }


def simulate(name, case_name):
    offer, case = A["offers"][name], CASES[case_name]
    curve = offer["high_sales" if case_name.startswith("depicted") else "central_sales"]
    result = task_economics(name, case_name)
    ready = O["robot_supported_install_year"] + O["delay_years"] * case.get("delay", False)
    installed = wc = peak_volume = 0
    npv = cumulative = -offer["startup"]
    peak = -cumulative
    rows = []
    for i, target in enumerate(curve):
        year = T["first_year"] + i
        late = O["robot_supported_install_year"] <= year < ready
        staffed_hours = offer["field_install_robot_supported" if year >= ready else "field_install_staffed"]
        new = round(target * case["scale"] * (O["affected_install_fraction"] if late else 1))
        carry = round(installed * case["retention"])
        in_operation = carry + 0.5 * new
        installed = carry + new
        served = round(in_operation * result["annual_accepted_orders_per_active"])
        revenue = case["price"] * (new * offer["unit_price"] + in_operation * offer["annual_service"] + served * offer.get("price_per_meal", 0))
        opex = case["cost"] * (new * (offer["hardware_and_logistics"] + staffed_hours * O["loaded_install_hour"])
                               + in_operation * offer["support_per_year"] + served * offer.get("variable_cost_per_served_meal", 0))
        opex += offer["annual_fixed_opex"] * case["cost"]
        new_wc = revenue * T["working_capital_share"]
        growth = max(0, new - peak_volume) * offer["annual_slot_expansion_price_per_new_capacity"]
        peak_volume = max(peak_volume, new)
        operating_cash = revenue - opex - growth - (new_wc - wc)
        wc = new_wc
        cumulative += operating_cash
        peak = max(peak, -cumulative)
        npv += operating_cash / (1 + T["real_discount"])**(i + 1)
        proof_possible = (
            offer["rail"] and offer["fixed_hidden_storage"] and offer["physical_handoff_automatic"]
            and carry >= G["independent_households"]
        )
        gate = G["minimum_passes"] / G["registered_orders"]
        together = result["joint_varied_meal_and_restore"] >= gate and proof_possible and year >= ready
        rows.append({
            "offer": name, "case": case_name, "year": year, "new_paid_households": new,
            "active_paid_households": installed, "served_orders_expected": served, "core_planning_screen": int(proof_possible and result["staged_success_share_assumed"] >= gate),
            "varied_and_restore_planning_screen": int(together),
            "installer_fte_equivalent": ceil(new * staffed_hours / O["site_crew_hours_year"]),
            "revenue": round(revenue), "cash_opex": round(opex), "growth_capital": round(growth),
            "unlevered_cash_after_setup": round(operating_cash - (offer["startup"] if not i else 0)),
            "npv_to_date": round(npv), "peak_sponsor_funding": round(peak)
        })
    return rows


def market_rows():
    number = A["market"]["occupied_housing_reference"]
    for name, offer in A["offers"].items():
        fit = number * offer["market_eligible"]
        first = fit * offer["market_initial_reachable"]
        sales = offer["unit_price"]
        services = offer["annual_service"] + offer.get("price_per_meal", 0) * CASES["central"]["orders"]
        yield {"offer": name, "occupied_reference": number, "suitable_stock_proxy": round(fit), "initial_regions": round(first),
               "one_time_stock_tam": round(fit * sales), "one_time_initial_sam": round(first * sales),
               "recurring_annual_tam_proxy": round(fit * services), "recurring_initial_annual_sam_proxy": round(first * services)}


def order_fixture():
    """Synthetic pass and failure chains with fully preassigned menu scope."""
    families = ["heat_and_dispense", "chill_and_plate", "steam_and_finish"]
    rows = []
    for operator in ("example_household_A", "example_household_B"):
        for index in range(G["registered_orders"]):
            order = index + 1
            recipe = index % G["minimum_meal_types"] + 1
            day = (index * G["observation_days"]) // G["registered_orders"] + 1
            meal = order % 9 != 0
            cleanup = meal and order % (23 if operator.endswith("A") else 5) != 0
            rows.append({"site": operator, "order": order, "day": day, "block": (day - 1) // 30 + 1,
                         "menu": f"R{recipe}", "fixed_operation_family": families[(recipe - 1) % G["minimum_operation_families"]],
                         "distinct_operations_assigned": G["min_distinct_operations_per_meal"], "pass_meal": int(meal),
                         "pass_meal_and_cleanup": int(cleanup), "source": "synthetic"})
        site_rows = [r for r in rows if r["site"] == operator]
        assert all(sum(r["pass_meal"] for r in site_rows if r["menu"] == f"R{recipe}") >= G["min_accepted_per_type"]
                   for recipe in range(1, G["minimum_meal_types"] + 1))
        assert sum(r["pass_meal"] for r in site_rows) >= G["minimum_passes"]
    return rows


def main():
    outcomes = {(name, case): simulate(name, case) for name in A["offers"] for case in CASES}
    tasks = [task_economics(name, case) for name in A["offers"] for case in CASES]
    results = [
        "# E-151 replay", "", "All costs and cash use real 2026 USD. Household and task gates are engineering scenarios and require real paid observation.", "",
        "| Offer | Case | 2036 paid households | Core / groceries and cleanup planning case | 2036 revenue $m | Ten-year NPV $m | Peak cash required $m |",
        "|---|---|---:|---|---:|---:|---:|"
    ]
    for run in outcomes.values():
        last = run[-1]
        results.append(f"| {last['offer']} | {last['case']} | {last['active_paid_households']:,} | "
                       f"{last['core_planning_screen']} / {last['varied_and_restore_planning_screen']} | "
                       f"{last['revenue']/1e6:.2f} | {last['npv_to_date']/1e6:.2f} | {last['peak_sponsor_funding']/1e6:.2f} |")
    high = outcomes["concealed_traveling_rail", "depicted_high"][-1]
    assert high["year"] == G["score_year"] and high["varied_and_restore_planning_screen"] == 1
    assert outcomes["concealed_traveling_rail", "central"][-1]["varied_and_restore_planning_screen"] == 0
    taste_n = G["preference_pairs"]
    first = next(wins for wins in range(taste_n + 1) if binomial_tail(taste_n, wins, 0.5) <= G["one_sided_alpha"])
    assert first == 37
    kinematics = O["traverses_per_meal"] * (O["rail_trip_m"] / O["carriage_speed_m_per_s"] + O["settle_seconds_each"])
    restaurant_opportunities = A["market"]["institutional_channel_reference_limited_service_establishments"] * A["market"]["institutional_fit_fraction"]
    results.extend([
        "", f"An adjacent commercial fit screen is {restaurant_opportunities:,.0f} limited-service food establishments. "
        "Restaurant cycles, requirements and pricing need separate acceptance.",
        "", f"The nominal rail and settling budget is {kinematics/60:.2f} minutes per meal for {O['traverses_per_meal']} full traverses. "
        "Cooking, task movement, stow and cleaning need independent time.",
        "", f"The first preference-test threshold for {taste_n} independent decisive pairs is {first} favorable results "
        f"(exact one-sided p={binomial_tail(taste_n, first, 0.5):.5f}).",
        "", "Audit food safety and original requested demand independently of dispatch, variety, reported preferences and cleaning. "
        "Service bundles, delivered meals and household hardware include different work and food scopes.", ""
    ])
    write_rows(HERE / "projections/annual.csv", [row for value in outcomes.values() for row in value])
    write_rows(HERE / "projections/task_economics.csv", tasks)
    write_rows(HERE / "projections/markets.csv", list(market_rows()))
    write_rows(HERE / "projections/order_fixture.csv", order_fixture())
    (HERE / "projections/summary.md").write_text("\n".join(results))


if __name__ == "__main__":
    main()
