"""Replay qualifying homes, public and private cash, and independent audit margins."""

import csv
import json
from math import ceil, comb
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())


def stock_reference():
    with (ROOT / CONFIG["e133_path"]).open(newline="") as stream:
        return {int(r["calendar_year"]): (int(r["us_active_households"]), int(r["global_first_system_shipments"]))
                for r in csv.DictReader(stream) if r["prices"] == "reference"}


def annual(reference):
    for offer_name, offer in CONFIG["offers"].items():
        for case_name, case in CONFIG["cases"].items():
            yield from finances(offer_name, offer, case_name, case, reference)


def finances(offer_name, offer, case_name, case, reference):
    launch = offer["setup_cost"] * case["cost_factor"]
    active = first_placed = 0
    cumulative_cost = launch
    present_cost = launch
    cumulative_cash = -launch
    npv_cash, peak_cash = -launch, launch
    working_capital = 0
    for year in range(CONFIG["first_year"], CONFIG["final_year"] + 1):
        idx = year - CONFIG["first_year"]
        is_high = case_name.startswith("depicted_high")
        high_national_homes = CONFIG["us_occupied_homes_2036"]
        coverage = (round(high_national_homes * offer["depicted_intended_availability_fraction"]) if is_high
                    else offer["serviceable_households_base"] if case_name in ("base", "downside")
                    else offer["serviceable_households_central"])
        continuation = offer["retention"] + case["retention_delta"]
        conversion = offer["conversion"] + case["conversion_delta"]
        retained = round(active * continuation)
        swaps = round(retained * offer["annual_swap_rate"])
        if is_high:
            target = round(high_national_homes * offer["depicted_fraction_all_us_homes"] *
                           CONFIG["national_rollout_fraction"][idx])
            requested = ceil(max(0, target - retained) / conversion)
        else:
            requested = round(offer["central_gross_intake"][idx] * case["placement_factor"])
            target = min(coverage, retained + round(requested * conversion))
        automated = year >= case["routine_automation"]
        standard = offer["regular_pre_automation_slots"]
        if automated:
            capacity = offer["regular_post_first_slots"] * offer["post_supply_growth"] ** (year - case["routine_automation"])
            standard = min(round(capacity), offer["regular_max_slots"])
        contracted = max(0, requested + swaps - standard) if case.get("added_supply") else 0
        swaps_served = min(swaps, standard + contracted)
        unmet_swaps = swaps - swaps_served
        first = min(requested, standard + contracted - swaps_served, ceil(max(0, coverage - retained) / conversion))
        first_placed += first
        end_active = min(coverage, retained - unmet_swaps + round(first * conversion))
        equivalent_homes = (active + end_active) / 2
        purchased_device = offer["acquisition_after"] if automated else offer["acquisition_before"]
        annual_support = offer["support_after"] if automated else offer["support_before"]
        factor = case["cost_factor"]
        first_cost = first * purchased_device * factor
        swap_cost = swaps_served * purchased_device * offer["replacement_cost_fraction"] * factor
        support_cost = equivalent_homes * annual_support * factor
        admin_cost = (offer["first_year_administration"] * (1 + offer["admin_growth"]) ** idx
                      + equivalent_homes * offer["admin_per_active"]) * factor
        capacity_cost = contracted * offer["expansion_capex_per_slot"] * factor
        outlay = first_cost + swap_cost + support_cost + admin_cost + capacity_cost
        cumulative_cost += outlay
        present_cost += outlay / (1 + CONFIG["real_discount_rate"]) ** (idx + 1)
        revenue = first * offer["private_equipment_price"] + equivalent_homes * offer["private_annual_price"]
        if case_name == "downside":
            revenue *= 0.90
        wc = 0.10 * revenue
        cash = revenue - outlay - (wc - working_capital)
        cumulative_cash += cash
        npv_cash += cash / (1 + CONFIG["real_discount_rate"]) ** (idx + 1)
        peak_cash = max(peak_cash, -cumulative_cash)
        public_need = outlay if offer["public"] else 0
        available_reference, global_units = reference[year]
        yield {
            "offer": offer_name, "case": case_name, "year": year,
            "planned_reachable_homes": coverage, "active_target": target, "active_end": end_active,
            "qualified_conversion": round(conversion, 4),
            "new_household_placements_wanted": requested, "new_household_placements": first,
            "all_household_placements_to_date": first_placed, "replacement_units": swaps_served, "unfilled_replacements": unmet_swaps,
            "planned_standard_slots": standard, "additional_contracted_slots": contracted, "physical_automation_gate_assumed": automated,
            "program_hardware_and_setup_outlay": round(first_cost), "service_and_swap_outlay": round(support_cost + swap_cost),
            "administration": round(admin_cost), "capacity_expansion": round(capacity_cost), "total_annual_operating_outlay": round(outlay),
            "initial_program_cost_excluded_from_annual": round(launch),
            "cumulative_cost_including_initial": round(cumulative_cost), "discounted_cost_including_initial": round(present_cost),
            "public_annual_appropriation_including_reserve": round(public_need * (1 + CONFIG["public_appropriation_reserve"])),
            "federal_share_of_annual_appropriation": round(public_need * (1 + CONFIG["public_appropriation_reserve"]) * CONFIG["federal_fraction_of_public_budget"]),
            "private_revenue": round(revenue), "private_annual_cash": round(cash) if not offer["public"] else 0,
            "private_npv": round(npv_cash) if not offer["public"] else 0,
            "private_peak_deficit": round(peak_cash) if not offer["public"] else 0,
            "reference_e133_us_homes": available_reference, "reference_e133_global_first_shipments": global_units,
            "annual_program_units_as_share_of_e133_global_first_flow": round((first + swaps_served) / global_units, 6),
        }
        active, working_capital = end_active, wc


