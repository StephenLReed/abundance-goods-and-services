#!/usr/bin/env python3
"""Replay the site and full-project clocks, equipment constraints and builder cash."""
import csv
import json
import sys
from math import comb, floor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, R = (A[key] for key in ("term", "source", "readiness"))
CASES = {key: A["cases"].get(c.get("inherit"), {}) | c for key, c in A["cases"].items()}
CRANE_FILE = next(HERE.parent.glob("E-143-*/projections/annual.csv"))


def load_cranes():
    with CRANE_FILE.open() as data:
        return {
            (j["case"], int(j["year"])): (int(j["paid_project_cohorts"]), int(j["technically_eligible_exact_planning_screen"]))
            for j in csv.DictReader(data)
            if j["offer"] == "exact_wheel_leg_battery"
        }


def site_path(offer, case, event, *, additional_delay=0):
    setup, frame, shell, connection, interior, acceptance = (h * case["schedule_multiplier"] for h in offer["hours"])
    shell_finish = setup + frame + shell + event.get("shell_add", 0) + additional_delay
    finish = shell_finish + max(connection + event.get("connections_add", 0), interior) + acceptance + event.get("accept_add", 0)
    occupancy = finish + event.get("occupancy_wait", 0)
    full_clock = max(R["factory_lead_days"], R["site_preparation_lead_days"]) * 24 + occupancy
    valid = not event.get("canceled", False)
    output = {
        "shell_h": round(shell_finish, 2) if valid else None,
        "finish_h": round(finish, 2) if valid else None,
        "serial_finish_h": round(finish + min(connection + event.get("connections_add", 0), interior), 2) if valid else None,
        "occupancy_h": round(occupancy, 2) if valid else None,
        "earliest_site_or_house_specific_production_through_occupancy_h": round(full_clock, 2) if valid else None,
        "shell_168h": int(valid and shell_finish <= G["prepared_clock_hours"]),
        "finish_168h": int(valid and finish <= G["prepared_clock_hours"]),
        "occupancy_168h": int(valid and occupancy <= G["prepared_clock_hours"]),
        "full_168h": int(valid and full_clock <= G["prepared_clock_hours"])
    }
    return output


def event_weights(case):
    canceled = next(e["probability"] for e in A["events"] if e.get("canceled"))
    updated = min(canceled * case["cancel_multiplier"], 1)
    for event in A["events"]:
        probability = updated if event.get("canceled") else (1 - updated) * event["probability"] / (1 - canceled)
        yield event, probability


def pass_at_least_four(rate):
    n = G["initial_consecutive_lots"]
    return sum(comb(n, i) * rate**i * (1 - rate)**(n - i) for i in range(G["min_passing_by_builder"], n + 1))


def weather_mixture(offer, case):
    shared = A["common_delay_sensitivity"]
    calm_metrics = {}
    region_metrics = {}
    for label in ("finish_168h", "occupancy_168h", "shell_168h"):
        calm_metrics[label] = sum(p * site_path(offer, case, ev)[label] for ev, p in event_weights(case))
        region_metrics[label] = sum(
            p * site_path(offer, case, ev, additional_delay=shared["additional_hours"])[label]
            for ev, p in event_weights(case)
        )
    q = shared["region_shock_probability"]
    blended = {label: (1 - q) * rate + q * region_metrics[label] for label, rate in calm_metrics.items()}
    two_builders_common_shock = (
        (1 - q) * pass_at_least_four(calm_metrics["finish_168h"])**2 + q * pass_at_least_four(region_metrics["finish_168h"])**2
    )
    return blended, two_builders_common_shock


def robot_window(case):
    setup, frame, shell, *_ = (h * case["schedule_multiplier"] for h in A["offers"]["exact_hands_and_d220"]["hours"])
    starts = {"frame": setup, "shell": setup + frame}
    durations = {"frame": frame, "shell": shell}
    windows = []
    for entry in A["workstation_plan"]["concurrent_windows"]:
        phase = entry["phase"]
        hour = starts[phase] + durations[phase] * entry["offset_fraction"]
        devices = sum(entry["zone_limits"])
        duration_h = A["workstation_plan"]["observed_overlap_session_minutes"] / 60
        assert devices <= A["workstation_plan"]["distinct_devices"][phase]
        assert hour + duration_h <= starts[phase] + durations[phase]
        windows.append((floor(hour / 24) + 1, devices, hour, hour + duration_h))
    return windows


