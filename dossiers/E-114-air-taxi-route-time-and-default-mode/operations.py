"""Route geometry, representative battery sizing and capacity arithmetic for E-114."""

from math import ceil, sqrt
from statistics import NormalDist

DAY_YEAR = 300
CLOSED_DAYS = 65
REFERENCE_WEIGHT = 2200 * 9.80665
HOVER_KW = REFERENCE_WEIGHT * sqrt(REFERENCE_WEIGHT / (2 * 1.18 * 18)) / (1000 * .68 * .93) + 5
BASE_KWH_PER_KM = REFERENCE_WEIGHT * 1000 / (12 * .82 * .93 * 3.6e6)
REFERENCE_KPH = 140 * 1.609344

# Scene-specific terminal allowance, retained for the approved geometry replay.
TERMINAL_MINUTES = 6
TERMINAL_KPH = 90


def stage(distance, route_factor, cruise, headwind):
    flown = distance * route_factor
    terminal_km = TERMINAL_MINUTES * TERMINAL_KPH / 60
    cruise_km = flown - terminal_km
    return TERMINAL_MINUTES + 60 * cruise_km / (cruise - headwind)


def stage_replay():
    for factor, wind in ((1, 0), (1.10, 0), (1.10, 30), (1.20, 45)):
        needed = (160 * factor - 9) * 60 / 34 + wind
        for speed in (240, 260, 280, 287, 300, 322, needed):
            yield {
                "geodesic_km": 160, "flown_km": round(160 * factor, 2), "headwind_kph": wind,
                "cruise_tas_kph": round(speed, 2), "exact_40_minimum_tas_kph": round(needed, 2),
                "stage_min": round(stage(160, factor, speed, wind), 2),
                "exact_tas_sensitivity": speed == needed,
            }


def battery_replay():
    # Simplified matched-speed drag sensitivity, with equal induced and profile drag at reference cruise.
    fixed_kwh = HOVER_KW * 2 / 60 + REFERENCE_WEIGHT * 350 / (.82 * .93 * 3.6e6) + 4
    for factor, wind, speed in ((1, 0, REFERENCE_KPH), (1, 0, 280), (1.10, 30, 325), (1.20, 45, 322)):
        r = speed / REFERENCE_KPH
        drag = (r**2 + r**-2) / 2
        at_speed = BASE_KWH_PER_KM * drag + 5 / speed
        trip = fixed_kwh + (160 * factor - 9) * speed / (speed - wind) * at_speed
        for reserve in (20, 30, 45):
            reserve_kwh = (16.09344 + speed * reserve / 60) * at_speed + HOVER_KW / 60
            installed = (trip + reserve_kwh) / (.85 * .85)
            for density in (.25, .32, .40):
                mass = installed / density
                yield {
                    "distance_km": 160, "route_factor": factor, "headwind_kph": wind,
                    "cruise_tas_kph": round(speed, 1), "stage_min": round(stage(160, factor, speed, wind), 1),
                    "reserve_cruise_minutes": reserve, "engineering_sensitivity_only": reserve == 20,
                    "trip_kwh": round(trip, 1), "installed_kwh": round(installed, 1),
                    "installed_wh_per_kg_assumed": round(density * 1000), "estimated_pack_kg": round(mass),
                    "mass_left_for_airframe_and_everything_except_pack_and_400_kg_payload": round(2200 - mass - 400),
                    "average_grid_kw_to_restore_20_min_at_91_percent": round(trip / .91 / (20/60)),
                }


def journey_replay():
    for label, stages, flight, distance, road_speed, road_ends in (
        ("door_adjacent", (3, 4, 3, 2), 40, 175, 105, 6),
        ("prepared_average", (20, 13, 8, 15), 42, 184, 92, 6),
        ("long_access_and_headwind", (25, 20, 12, 25), 48, 192, 82, 10),
    ):
        air = sum(stages) + flight
        road = 60 * distance / road_speed + road_ends
        saved = road - air
        for shared in (1, 2, 4):
            for fare in (0, 175, 250, 350):
                outlay = fare + 15 - 75 / shared
                yield {
                    "catchment_scenario": label, "air_stage_minutes": flight, "air_door_minutes": air,
                    "road_door_minutes": round(road, 1), "air_minutes_saved": round(saved, 1),
                    "people_sharing_75_dollar_car": shared, "flight_fare_per_person": fare, "air_ground_access_per_rider": 15,
                    "value_of_time_needed_usd_hour": round(outlay * 60 / saved, 2),
                    "fare_ceiling_at_dot_28_2_dollars_hour": round(75 / shared + 28.2 * saved / 60 - 15, 2),
                }


def source_capacity():
    for daily in (200, 1000, 5000):
        target = daily // 2 + 1
        per_dispatch = 5 * .64 * .78
        yield {
            "eligible_completed_daily": daily, "minimum_daily_riders_for_strict_majority": target,
            "dispatched_daily_legs": ceil(target / per_dispatch),
            "assigned_aircraft": ceil(target / (8 * .85 * .92 * per_dispatch)),
            "annual_funding_at_249_per_boarding": target * DAY_YEAR * 249,
        }