def lower_binomial(success, n, alpha):
    # Exact one-sided lower confidence bound for independent draws.
    if success == 0:
        return 0
    low, high = 0.0, success / n
    for _ in range(46):
        p = (low + high) / 2
        tail = sum(comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(success, n + 1))
        if tail < alpha:
            low = p
        else:
            high = p
    return (low + high) / 2


def cohort_fixture():
    for scenario, second_success in (("tight_fails_confidence", 390), ("sufficient_margin", 435)):
        for state, frame, passed in (("A", 6500, 465), ("B", 5200, second_success)):
            n = 500
            bound = lower_binomial(passed, n, 0.025)
            yield {
                "case": scenario, "state": state, "occupied_recipient_frame": frame,
                "independent_audit_n": n, "audit_joint_eligibility_and_activity_pass": passed,
                "point_estimated_qualifying_households": round(frame * passed / n),
                "simultaneous_conservative_lower_households": int(frame * bound),
            }


def cohort_summary(fixtures):
    for case in sorted({row["case"] for row in fixtures}):
        rows = [row for row in fixtures if row["case"] == case]
        point = sum(row["point_estimated_qualifying_households"] for row in rows)
        lower = sum(row["simultaneous_conservative_lower_households"] for row in rows)
        minimum = min(row["simultaneous_conservative_lower_households"] for row in rows)
        yield {
            "case": case, "total_point_count": point, "total_simultaneous_lower_count": lower,
            "smallest_state_lower_count": minimum, "count_gates_pass": lower >= 10000 and minimum >= 1000,
        }


def workload_fixture():
    for state in ("A", "B"):
        for family in ("carry_put_away", "surface_care"):
            success = 25 if state == "B" and family == "surface_care" else 27
            yield {
                "state": state, "family": family, "original_scheduled_trials": 30,
                "succeeded_in_original_window": success, "passes_85_pct": success / 30 >= 0.85,
            }


def displacement():
    for fulfilled in (100000, 1000000, 6000000):
        gross_active = round(0.82 * fulfilled)
        for substitution in (0.30, 0.60, 0.85):
            demand_gain = round(gross_active * (1 - substitution))
            for supply_displacement in (0, 0.10, 0.25):
                induced = demand_gain - round(fulfilled * supply_displacement)
                yield {
                    "gross_funded_placements": fulfilled,
                    "gross_active_funded_households": gross_active,
                    "share_otherwise_active": substitution,
                    "independent_other_households_displaced_per_placement": supply_displacement,
                    "net_incremental_active_households": induced,
                    "national_household_share_change_pp": round(induced * 100 / CONFIG["us_occupied_homes_2036"], 5),
                }


def national_sensitivity(years):
    base = CONFIG["offers"]["public_standard_issue"]
    context = sorted([row for row in years if row["offer"] == "public_standard_issue"
                      and row["case"] == "depicted_high_funded"], key=lambda row: row["year"])
    target = next(row for row in context if row["year"] == CONFIG["target_year"])
    reference_outlay = target["total_annual_operating_outlay"]
    prior = next(row for row in context if row["year"] == CONFIG["target_year"] - 1)
    home_years = (prior["active_end"] + target["active_end"]) / 2
    units = target["new_household_placements"] + target["replacement_units"] * base["replacement_cost_fraction"]
    for kit in (1200, 1800, 2850, 4000):
        for support in (300, 430, 600, 900):
            shifted = (reference_outlay + (kit - base["acquisition_after"]) * units
                       + (support - base["support_after"]) * home_years)
            yield {
                "kit_and_setup_usd": kit, "ongoing_support_per_active_home_year_usd": support,
                "target_active_homes": target["active_end"], "year": target["year"],
                "unreserved_outlay": round(shifted),
                "appropriation_with_reserve": round(shifted * (1 + CONFIG["public_appropriation_reserve"])),
            }


def availability_sensitivity():
    home_tam = CONFIG["us_occupied_homes_2036"]
    funded = CONFIG["offers"]["public_standard_issue"]
    coverage = round(home_tam * funded["depicted_intended_availability_fraction"])
    active = round(home_tam * funded["depicted_fraction_all_us_homes"])
    conversion = funded["conversion"] + CONFIG["cases"]["depicted_high_funded"]["conversion_delta"]
    for requested in (0.10, 0.15, 0.20, 0.25, 0.30):
        need = round(coverage * requested)
        yield {
            "planned_reachable_homes": coverage, "active_demand_share_reachable": requested,
            "desired_active_homes": need, "funded_active_homes": active,
            "unserved_active_demand": max(0, need - active),
            "incremental_unplanned_gross_household_placements": ceil(max(0, need - active) / conversion),
        }


def main():
    fixtures = list(cohort_fixture())
    finances_by_year = list(annual(stock_reference()))
    for name, rows in (
        ("annual", finances_by_year), ("synthetic_recipient_audit", fixtures),
        ("synthetic_state_counts", cohort_summary(fixtures)), ("synthetic_tasks", workload_fixture()),
        ("induced_adoption", displacement()), ("national_cost_sensitivity", national_sensitivity(finances_by_year)),
        ("available_supply_sensitivity", availability_sensitivity()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(rows))


if __name__ == "__main__":
    main()
