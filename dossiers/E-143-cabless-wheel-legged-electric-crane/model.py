#!/usr/bin/env python3
"""Replay jobsite reach, duty energy, accepted assignments and crane fleet cash."""
import json
import sys
from math import ceil, floor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, E = (A[k] for k in ("term", "source", "engineering"))
CASES = {name: A["cases"].get(c.get("inherit"), {}) | c for name, c in A["cases"].items()}


def task_duty(name, profile, machine, case):
    lifts = G["scheduled_per_project"]
    shift_minutes = E["shift_hours"] * 60
    total_minutes = profile["setup_minutes"] + lifts * profile["minutes_per_lift"]
    task_energy = total_minutes / 60 * profile["powered_kw"] + max(0, shift_minutes - total_minutes) / 60 * E["idle_kw"]
    physical_slots = min(lifts, max(0, floor((shift_minutes - profile["setup_minutes"]) / profile["minutes_per_lift"])))
    usage = min(shift_minutes, profile["setup_minutes"] + profile["minutes_per_lift"] * physical_slots)
    in_shift_energy = usage / 60 * profile["powered_kw"] + (shift_minutes - usage) / 60 * E["idle_kw"]
    usable = machine["energy_capacity_kwh"] * E["battery_usable_fraction"]
    uptime = min(0.995, max(0, profile["uptime"] + case["uptime_add"]))
    fit = min(0.995, max(0, profile["attempt_acceptance"] + case["fit_add"]))
    planned_accepted = physical_slots * uptime * fit
    independent = planned_accepted if machine["independent_placement_candidate"] else 0
    meets_energy = not machine["onboard_battery"] or in_shift_energy <= usable
    return {
        "profile": name, "setup_and_lift_hours": round(total_minutes / 60, 3),
        "full_task_plus_idle_kwh": round(task_energy, 3), "within_regular_shift_kwh": round(in_shift_energy, 3),
        "usable_battery_kwh": round(usable, 2), "regular_shift_slots": physical_slots,
        "planned_accepted": round(planned_accepted, 3), "without_continuous_commands": round(independent, 3),
        "screen_accepted_placements_with_energy": int(independent >= ceil(lifts * G["minimum_success"]) and meets_energy),
        "battery_adequate_for_single_shift": int(meets_energy)
    }


def run(machine_name, case_name):
    machine, case = A["offers"][machine_name], CASES[case_name]
    years = []
    fleet = receivables = 0
    cumulative = npv = -machine["setup"]
    peak = -cumulative
    ready = E["first_physical_readiness_year"] + (E["physical_delay_years"] if case.get("delay") else 0)
    curve = machine["high_units" if case_name.startswith("depicted") else "central_units"]
    duty = {name: task_duty(name, profile, machine, case) for name, profile in A["profiles"].items()}
    for index, build in enumerate(curve):
        year = T["first_year"] + index
        late = E["first_physical_readiness_year"] <= year < ready
        robot_support = year >= ready
        new = round(build * case["scale"] * (E["delayed_unit_addition_factor"] if late else 1))
        prior = fleet
        fleet += new
        paid = round((prior + 0.5 * new) * case["projects_per_full_unit"])
        fee = machine["project_fee"] * case["price"]
        revenue = paid * fee
        crew_cost = machine["robot_assisted_crew_cost"] if robot_support else machine["staffed_crew_cost_per_project"]
        average_energy = (duty["prepared"]["full_task_plus_idle_kwh"] + duty["tight_lot"]["full_task_plus_idle_kwh"]) / 2
        charging_efficiency = E["charge_efficiency"] if machine["onboard_battery"] else 1
        energy_cost = (average_energy / charging_efficiency * E["electricity_price_per_kwh"] if machine["electric_lift"]
                       else machine["site_fuel_and_fueling_cost"])
        variable = case["cost"] * (crew_cost + energy_cost + machine["nonlabor_mobilization_per_project"])
        fixed = case["cost"] * ((prior + 0.5 * new) * machine["yearly_maintenance_and_insurance"] + machine["annual_overhead"])
        capex = new * machine["capex_each"] * case["cost"]
        now_wc = revenue * T["working_capital_fraction"]
        cash = revenue - paid * variable - fixed - capex - (now_wc - receivables)
        cumulative += cash
        receivables = now_wc
        npv += cash / (1 + T["discount_real"])**(index + 1)
        peak = max(peak, -cumulative)
        full_scope = (
            machine["cabless"] and machine["electric_lift"] and machine["onboard_battery"]
            and machine["wheel_legs"] == G["wheel_legs"] and machine["outriggers"] == G["outriggers"]
            and G["min_extension_m"] <= machine["extension_m"] <= G["max_extension_m"]
        )
        core_plan = full_scope and prior >= G["minimum_independent_operators"] and duty["prepared"]["screen_accepted_placements_with_energy"]
        rate = T["discount_real"]
        capital_rate = rate / (1 - (1 + rate)**(-T["machine_financial_life"]))
        break_even = (
            case["cost"] * (machine["yearly_maintenance_and_insurance"] + machine["capex_each"] * capital_rate) / (fee - variable)
            if fee > variable else None
        )
        row = {
            "offer": machine_name, "case": case_name, "year": year, "commissioned_additions": new, "active_fleet": fleet,
            "paid_project_cohorts": paid, "technically_eligible_exact_planning_screen": int(core_plan),
            "prepared_placements_per_30_assigned": duty["prepared"]["without_continuous_commands"],
            "tight_placements_per_30_assigned": duty["tight_lot"]["without_continuous_commands"],
            "qualified_crew_support_assumed": int(robot_support),
            "customer_payment_per_project": round(fee), "customer_project_civils": round(machine["per_project_site_civils_buyer"] * case["cost"]),
            "per_project_provider_variable_cost": round(variable), "fixed_provider_cost": round(fixed),
            "project_volume_per_unit_needed_for_parity_before_central_overhead": round(break_even, 2) if break_even is not None else None,
            "revenue": round(revenue), "ordinary_expense": round(paid * variable + fixed),
            "capex": round(capex + (machine["setup"] if not index else 0)),
            "net_cash": round(cash - (machine["setup"] if not index else 0)), "cumulative_cash": round(cumulative),
            "npv_to_date": round(npv), "peak_funding_gap": round(peak)
        }
        assert paid >= 0 and fleet >= new
        years.append(row)
    return years


