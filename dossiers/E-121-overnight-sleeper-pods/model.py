"""Replay three regional overnight delivery businesses and the independent series scale."""

from collections import defaultdict
from csv import DictReader
from math import ceil
from pathlib import Path
import sys

import national

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import simulate, write_rows

START, TARGET, PAID_YEARS = 2027, 2036, 10
DISCOUNT, WORKING_CAPITAL = 0.12, 0.08
PARAM = {
    "base": (0.96, 1.13, 2042, 0),
    "central": (1.0, 1.0, 2035, 0),
    "series_high": (1.0, 0.91, 2031, 0),
    "weaker_demand_and_late_permission": (0.83, 1.23, 2047, 2),
    "delayed_physical_automation": (1.0, 1.0, 2047, 0),
    "series_without_early_physical_automation": (1.0, 0.91, 2047, 0),
}


def commercial_inputs():
    with (HERE / "commercial_assumptions.csv").open(newline="") as inputs:
        for row in DictReader(inputs):
            yield {
                k: v if k == "product" else float(v) if k == "share_of_per_run_cost_automatable" else int(v)
                for k, v in row.items()
            }


def service_economics(offer, case, x):
    fare_ratio, cost_weight, robot_year, permission_delay = PARAM[case]
    reach = {"base": "base", "series_high": "high", "series_without_early_physical_automation": "high"}.get(case, "central")
    target = offer[f"{reach}_route_target_2036"]
    first_paid = offer[f"{reach}_first_paid"] + permission_delay
    product = offer["product"]
    qualified_automation_cost_fraction = offer["share_of_per_run_cost_automatable"]
    nominal_fare = x["fare"]
    drop = 0.13 if permission_delay else 0
    completion = x["completion"] - drop / 4
    take_up = x["paid_fraction_of_operated_inventory"] - drop
    launch_plant_cost = x["vehicle_capital"]
    station_fitout_per_route = x["station_capital_per_line"]
    nights, beds = x["nights_each_way"], x["offered_berths_per_departure"]
    routes = fleet = 0
    invested_design = offer["initial_design_cash"] * cost_weight
    design_year_count = first_paid - START
    cash = npv = peak = previous_working = 0
    full_horizon = first_paid + PAID_YEARS
    for year in range(START, full_horizon):
        design = invested_design / design_year_count if year < first_paid else 0
        additions = asset_capex = fitout = station_cost = run_cost = guest_cost = gross = required_fare = 0
        operational_departures = occupied = departures = 0
        if year >= first_paid:
            progress = (year - first_paid + 1) / (max(first_paid, TARGET) - first_paid + 1)
            after = max(0, year - TARGET)
            end_goal = min(offer["us_candidate_corridors"], ceil(progress * target) if not after else target + ceil(after * target * 0.14))
            additions = max(0, min(offer["calendar_per_route_build_cap"], end_goal - routes))
            route_years = routes + additions / 2
            routes += additions
            needed = ceil(routes * 2.5)
            asset_capex = max(0, needed - fleet) * launch_plant_cost * cost_weight
            fleet = needed
            fitout = additions * station_fitout_per_route * cost_weight
            departures = round(route_years * nights * 2 * 52)
            operational_departures = round(departures * completion)
            occupied = int(operational_departures * beds * take_up)
            automated_fraction = qualified_automation_cost_fraction if year >= robot_year else 0
            run_cost = operational_departures * offer["physical_cost_per_run"] * cost_weight * (1 - automated_fraction)
            guest_cost = occupied * offer["avoidable_paid_cost_per_guest"] * cost_weight * (1 - automated_fraction)
            station_cost = route_years * offer["station_and_track_commitment_per_active_route"] * cost_weight
            gross = occupied * nominal_fare * fare_ratio
            required_fare = (run_cost + guest_cost + station_cost) / occupied if occupied else 0
        working = gross * WORKING_CAPITAL
        outlays = design + asset_capex + fitout + station_cost + run_cost + guest_cost
        delta = gross - outlays - (working - previous_working)
        cash += delta
        npv += delta / (1 + DISCOUNT) ** (year - START)
        peak = max(peak, -cash)
        previous_working = working
        yield {
            "product": product, "case": case, "year": year, "commercial_year": max(0, year - first_paid + 1),
            "new_routes": additions, "active_routes_end": routes, "fleet_end_including_spares": fleet,
            "scheduled_physical_departures": departures, "operated_departures": operational_departures,
            "paid_berths": occupied, "revenue": round(gross), "design_and_certification": round(design),
            "new_asset_capex": round(asset_capex), "station_and_depot_fitout": round(fitout),
            "running_and_turn_cost": round(run_cost), "incremental_passenger_services": round(guest_cost),
            "station_track_and_booked_slots": round(station_cost),
            "cash_outlay_pre_working": round(outlays),
            "least_operating_fare_excluding_capital": round(required_fare, 2),
            "cash_year": round(delta), "peak_external_cash": round(peak), "npv_2027": round(npv),
        }


