#!/usr/bin/env python3
"""Run overlap tests and first-decade service procurement and vendor economics."""

import json
from math import ceil
from pathlib import Path
import sys

from access import resolutions, service_examples

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def inherited(arrangements):
    merged = {}
    for key, details in arrangements.items():
        merged[key] = {**merged.get(details.get("inherit"), {}), **details}
    return merged


def installed_air(legs, units):
    full = units["aircraft_seats_per_leg_mean"] * units["air_turns_per_day"] * units["air_operating_days"]
    return ceil(legs / full), ceil(legs / (full * units["air_ready_fraction"]))


def capacity(config, score, plan, activity):
    settings, units = config["costing"], config["costing"]["units"]
    people, households = score["residents"], config["original_households"]
    food = round(people * score["national_food_scope"] * activity)
    housing = round(households * score["national_housing_scope"] * activity)
    mobil = round(people * score["national_mobility_scope"] * activity)
    care = round(people * score["national_primary_care_scope"] * activity)
    boxes = round(food * 12 * plan["food_utilization"])
    occupied = ceil(housing * plan["housing_request"])
    space = ceil(occupied * (1 + config["commissioning"]["housing_reserve_fraction"]))
    owned = ceil(space * plan["new_housing_share"])
    mobility_legs = round(mobil * plan["air_utilization"] * 24)
    flight_legs = 0 if plan["ground"] else mobility_legs
    productive, aircraft = installed_air(flight_legs, units)
    stations = ceil(aircraft / units["aircraft_per_station_equivalent"])
    care_visits = round(care * plan["visits"])
    escalations = round(care_visits * units["machine_care_escalation_fraction"]) if plan["machine"] else 0
    return {
        "food_practical_coverage_people": food, "housing_eligible_households_in_reach": housing,
        "mobility_practical_coverage_people": mobil, "care_practical_coverage_people": care,
        "annual_staple_baskets": boxes, "occupied_housing_units": occupied, "ready_housing_capacity": space,
        "owned_units_target": owned, "leased_units_target": space - owned,
        "passenger_oneway_air_legs": flight_legs, "passenger_oneway_ground_legs": mobility_legs if plan["ground"] else 0,
        "productive_aircraft_equivalents": productive, "owned_aircraft_and_reserve": aircraft,
        "station_equivalents": stations, "annual_primary_assessments": care_visits,
        "annual_supervised_handoffs": escalations,
        "human_handoff_hours": round(escalations * units["escalated_human_hours"]),
    }


def annual_budget(config, access_scores):
    scored = {row["case"]: row for row in access_scores}
    options, units = config["costing"], config["costing"]["units"]
    annual, summary = [], []
    for name, plan in inherited(options["plans"]).items():
        options_funded = []
        previous_owned = previous_air = previous_stations = 0
        for offset in range(options["years"]):
            year = options["first_year"] + offset
            ramp = (.025, .14, .37, .78, 1., 1.02, 1.04, 1.06, 1.08, 1.10)[offset]
            physical = year >= plan["robot_year"]
            demand = capacity(config, scored[plan["access_case"]], plan, ramp)
            owned, aircraft, stations = (demand[f] for f in ("owned_units_target", "owned_aircraft_and_reserve", "station_equivalents"))
            if year == 2035 and plan.get("installed_before_october_2035"):
                required = capacity(config, scored[plan["access_case"]], plan, 1.0)
                ready_housing, installed, open_stations = (required[f] for f in ("owned_units_target", "owned_aircraft_and_reserve", "station_equivalents"))
            else:
                ready_housing, installed, open_stations = owned, aircraft, stations
            ready_housing = max(previous_owned, ready_housing)
            installed = max(previous_air, installed)
            open_stations = max(previous_stations, open_stations)
            new_units = ready_housing - previous_owned + ceil(previous_owned * options["housing_owned_annual_replacement"])
            new_air = installed - previous_air + ceil(previous_air * options["aircraft_lifecycle_annual_replacement"])
            new_stations = open_stations - previous_stations
            previous_owned, previous_air, previous_stations = ready_housing, installed, open_stations
            gross_unit = units["housing_unit_development"] * (1 if physical else 1 + 0.12 * units["housing_unit_development_labor_fraction"])
            capital = new_units * gross_unit + new_air * units["aircraft_capital"] + new_stations * units["station_capital_per_equivalent"]
            startup = plan["setup_cash"] * (.45, .35, .20)[offset] if offset < 3 else 0
            food_unit = units["food_monthly_robot_delivery"] if physical else units["food_monthly_existing_delivery"]
            food = demand["annual_staple_baskets"] * food_unit
            housing = (owned * units["owned_housing_monthly_operations"] +
                       demand["leased_units_target"] * units["housing_monthly_leased_and_utilities"]) * 12
            mobility = (demand["passenger_oneway_air_legs"] * units["air_leg_cost_per_passenger"]
                        + demand["passenger_oneway_ground_legs"] * units["ground_leg_cost_per_passenger"]
                        + stations * units["station_annual_opex"])
            care_unit = units["machine_assessment_unit"] if plan["machine"] else units["clinician_assessment_unit"]
            care = demand["annual_primary_assessments"] * care_unit + demand["human_handoff_hours"] * units["escalation_cost_hourly"]
            care += demand["care_practical_coverage_people"] * units["care_fixed_access_per_covered_year"]
            costs = plan["cost_multiplier"]
            opex = (food + housing + mobility + care) * costs
            capital = (capital + startup) * costs
            reserve = opex * options["operating_reserve_fraction"] * options["reserve_applies_to_cash_opex_fraction"]
            appropriation = round(opex + capital + reserve)
            voluntary = round(plan["funding_2036"] * ramp)
            # Residual Assessment funds are independent of generalized sources and capped by actual care needs.
            health = min(round(care * costs), round(plan.get("dedicated_health_maximum", 0) * ramp)) if year >= 2036 else 0
            options_funded.append({
                "embodiment": name, "year": year, "qualification_of_field_robotics": physical, **demand,
                "housing_units_new_or_replaced": new_units, "aircraft_new_or_replaced": new_air,
                "station_equivalents_new": new_stations, "owned_housing_at_year_end": ready_housing,
                "aircraft_ready_at_year_end": installed, "station_equivalents_at_year_end": open_stations,
                "food_operations_2026": round(food * costs), "housing_operations_2026": round(housing * costs),
                "mobility_operations_2026": round(mobility * costs), "care_operations_2026": round(care * costs),
                "total_program_opex": round(opex), "public_capital_and_startup": round(capital),
                "reserve_commitment": round(reserve), "appropriation_required": appropriation,
                "modeled_general_program_funding": voluntary, "modeled_dedicated_health_receipts": health,
                "fiscal_gap": appropriation - voluntary - health,
            })
        annual.extend(options_funded)
        point = next(r for r in options_funded if r["year"] == 2036)
        summary.append({
            **point, "illustrative_continuous_overlap": scored[plan["access_case"]]["joint_lower"],
            "ten_year_appropriation": sum(r["appropriation_required"] for r in options_funded),
            "ten_year_fiscal_gap": sum(r["fiscal_gap"] for r in options_funded),
            "ten_year_pv": round(sum(r["appropriation_required"]/(1+options["discount"])**i
                                     for i, r in enumerate(options_funded, 1))),
        })
    return annual, summary