def main():
    results = {(name, case): run(name, case) for name in A["offers"] for case in CASES}
    duty = [
        {"offer": key, "case": c, **task_duty(name, profile, machine, CASES[c])}
        for key, machine in A["offers"].items() for c in CASES for name, profile in A["profiles"].items()
    ]
    rows = [row for schedule in results.values() for row in schedule]
    lines = [
        "# E-143 replay", "", "All projections in real 2026 USD. Planning screens still require certified machines and dated evidence of accepted independent operation.", "",
        "| Offer | Case | 2036 fleet | 2036 paid projects | Exact-form planning screen | Revenue $m | Ten-year NPV $m | Peak funding $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|"
    ]
    for schedule in results.values():
        row = schedule[-1]
        lines.append(f"| {row['offer']} | {row['case']} | {row['active_fleet']} | {row['paid_project_cohorts']:,} | "
                     f"{row['technically_eligible_exact_planning_screen']} | {row['revenue']/1e6:.2f} | "
                     f"{row['npv_to_date']/1e6:.2f} | {row['peak_funding_gap']/1e6:.2f} |")
    high = results["exact_wheel_leg_battery", "depicted_high"][-1]
    assert high["year"] == G["score_year"] and high["technically_eligible_exact_planning_screen"] == 1
    assert all(row["technically_eligible_exact_planning_screen"] == 0 for row in rows if row["offer"] != "exact_wheel_leg_battery")
    exact_high = results["exact_wheel_leg_battery", "depicted_high"]
    fee_npv_factor = 0
    previous = 0
    for index, row in enumerate(exact_high, start=1):
        current = row["paid_project_cohorts"]
        fee_npv_factor += (current - (current - previous) * T["working_capital_fraction"]) / (1 + T["discount_real"])**index
        previous = current
    high_price_threshold = high["customer_payment_per_project"] + max(0, -high["npv_to_date"]) / fee_npv_factor
    total_load = E["element_kg"] + E["spreader_kg"]
    moments = [total_load * 9.81 * radius / 1000 for radius in E["radii_m"]]
    ideal = total_load * 9.81 * E["vertical_raise_m"] / 3.6e6
    market = A["market"]
    screened = market["u_s_single_family_starts_2025"] * market["suitable_crane_placements_share"]
    serviceable = screened * market["initial_reachable_share"]
    lines.extend([
        "", "Static sizing screens in kN·m at the three horizontal radii: " + ", ".join(f"{entry:.1f}" for entry in moments) + ".",
        f"Ideal gravity work for a representative lift is {ideal:.3f} kWh. Whole-machine duty includes positioning, readiness and losses.",
        "", f"U.S. candidate project TAM proxy: {screened:,.0f} annual projects or ${screened*market['reference_price_per_project']/1e6:,.1f}m/year. "
        f"Initial regional SAM: {serviceable:,.0f} projects or ${serviceable*market['reference_price_per_project']/1e6:,.1f}m/year.",
        "", f"Exact high needs an illustrative realized price of ${high_price_threshold:,.0f} per cohort to make the ten-year cash NPV nonnegative "
        "at fixed demand, costs and working capital. A price change can alter demand.",
        "", "Both 30-placement cohorts and the observed long-extension criterion must be independently confirmed. "
        "Load-chart certification is outside the static moment replay."
    ])
    write_rows(HERE / "projections" / "annual.csv", rows)
    write_rows(HERE / "projections" / "worksite_duty.csv", duty)
    (HERE / "projections" / "summary.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
