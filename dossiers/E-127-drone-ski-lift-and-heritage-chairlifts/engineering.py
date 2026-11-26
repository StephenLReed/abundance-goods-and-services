"""Transparent size comparisons, not flight performance or site authorizations."""

from itertools import product
from math import ceil, floor, sqrt
from pathlib import Path

SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/drone-ski-lift")
G = 9.80665
ARCHITECTURES = (
    ("four_seats_reference", 4, 0.80, 12, 0.80, 2),
    ("six_seats_short_turn", 6, 0.85, 8, 0.80, 2),
    ("two_usable_seats_cold_and_gear", 2, 0.78, 15, 0.65, 3),
)


def sizing():
    for (name, seats, load, cycle, ready, occupancy), target in product(ARCHITECTURES, (25, 50, 300, 494, 2770)):
        carried = seats * load
        loaded_departures = target / carried
        active_throughput = carried * 60 / cycle
        yield {
            "case": name, "paid_uphill_target_per_hour": target, "usable_seats_per_craft": seats, "average_load_fraction": load,
            "minutes_round_trip": cycle, "dispatchability": ready, "max_target_equivalent_per_flying_craft": round(active_throughput, 3),
            "integer_concurrently_active_craft": ceil(target / active_throughput),
            "mean_equivalent_owned_craft": ceil(target / (ready*active_throughput)),
            "uphill_loaded_legs_per_hour": round(loaded_departures, 3),
            "takeoffs_and_landings_at_each_end_per_hour": round(2*loaded_departures, 3),
            "occupied_min_equivalent_per_movement": occupancy,
            "pad_equivalents_per_end_at_stated_occupancy": ceil(2*loaded_departures*occupancy/60),
        }


def density():
    for kilograms, disk, rho, lift_height in product((1600, 2000, 2600), (40, 50, 65), (0.91, 1.08, 1.225), (300, 450, 700)):
        weight = kilograms*G
        power_kw = weight**1.5 / sqrt(2*rho*disk) / 1000
        height_kwh = weight*lift_height / 3_600_000
        yield {
            "all_up_mass_kg": kilograms, "total_nonoverlapping_rotor_area_m2": disk, "density_kg_m3": rho,
            "rise_m": lift_height, "ideal_induced_hover_kw_only": round(power_kw, 3),
            "gravitational_gain_kwh_only": round(height_kwh, 4),
        }


def scenario_capacity(rows):
    conditions = (
        ("base_operating_conditions", 1, 1, 0, 1),
        ("longer_turn_reduced_seats_and_winter_open_days", 0.78, 0.84, 1, 1.2),
        ("half_weather_windows", 0.5, 1, 0, 1),
    )
    for x, (label, days_factor, avail_factor, seat_loss, cycle_factor) in product(rows, conditions):
        opened = floor(x["offered_days"]*x["weather_and_site_open_fraction"]*days_factor)
        carried = max(0, x["paid_seats_with_gear"]-seat_loss)*x["booked_seat_fraction"]
        maximum_h = carried*60/(x["round_trip_minutes"]*cycle_factor)*x["dispatchability"]*avail_factor*x["owned_aircraft_per_site"]
        by_site = min(x["underwritten_site_demand"], floor(maximum_h*opened*x["bookable_hours_per_open_day"]))
        total = x["sites"]*by_site
        yield {
            "case": x["case"], "architecture": x["product"], "operating_sensitivity": label,
            "released_site_count_scenario": x["sites"], "owned_aircraft_per_site": x["owned_aircraft_per_site"],
            "estimated_service_days": opened, "model_max_hours_per_operation_day": x["bookable_hours_per_open_day"],
            "upper_model_paid_seats_per_site_given_bids": by_site, "total_national_paid_uphill_legs": total,
            "max_hourly_with_dispatchability_but_before_shared_pad_or_airspace_constraints": round(maximum_h, 2),
            "total_owned_aircraft": x["owned_aircraft_per_site"]*x["sites"],
            "coexisting_conventional_sites": x["conventional_coexisting_sites"],
            "heritage_candidates": x["verified_heritage_candidates"],
            "market_floor_per_site_if_verified": by_site >= 1000 and opened >= 20,
            "full_year_gross_customer_ticket_value": total*x["expected_price_paid"],
        }


def odds():
    track = ""
    for line in (SOURCE/"SL00-scenarios-replay.txt").read_text().splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            track = line.lower()
        else:
            stage, pct = line.strip().rsplit(": ", 1)
            yield {"track": track, "forecast_stage": stage, "probability_pct": float(pct.rstrip("%"))}
