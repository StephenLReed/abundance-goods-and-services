"""Spatial screens and request-capacity arithmetic for the E-115 design."""

from math import ceil, comb, pi

SERVICE_DAYS = 320
OPEN_HOURS = 12
TARGET = .80


def geometry():
    for design, diameter, controlling_d, kg in (
        ("light_sensitivity", 7, 8, 650), ("reference", 11, 13, 2200), ("larger", 14, 15, 3000),
    ):
        safety = (2.5 * controlling_d)**2
        yield {
            "design": design, "propulsor_diameter_m": diameter, "aircraft_controlling_d_m": controlling_d,
            "gross_kg": kg, "square_tlof_sqm": diameter**2, "square_fato_sqm": (2 * diameter)**2,
            "square_safety_sqm": round(safety, 2), "circle_safety_sqm": round(pi / 4 * safety, 2),
            "square_safety_to_2025_median_new_single_family_floor_ratio": round(safety / (2142 / 10.76391), 2),
            "static_screen_kn": round(kg * 9.80665 / 1000, 2),
            "one_point_five_load_screen_kn": round(1.5 * kg * 9.80665 / 1000, 2),
            "floor_to_12m_gain_horizontal_approach_sensitivity_m": 8 * 12,
        }


def reach():
    for speed, wind, route_shape in ((150, 0, 1), (150, 20, 1.1), (150, 35, 1.25)):
        for fixed in (2, 3, 4):
            radius = (5 - fixed) * (speed - wind) / 60 / route_shape
            yield {
                "airborne_tas_kph": speed, "outbound_headwind_kph": wind, "flown_to_direct_ratio": route_shape,
                "fixed_launch_approach_and_clearance_min": fixed, "straight_line_reach_km": round(radius, 3),
                "circle_upper_area_km2_before_obstacles_and_site_rules": round(pi * radius**2, 2),
            }


def blocking(offered_erlangs, available):
    probability = 1.0
    for m in range(1, available + 1):
        probability = offered_erlangs * probability / (m + offered_erlangs * probability)
    return probability


def on_time(arrivals, minutes, weather, route, common, individual_ready, roster):
    # Common factors apply to the whole pool. Individual reserve outages use an independent binomial proxy.
    traffic = arrivals * minutes / 60
    usable = 0.0
    for available in range(roster + 1):
        weight = comb(roster, available) * individual_ready**available * (1 - individual_ready)**(roster - available)
        usable += weight * (1 - blocking(traffic, available))
    return weather * route * common * usable


def threshold(arrivals, cycle, weather, route, common, ready, target=TARGET):
    if weather * route * common <= target:
        return None
    for n in range(1, 31):
        if on_time(arrivals, cycle, weather, route, common, ready, n) >= target:
            return n
    return None


def source_and_stress_pools():
    for label, arrivals, cycle, weather, route, common, ready in (
        ("original_0_8_per_hour", .8, 40, .85, .97, 1, 1),
        ("original_3_per_hour", 3, 40, .85, .97, 1, 1),
        ("modest_compound_closure", .8, 40, .85, .97, .97, 1),
        ("low_weather", .8, 40, .75, .97, 1, 1),
        ("small_series_cluster", .8, 40, .90, .97, .985, .91),
        ("busy_series_cluster", 3, 40, .92, .97, .985, .91),
        ("busy_40_percent_more_arrivals_and_cycle_50", 4.2, 50, .92, .97, .985, .91),
        ("busy_series_85_weather_and_97_building", 3, 40, .85, .97, .97, .91),
    ):
        n = threshold(arrivals, cycle, weather, route, common, ready)
        for roster in range(1, 13):
            yield {
                "stress": label, "arrivals_per_hour": arrivals, "cycle_min": cycle,
                "weather": weather, "route_and_pad_access": route, "common_facility_availability": common,
                "individual_tail_readiness": ready, "roster": roster,
                "success_fraction_all_requests": round(on_time(arrivals, cycle, weather, route, common, ready, roster), 6),
                "ceiling_even_with_unlimited_fleet": round(weather * route * common, 6),
                "minimum_roster_at_80_percent": n if n else "",
            }


SERIES_CLUSTERS = (
    ("dispersed_low_volume", 42, .8, 40, .90, .97, .985, .91),
    ("dense_demand", 30, 3.0, 40, .92, .97, .985, .91),
)


def series_cluster_economics():
    for label, clusters, arrivals, cycle, weather, route, common, ready in SERIES_CLUSTERS:
        for case, multiplier, fixed_staff, standing_tail_cost, marginal in (
            ("qualified_shared_dispatch", 1, 192000, 670000, 185),
            ("physical_robotics_delayed", 1, 260000, 817000, 219),
            ("clustered_demand_and_long_cycle", 1.4, 192000, 670000, 185),
        ):
            offered = arrivals * multiplier
            duration = cycle if multiplier == 1 else 50
            n = threshold(offered, duration, weather, route, common, ready)
            assert n
            p = on_time(offered, duration, weather, route, common, ready, n)
            annual_all = round(clusters * offered * SERVICE_DAYS * OPEN_HOURS)
            successes = round(annual_all * p)
            staffing = clusters * fixed_staff
            tail_cost = clusters * n * standing_tail_cost
            trip_cost = successes * marginal
            yield {
                "cluster_type": label, "scenario": case, "clusters": clusters,
                "original_requests_within_five_minute_fraction": round(p, 6),
                "tails_per_cluster": n, "allocated_tail_roster": clusters * n,
                "annual_original_on_demand_requests": annual_all, "annual_modeled_on_time_pickups": successes,
                "annual_dispatch_and_site_ops": staffing, "annual_reserved_aircraft_and_staff": tail_cost,
                "annual_marginal_trip_cost": trip_cost, "annual_interim_service_cost": staffing + tail_cost + trip_cost,
                "all_in_route_cost_per_on_time_pickup": round((staffing + tail_cost + trip_cost) / successes, 2),
            }


def matched_access_examples():
    for label, transfer, vestibule, reported_wait, air, destination, outcome in (
        ("qualified_residential_roof", 0, 3, 5, 18, 8, "demand_clock_on_roof"),
        ("commercial_roof_with_elevator", 4, 6, 4, 18, 8, "scheduled_roof"),
        ("on_property_at_grade", 2, 4, 8, 18, 8, "scheduled_grade"),
        ("shared_hub_walkable", 10, 5, 7, 18, 8, "scheduled_shared"),
        ("shared_hub_accessible_shuttle", 12, 6, 9, 18, 8, "scheduled_shared"),
    ):
        yield {
            "access_mode": label, "home_to_site_minutes_including_elevator": transfer + vestibule,
            "site_ready_to_boarding_clearance_minutes": reported_wait, "boarding_to_landing_minutes": air,
            "landing_to_destination_minutes": destination,
            "original_door_to_door_minutes": transfer + vestibule + reported_wait + air + destination,
            "reported_access_predicate": outcome,
        }