def simulate(name, case_name, cranes):
    offer, case = A["offers"][name], CASES[case_name]
    starts = offer["high_additions" if case_name.startswith("depicted") else "central_additions"]
    exact = offer["mode"] == "exact"
    qualified_date = R["robot_support_year"] + case.get("delay", False) * R["delay_years"]
    dedicated_date = R["dedicated_hand_release_year"] + case.get("delay", False) * R["delay_years"]
    fleet = receivables = 0
    cumulative = npv = -offer["program_setup"]
    peak = -cumulative
    rows = []
    for index, additions in enumerate(starts):
        year = T["first_year"] + index
        late = R["robot_support_year"] <= year < qualified_date
        qualified = year >= qualified_date
        actual_case = case | {"schedule_multiplier": case["schedule_multiplier"] * (1.10 if late else 1)}
        rates, joint = weather_mixture(offer, actual_case)
        new = round(additions * case["scale"] * (R["late_fleet_addition_fraction"] if late else 1))
        ready_fleets = fleet + 0.5 * new
        fleet += new
        fleet_slots = floor(ready_fleets * T["fleet_calendar_weeks"] * T["weeks_ready_for_site"])
        kit_slots = floor(ready_fleets * case["factory_slots_per_fleet_year"])
        crane_capacity, crane_gate = cranes[case_name, year]
        crane_booking_limit = floor(crane_capacity * R["crane_booking_share_of_upstream_cohorts"])
        booked = min(fleet_slots, kit_slots, crane_booking_limit) if exact and year >= dedicated_date else min(fleet_slots, kit_slots)
        if exact and year < dedicated_date:
            booked = 0
        p_cancel = sum(p for ev, p in event_weights(case) if ev.get("canceled"))
        successful = booked * (1 - p_cancel)
        late_finished = booked * (1 - p_cancel - rates["finish_168h"])
        price = offer["price"] * case["price"]
        booked_revenue = successful * price - late_finished * 0.015 * price
        labor = offer["paid_site_hours_qualified" if qualified else "paid_site_hours_staffed"]
        base_cost = sum(offer[key] for key in ("kit_cost", "site_prework", "transport", "crane_contract", "warranty_and_docs")) + labor * R["loaded_site_professional_rate"]
        avg_rework = sum(p * ev["rework"] for ev, p in event_weights(case))
        cash_opex = case["cost"] * (
            successful * base_cost + booked * avg_rework
            + offer["annual_coordination"] + ready_fleets * offer["annual_maintenance_per_fleet"]
        )
        capex = new * (offer["fleet_equipment"] + offer["depot_per_fleet"]) * case["cost"]
        now_receivables = booked_revenue * T["working_capital_share"]
        cash = booked_revenue - cash_opex - capex - (now_receivables - receivables)
        receivables = now_receivables
        cumulative += cash
        peak = max(peak, -cumulative)
        npv += cash / (1 + T["real_discount"])**(index + 1)
        simultaneous = robot_window(actual_case)
        sufficient_overlap = len({day for day, devices, *_ in simultaneous if devices >= G["simultaneous"]}) >= G["simultaneous_days"]
        fleet_gate = (
            exact and G["effective_robot_floor"] <= offer["robots"] <= G["effective_robot_ceiling"]
            and sufficient_overlap and sum(A["workstation_plan"]["distinct_devices"].values()) == offer["robots"]
        )
        possible_cohorts = min(fleet, booked // G["initial_consecutive_lots"])
        exact_eligible = (
            fleet_gate and qualified and crane_gate and possible_cohorts >= G["minimum_independent_builders"]
            and rates["finish_168h"] > 0
        )
        broad_eligible = (
            offer["mode"] == "broad" and offer["robots"] >= G["broad_robot_floor"]
            and qualified and possible_cohorts >= G["minimum_independent_builders"] and rates["finish_168h"] > 0
        )
        rows.append({
            "offer": name, "case": case_name, "year": year, "fleet_packs": fleet, "planned_factory_slots": kit_slots,
            "fleet_schedule_slots": fleet_slots, "upstream_d220_paid_cohorts": crane_capacity, "reserved_d220_cap": crane_booking_limit,
            "original_scheduled_builds": booked, "finish_all_deadlines": round(successful),
            "finish_within_168h": round(booked * rates["finish_168h"]), "occupancy_within_168h_if_legal_release": round(booked * rates["occupancy_168h"]),
            "shell_within_168h": round(booked * rates["shell_168h"]), "balanced_finish_rate": round(rates["finish_168h"], 6),
            "two_builder_4_of_5_independent_illustration": round(pass_at_least_four(rates["finish_168h"])**2, 6),
            "two_builder_4_of_5_shared_shock_illustration": round(joint, 6),
            "binary_exact_plan_screen": int(exact_eligible), "broad_finish_plan_screen": int(exact_eligible or broad_eligible),
            "active_robot_support_assumed": int(qualified),
            "roof_and_fit_paid_site_labor_per_lot_h": labor, "unit_full_site_variable_cost": round(case["cost"] * (base_cost + avg_rework)),
            "full_construction_contract_price_before_late_credit": round(price),
            "revenue": round(booked_revenue), "cash_opex": round(cash_opex), "capex": round(capex + (offer["program_setup"] if not index else 0)),
            "annual_cash": round(cash - (offer["program_setup"] if not index else 0)),
            "cumulative_cash": round(cumulative), "npv_to_date": round(npv), "peak_cash_gap": round(peak)
        })
        assert 0 <= rows[-1]["occupancy_within_168h_if_legal_release"] <= rows[-1]["finish_within_168h"] <= booked
        if exact:
            assert booked <= crane_booking_limit
    return rows


def main():
    cranes = load_cranes()
    schedules = {(name, case): simulate(name, case, cranes) for name in A["offers"] for case in CASES}
    paths = []
    for name, offer in A["offers"].items():
        for case_name, case in CASES.items():
            for ev, weight in event_weights(case):
                for condition, delay in (("no_common_delay", 0), ("common_delay", A["common_delay_sensitivity"]["additional_hours"])):
                    paths.append({"offer": name, "case": case_name, "work_event": ev["name"], "shared_delay_state": condition,
                                  "local_event_weight": round(weight, 6), **site_path(offer, case, ev, additional_delay=delay)})
    lines = [
        "# E-148 replay", "", "Cash and costs in real 2026 USD. Planning screens are conditional. Builder independence and original consecutive starts require field evidence.", "",
        "| Offer | Case | 2036 fleet packs | Scheduled builds | On-time finishes | Exact plan | 2036 revenue $m | Ten-year NPV $m | Peak cash gap $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|"
    ]
    for y in schedules.values():
        row = y[-1]
        lines.append(f"| {row['offer']} | {row['case']} | {row['fleet_packs']} | {row['original_scheduled_builds']:,} | "
                     f"{row['finish_within_168h']:,} | {row['binary_exact_plan_screen']} | {row['revenue']/1e6:.2f} | "
                     f"{row['npv_to_date']/1e6:.2f} | {row['peak_cash_gap']/1e6:.2f} |")
    high = schedules["exact_hands_and_d220", "depicted_high"][-1]
    assert high["year"] == G["score_year"] and high["binary_exact_plan_screen"]
    assert all(row["full_168h"] == 0 for row in paths)
    assert all(sum(p for _, p in event_weights(case)) > 1 - 1e-10 for case in CASES.values())
    market = A["market"]
    tam = market["us_2025_single_family_starts"] * market["eligible_small_detached_site_share"]
    sam = tam * market["first_regional_reach_share"]
    lines.extend([
        "", f"Matched 1,000–2,000 sq ft contracts screen to {tam:,.0f} U.S. starts annually or ${tam*market['value_per_contract']/1e9:.2f}bn. "
        f"The first regional SAM is about {sam:,.0f} annual lots or ${sam*market['value_per_contract']/1e9:.2f}bn excluding land.",
        "", f"High exact-form broker reserves {high['reserved_d220_cap']:,} annual upstream crane cohorts and plans {high['original_scheduled_builds']:,} original starts. "
        f"The paired five-lot illustration is {high['two_builder_4_of_5_independent_illustration']:.1%} under independent lot draws and "
        f"{high['two_builder_4_of_5_shared_shock_illustration']:.1%} with common delay states. These are hypothetical operating mixtures given readiness.",
        "", "The occupancy count presumes an authorized certificate path with the assumed wait. None of these factory and site-preparation scenarios meet the full mobilization-to-occupancy week.", ""
    ])
    write_rows(HERE / "projections/annual.csv", [row for schedule in schedules.values() for row in schedule])
    write_rows(HERE / "projections/site_paths.csv", paths)
    robot_windows = [
        {"case": case_name, "relative_day": day, "max_planned_devices_in_separate_zones": robots,
         "start_elapsed_hour": round(start, 3), "end_elapsed_hour": round(end, 3)}
        for case_name, case in CASES.items() for day, robots, start, end in robot_window(case)
    ]
    write_rows(HERE / "projections/robot_windows.csv", robot_windows)
    (HERE / "projections/summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