def provider_cases():
    """Separate the physical compartment supplier and segment reservation enterprise."""
    for offer in (
        {"offer": "certified_rail_berth_interiors", "annual_us_fee": 975_000, "annual_account_cost": 510_000,
         "acquisition_and_onboarding_cost": 159_000, "first_year_fixed_opex": 3_200_000, "fixed_opex_annual_growth": 0.03,
         "ongoing_capex_per_active_account": 65_000, "initial_investment": 18_000_000, "us_sam": 450,
         "export_sam": 620, "export_price_fraction": 0.93, "first_year": 2030, "central_2036": 28, "high_2036": 95},
        {"offer": "rail_and_coach_inventory_orchestration", "annual_us_fee": 165_000, "annual_account_cost": 57_000,
         "acquisition_and_onboarding_cost": 16_000, "first_year_fixed_opex": 1_100_000, "fixed_opex_annual_growth": 0.035,
         "ongoing_capex_per_active_account": 4_400, "initial_investment": 4_100_000, "us_sam": 270,
         "export_sam": 510, "export_price_fraction": 0.88, "first_year": 2028, "central_2036": 27, "high_2036": 80},
    ):
        for case, (fare_factor, cost_weight, robot_year, delay) in PARAM.items():
            high = case in {"series_high", "series_without_early_physical_automation"}
            goal = offer["high_2036"] if high else offer["central_2036"]
            if case == "base":
                goal = max(1, round(goal * 0.48))
            first = offer["first_year"] + delay
            years_before = TARGET + 1 - first
            term = {"operating_years": PAID_YEARS, "first_year": first,
                    "working_capital_fraction_of_revenue": WORKING_CAPITAL, "discount_rate": DISCOUNT}
            churn = 0.05 if case != "weaker_demand_and_late_permission" else 0.12
            weights = [max(0.18, min(1.5, (y + 1) / years_before)) for y in range(PAID_YEARS)]
            normalized = sum(w * (1 - churn) ** (years_before - 1 - j) for j, w in enumerate(weights[:years_before]))
            if delay:
                goal = max(1, round(goal * 0.45))
            new_us = [max(1, ceil(w * goal / normalized)) for w in weights]
            exports = [0 if j<3 else new//3 for j, new in enumerate(new_us)]
            model_p = {
                **offer,
                "annual_account_cost": offer["annual_account_cost"] * (
                    0.86 if robot_year<=2031 and offer["offer"]=="certified_rail_berth_interiors" else 1.0
                ),
            }
            case_p = {"churn": churn, "cost_multiplier": cost_weight, "price_multiplier": fare_factor}
            for r in simulate(term, model_p, case_p, new_us, exports):
                yield {"offer": offer["offer"], "case": case, "addressable_us_end_stock": offer["us_sam"],
                       "addressable_ex_us_end_stock": offer["export_sam"], **r}


def route_market(offers, cases):
    inputs = {r["product"]: r for r in offers}
    for row in cases:
        if row["case"] != "central":
            continue
        x = inputs[row["product"]]
        available = x["us_candidate_corridors"] * row["nights_each_way"] * 104 * row["offered_berths_per_departure"]
        realistic_gross = available * row["completion"] * row["paid_fraction_of_operated_inventory"] * row["fare"]
        yield {"product": x["product"], "candidate_us_corridors": x["us_candidate_corridors"],
               "hopeful_non_us_candidates_unqualified": x["international_candidate_corridors"],
               "annual_unconstrained_us_berths": available, "gross_us_tam_at_full_occupancy": available * row["fare"],
               "modeled_gross_us_ceiling_at_central_rates": round(realistic_gross), "illustrative_one_way_miles": x["one_way_miles"]}


def funding_gap(rows_by_case):
    for rows in rows_by_case:
        final = rows[-1]
        pv_ticketed = sum(r["paid_berths"] / (1 + DISCOUNT) ** (r["year"] - START) for r in rows)
        pv_operated = sum(r["operated_departures"] / (1 + DISCOUNT) ** (r["year"] - START) for r in rows)
        gap = max(0, -final["npv_2027"])
        yield {
            "product": final["product"], "case": final["case"], "gap_npv_at_2027": gap,
            "equivalent_constant_external_support_per_operated_departure": round(gap / pv_operated, 2) if pv_operated else "",
            "equivalent_constant_external_support_per_occupied_berth": round(gap / pv_ticketed, 2) if pv_ticketed else "",
        }


def main():
    market = national.capacity(national.market_cases())
    scenarios = {(x["case"], x["product"]): x for x in market}
    offers = list(commercial_inputs())
    service = []
    for offer in offers:
        for case in PARAM:
            scope = "series_high" if case.startswith("series") else "base" if case=="base" else "central"
            service.extend(service_economics(offer, case, scenarios[scope,offer["product"]]))
    summarized = []
    by_scope = defaultdict(list)
    for r in service:
        by_scope[r["product"], r["case"]].append(r)
    for rows in by_scope.values():
        current = next(r for r in rows if r["year"] == TARGET)
        summarized.append({
            **current, "permission_and_market_gate_year": next(r["year"] for r in rows if r["commercial_year"]),
            "first_year_with_paid_berths": next((r["year"] for r in rows if r["paid_berths"]), ""),
                           "ten_paid_year_npv_2027": rows[-1]["npv_2027"],
                           "ten_paid_year_peak_external_cash": rows[-1]["peak_external_cash"]})
    for label, rows in {
        "source_forecast": list(national.source_probability_rows()),
        "source_schedule_snapshot": list(national.observed("SP00-schedule-observations.csv")),
        "source_ridership": list(national.observed("SP00-ridership-observations.csv")),
        "national_cases": market, "pair_allocations": list(national.matched_capacity_examples(market)),
        "service_cash_flow": service, "service_summary": summarized,
        "addressable_route_market": list(route_market(offers, market)),
        "ten_year_funding_gap": list(funding_gap(by_scope.values())),
        "interior_and_inventory_cash_flow": list(provider_cases()),
    }.items():
        write_rows(HERE / "projections" / f"{label}.csv", rows)


if __name__ == "__main__":
    main()
