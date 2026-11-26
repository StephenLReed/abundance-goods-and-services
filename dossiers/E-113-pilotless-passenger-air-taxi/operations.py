"""Engineering and operation sensitivities in constant 2026 USD."""

from math import ceil, floor, sqrt

CRUISE_MPH = 140
WEIGHT_N = 2200 * 9.80665
HOVER_KW = WEIGHT_N * sqrt(WEIGHT_N / (2 * 1.18 * 18)) / (1000 * .68 * .93) + 5
CRUISE_KWH_PER_MILE = WEIGHT_N * 1609.344 / (12 * .82 * .93 * 3.6e6) + 5 / CRUISE_MPH

# Scheduled days, slots per day, weather dispatchability, technical dispatchability,
# paid fraction of dispatched legs, occupancy on a paid leg.
UTILIZATION = {
    "low": (240, 4, .75, .86, .70, .45),
    "mature_reference": (300, 8, .85, .92, .78, .64),
    "report_high": (320, 12, .91, .95, .85, .75),
    "series_network": (315, 11, .89, .95, .84, .75),
}


def trip_energy(miles, headwind=0):
    cruise = CRUISE_KWH_PER_MILE * miles * CRUISE_MPH / (CRUISE_MPH - headwind)
    climb = WEIGHT_N * 350 / (.82 * .93 * 3.6e6)
    return HOVER_KW * 2 / 60 + climb + cruise + 4


def energy():
    for miles in (10, 25, 40, 60, 99.4):
        for wind in (0, 30):
            for minutes in (20, 30, 45):
                trip = trip_energy(miles, wind)
                reserve = CRUISE_KWH_PER_MILE * (10 + CRUISE_MPH * minutes / 60) + HOVER_KW / 60
                pack = (trip + reserve) / (.85 * .85)
                yield {
                    "geodesic_statute_miles_used_as_flown_proxy": miles, "modeled_outbound_headwind_mph": wind,
                    "reserve_cruise_minutes": minutes, "engineering_only_time_case": minutes == 20,
                    "trip_kwh": round(trip, 2), "installed_pack_kwh": round(pack, 2),
                    "installed_pack_mass_kg_at_250_wh_per_kg": round(pack / .25),
                    "mean_15_min_grid_kw_at_91_percent": round(trip / .91 / .25),
                    "mean_30_min_grid_kw_at_91_percent": round(trip / .91 / .5),
                }


def leg_rate(utilization):
    days, slots, weather, tech, paid, _ = utilization
    dispatched = days * slots * weather * tech
    return dispatched, dispatched * paid


def airline_units():
    for name, util in UTILIZATION.items():
        dispatched, paid = leg_rate(util)
        for crew, staff, seats in (
            ("piloted", 310000, 4), ("remote_dedicated", 270000, 4),
            ("remote_shared_4_seats", 115000, 4), ("remote_shared_5_seats", 115000, 5),
        ):
            capex = 2200000 * .08 / (1 - 1.08**-8)
            fixed = capex + 280000 + staff
            cost = fixed + dispatched * (190 + trip_energy(40) * .20 / .91)
            riders = paid * seats * util[-1]
            yield {
                "utilization": name, "crew": crew, "available_seats": seats,
                "all_legs_per_tail": round(dispatched), "paid_legs_per_tail": round(paid),
                "riders_per_tail": round(riders), "annual_lifecycle_cost": round(cost),
                "breakeven_per_rider": round(cost / riders, 2),
                "to_break_even_paid_leg_seat_fill_at_195": round(cost / (195 * paid * seats), 3),
                "two_tail_paid_legs": round(2 * paid), "minimum_tails_for_1000": max(2, ceil(1000 / paid)),
                "minimum_tails_for_10000": max(2, ceil(10000 / paid)),
            }


def site_capacity():
    for label, bays, grid_kw, movements, site_delay in (
        ("starter", 2, 420, 6, 5), ("grid_constrained", 4, 650, 12, 5),
        ("mature", 4, 1425, 12, 5), ("community_curfew_and_peaks", 4, 1425, 6, 12),
    ):
        for minutes in (15, 30):
            input_kwh = trip_energy(40) / .91
            parallel = min(bays, floor((grid_kw - 75) * minutes / 60 / input_kwh))
            turns = min(parallel * 60 / (minutes + site_delay), movements / 2)
            yield {
                "site": label, "restorative_charge_minutes": minutes, "parallel_bays": bays,
                "utility_kw_limit": grid_kw, "non_charging_site_kw": 75, "grid_feasible_simultaneous_charges": parallel,
                "max_movements_per_hour": movements, "turns_per_hour_before_bunching": round(turns, 2),
                "planning_turns_per_10_hour_day_at_70_percent": floor(turns * 10 * .70),
            }


def matched_alternatives():
    """Hold the basic 40-mile aircraft mission and demand conventions fixed."""
    dispatched, paid = leg_rate(UTILIZATION["mature_reference"])
    cases = (
        ("piloted_battery", 2200000, 4, 310000, 280000, 190 + trip_energy(40) * .20 / .91, 22, 236),
        ("dedicated_remote_battery", 2200000, 4, 270000, 280000, 190 + trip_energy(40) * .20 / .91, 22, 236),
        ("shared_remote_battery", 2200000, 5, 115000, 280000, 190 + trip_energy(40) * .20 / .91, 22, 195),
        ("piloted_hybrid", 2950000, 4, 310000, 350000, 245, 22, 265),
        ("piloted_helicopter", 2650000, 4, 310000, 410000, 350, 25, 285),
        ("surface_car", 0, 0, 0, 0, 0, 0, 95),
        ("surface_rail", 0, 0, 0, 0, 0, 0, 18),
    )
    for example, air_ground_stages, road_minutes, rail_minutes in (
        ("strong_connection", (9, 12, 9), 105, 85),
        ("good_surface_or_remote_pads", (22, 12, 24), 72, 64),
    ):
        for mode, capital, seats, crew, fixed, unit, stage, fare in cases:
            people = paid * seats * .64
            minute = sum(air_ground_stages) + stage if seats else road_minutes if mode == "surface_car" else rail_minutes
            cost = (capital * .08 / (1 - 1.08**-8) + crew + fixed + dispatched * unit) / people if people else ""
            yield {
                "example": example, "mode": mode, "matched_air_stage_statute_miles": 40 if seats else "",
                "modeled_original_request_to_arrival_minutes": minute,
                "carrier_cost_per_rider_2026_usd": round(cost, 2) if people else "",
                "illustrative_customer_charge": fare, "generalized_cost_at_60_per_hour": fare + minute,
                "starts_per_aircraft_year": round(dispatched) if seats else "",
                "fraction_of_offered_seats_sold_on_paid_legs": .64 if seats else "",
            }