def commissioning(config, score):
    build = config["commissioning"]
    plan = config["costing"]["plans"]["depicted_high"]
    target = capacity(config, score, plan, 1)
    aircraft_need = ceil(target["owned_aircraft_and_reserve"] * build["fleet_required_before_opening_fraction"])
    housing_need = target["owned_units_target"]
    f = h = 0
    for y, fleet, home in zip(build["years"], build["hypothesized_fleet_delivery_per_year"],
                              build["hypothesized_housing_new_supply_per_year"], strict=True):
        f += fleet
        h += home
        yield {
            "planning_year_before_original_opening": y,
            "illustrative_added_aircraft": fleet, "illustrative_cumulative_aircraft": f,
            "aircraft_to_have_before_october_2035": aircraft_need,
            "additional_aircraft_capacity_still_required": max(0, aircraft_need - f),
            "illustrative_added_owned_units": home, "illustrative_cumulative_owned_units": h,
            "owned_housing_units_to_have_by_opening": housing_need,
            "additional_owned_housing_still_required": max(0, housing_need - h),
        }


def air_stresses(config, score):
    units = config["costing"]["units"]
    for origin, scope in (("source_minimum", .8), ("depicted_expected_air_scope", score["national_mobility_scope"])):
        n = round(score["residents"] * scope)
        for exercise in (.05, .10, .25, .50, 1.0):
            legs = round(n * exercise * 24)
            active, fleet = installed_air(legs, units)
            yield {
                "scope": origin, "residents_with_nominal_availability": n, "annual_average_exercise": exercise,
                "annual_passenger_legs": legs, "productive_aircraft": active, "fleet_including_unready": fleet,
                "standalone_annual_leg_opex": round(legs * units["air_leg_cost_per_passenger"]),
                "standalone_fleet_capital": fleet * units["aircraft_capital"],
            }


def vendor(config):
    offer, term = config["offer"], config["term"]
    mark = 2036 - term["first_year"] + 1
    annual, summary = [], []
    for name, settings in config["cases"].items():
        us, ex = plan_account_sales(
            offer, settings, mark, active_target=config["high_target"] if name == "depicted_high" else None,
            robotics_delay=name == "robotics_delay",
        )
        result = list(simulate(term, offer, settings, us, ex))
        annual.extend({"case": name, **r} for r in result)
        row, last = result[mark-1], result[-1]
        summary.append({
            "case": name, "us_active_2036": row["us_active_end"], "export_active_2036": row["non_us_active_end"],
            "revenue_2036": row["revenue_us"] + row["revenue_non_us"], "cash_2036": row["cash_flow_before_tax_debt"],
            "ten_year_npv": last["npv_including_year_zero"], "peak_cash_deficit": last["peak_cash_deficit"],
        })
    return annual, summary


def main():
    config = json.loads((HERE / "assumptions.json").read_text())
    regional, scores = resolutions(config)
    high = next(r for r in scores if r["case"] == "depicted_high")
    public_cash, public_summary = annual_budget(config, scores)
    vendor_annual, vendor_summary = vendor(config["vendor"])
    for label, rows in {
        "regional_scope": regional, "coverage_scores": scores, "first_year_commissioning": list(commissioning(config, high)),
        "air_utilization": list(air_stresses(config, high)), "public_annual": public_cash,
        "service_examples": list(service_examples()),
        "public_summary": public_summary, "vendor_annual": vendor_annual, "vendor_summary": vendor_summary,
    }.items():
        write_rows(HERE / "projections" / f"{label}.csv", rows)
    print("Passing linked four-service coverage:", ", ".join(r["case"] for r in scores if r["national_exact_pass"]))


if __name__ == "__main__":
    main()