def corridor(pairs, demand_before_addition, induced, share, seats, fill, occupied,
             slots, weather, technical, active_fraction, funded_fraction, public_cost, closed_day_fraction=.35):
    """Capacity summed over similarly sized local cohorts, retaining integer pair bottlenecks."""
    universe = ceil(demand_before_addition * (1 + induced))
    closed_demand = ceil(demand_before_addition * closed_day_fraction)
    annual_demand = universe * DAY_YEAR + closed_demand * CLOSED_DAYS
    goal = ceil(annual_demand * share / DAY_YEAR)
    assert goal * DAY_YEAR > annual_demand / 2
    riders_per_leg = seats * fill * occupied
    dispatched = ceil(goal / riders_per_leg)
    aircraft = ceil(dispatched / (slots * weather * technical * active_fraction))
    return {
        "corridors": pairs, "baseline_person_journeys_per_pair_day": demand_before_addition,
        "person_journeys_per_pair_open_day_with_induced_demand": universe,
        "person_journeys_per_pair_closed_day": closed_demand, "target_air_person_journeys_per_pair_open_day": goal,
        "minimum_dispatched_legs_per_pair_day": dispatched, "minimum_aircraft_per_pair": aircraft,
        "total_eligible_person_journeys_annually": annual_demand * pairs,
        "total_air_boardings_annually": goal * pairs * DAY_YEAR,
        "operating_movements_annually": 2 * dispatched * pairs * DAY_YEAR,
        "assigned_aircraft_all_pairs": aircraft * pairs,
        "funded_boardings_annually": round(goal * pairs * DAY_YEAR * funded_fraction),
        "annual_fare_free_procurement_cost": round(goal * pairs * DAY_YEAR * funded_fraction * public_cost),
    }


SHORT_AIRCRAFT = (5, .76, .85, 11, .89, .95, .88)
LONG_AIRCRAFT = (5, .76, .85, 7, .86, .93, .88)
NETWORK_COHORTS = (
    ("constrained_surface_short", 48, 260, .22, .57, SHORT_AIRCRAFT, 180),
    ("airport_and_corridor_short", 36, 370, .18, .56, SHORT_AIRCRAFT, 180),
    ("limited_long_connection", 36, 240, .20, .55, LONG_AIRCRAFT, 240),
)


def network():
    for name, pairs, demand, induced, share, airframe, price in NETWORK_COHORTS:
        for stress, demand_shift, fill_scale, weather_cut, cost_fraction, closed_demand in (
            ("series_capacity", 1, 1, 0, .65, .35),
            ("more_induced_trips_and_bad_weather", 1.15, .92, .08, .65, .35),
            ("farefree_all_riders", 1.21, 1, 0, 1, .35),
            ("surface_demand_persists_on_days_without_air", 1, 1, 0, .65, 1),
        ):
            seats, fill, occupied, slots, weather, technical, active = airframe
            result = corridor(pairs, round(demand * demand_shift), induced, share, seats, fill * fill_scale, occupied,
                              slots, weather - weather_cut, technical, active, cost_fraction, price, closed_demand)
            yield {
                "cohort": name, "scenario": stress, "planned_majority_market_share": share,
                "public_procurement_per_boarding": price, **result,
                "network_site_average_movements_hour_at_four_sites_for_two_routes": round(
                    result["minimum_dispatched_legs_per_pair_day"] / 12, 2
                ),
                "within_e113_short_distance_class": airframe == SHORT_AIRCRAFT,
            }


def national_denominator_stress():
    for year, comparable_recorded_trips in ((2017, 75479221016), (2022, 65214902427)):
        proxy_majority = comparable_recorded_trips // 2 + 1
        seat_yield = 11 * .89 * .95 * .88 * 5 * .76 * .85 * DAY_YEAR
        yield {
            "household_diary_vintage": year, "observed_weighted_derived_distance_trips_10_100_miles": comparable_recorded_trips,
            "half_plus_one_arithmetic_only": proxy_majority,
            "minimum_tail_equivalents_at_high_benchmark": ceil(proxy_majority / seat_yield),
            "farefree_cost_if_180_per_rider": proxy_majority * 180,
        }


def mode_survey_precision():
    # One-sided familywise 95% approximation. Real survey design uses its own replicates.
    z = NormalDist().inv_cdf(1 - .05 / 4)
    for expected in (.55, .56, .57):
        for unknown in (0, .05, .10):
            for design_effect in (1, 1.6, 2.2):
                confirmed = expected * (1 - unknown)
                gap = confirmed - .5
                n = ceil(design_effect * z**2 / (4 * gap**2)) if gap > 0 else ""
                yield {
                    "air_fraction_among_observed_modes": expected, "unknown_mode_fraction": unknown,
                    "conservative_air_fraction_all_completed": round(confirmed, 4),
                    "unknowns_if_all_air_upper_bound": round(confirmed + unknown, 4),
                    "assumed_survey_design_effect": design_effect,
                    "approx_min_completed_sample_per_pair_for_95_percent_simultaneous_lower_bound": n,
                }
