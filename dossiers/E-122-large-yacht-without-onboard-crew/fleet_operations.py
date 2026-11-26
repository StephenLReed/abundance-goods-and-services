"""Sizing checks for illustrative marine operations and the five independently owned hulls."""

from csv import DictReader
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/large-yacht-without-onboard-crew")

CROSS_BASIN_NMI = 3400
REGIONAL_NMI = 150
NORMAL_SPEED_KNOTS = 16
BASE_PROPULSION_MW = 10.0
BATTERY_USABLE_FRACTION = 0.80
BATTERY_DELIVERY_EFFICIENCY = 0.92


def read(name, root=HERE):
    with (root / name).open(newline="") as handle:
        yield from DictReader(handle)


def propulsion(distance_nm, speed_knots, hotel_mw):
    hours = distance_nm / speed_knots
    propulsion_mw = BASE_PROPULSION_MW * (speed_knots / NORMAL_SPEED_KNOTS) ** 3
    return hours, propulsion_mw, hours * (propulsion_mw + hotel_mw)


def power_rows():
    patterns = (
        ("reference_regional_guest_transit", REGIONAL_NMI, 1.5),
        ("illustrative_empty_cross_basin_transit", CROSS_BASIN_NMI, 0.8),
        ("illustrative_anchored_guest_hotel_day", 0, 1.5),
    )
    for (scope, distance, hotel), speed in product(patterns, (12, 16, 20)):
        if not distance and speed != NORMAL_SPEED_KNOTS:
            continue
        hours, prop, energy = propulsion(distance, speed, hotel) if distance else (24, 0, 24 * hotel)
        yield {
            "duty_cycle": scope, "distance_nmi": distance,
            "speed_knots": speed if distance else 0, "continuous_hours": round(hours, 4),
            "propulsion_load_mw": round(prop, 4), "hotel_mw": hotel,
            "delivered_energy_mwh": round(energy, 4), "delivered_energy_plus_25_pct_mwh": round(1.25 * energy, 4),
        }


def battery_rows():
    for load, hours in ((0.4, 0.5), (0.4, 2), (0.4, 8), (1.5, 8)):
        for derating in (1, 0.8):
            yield {
                "essential_or_hotel_load_mw": load, "reserve_hours": hours, "effective_capacity_fraction_before_discharge": derating,
                "illustrative_required_battery_mwh": round(load * hours / (BATTERY_USABLE_FRACTION * BATTERY_DELIVERY_EFFICIENCY * derating), 4),
            }


def response_rows():
    for distance, (label, dispatch, speed, boarding) in product((3, 6, 12, 25, 50), (
        ("short_dispatch_and_open_access", 5, 25, 5),
        ("delayed_dispatch_and_difficult_access", 12, 12, 18),
    )):
        arrival = dispatch + (distance / speed) * 60
        for limit in (15, 30, 60, 120):
            available = max(0, limit - dispatch - boarding)
            yield {
                "conditions": label, "distance_nmi": distance, "dispatch_minutes": dispatch, "speed_knots": speed,
                "arrival_before_boarding_minutes": round(arrival, 2), "boarding_minutes": boarding,
                "first_physical_attendance_minutes": round(arrival + boarding, 2),
                "candidate_time_to_harm_minutes": limit, "service_inside_candidate_time": arrival + boarding <= limit,
                "largest_radius_nmi_within_candidate_time": round(available * speed / 60, 2),
            }


def year_round_fte(seats):
    return seats * (24 * 7 / 40) * 1.22


def fleet_rows():
    for r in read("series_assumptions.csv"):
        unit = {k: v if k == "owner" else int(v) for k, v in r.items()}
        cross = unit["cross_basin_empty_legs_per_year"]
        regional = unit["regional_empty_positioning_legs_per_year"]
        nights = unit["anchored_guest_visits_per_year"] * unit["nights_per_anchored_visit"]
        nm = cross * CROSS_BASIN_NMI + regional * REGIONAL_NMI
        transit_time, _, transit_power = propulsion(nm, NORMAL_SPEED_KNOTS, 0.8)
        service_energy = nights * 24 * 1.5
        yield {
            **unit,
            "annual_illustrative_empty_transit_nm": nm,
            "annual_illustrative_empty_transit_hours": round(transit_time, 2),
            "annual_anchor_guest_nights": nights * unit["typical_invited_guests_per_anchored_visit"],
            "annual_transit_delivered_mwh": round(transit_power, 2),
            "occupied_anchor_duty_delivered_mwh": round(service_energy, 2),
        }


def watch_rows():
    for concurrent, dedicated_port_watches in product((1, 2, 3, 5), (0, 1, 2)):
        # Two shared roles cover navigation and engineering. Each simultaneous
        # complex maneuver adds a temporary seat rather than reducing watch.
        if dedicated_port_watches > concurrent:
            continue
        seats = 2 + dedicated_port_watches
        yield {
            "simultaneous_vessels_in_scoped_fleet": concurrent,
            "simultaneous_extra_complex_maneuver_seats": dedicated_port_watches,
            "concurrent_staffed_seats": seats, "dedicated_if_24_7_full_time_equivalents": round(year_round_fte(seats), 2),
        }


def original_probability_rows():
    track = ""
    for line in (SOURCE / "MY00-scenarios-replay.txt").read_text().splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            track = line.strip()
            continue
        if "%" in line and ":" in line:
            label, value = line.strip().rsplit(": ", 1)
            yield {"track": track, "endpoint": label, "archived_probability_or_range": value}
