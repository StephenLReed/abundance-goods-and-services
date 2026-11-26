"""Replay E-114 timed service, journey shares, and their same-service conjunction."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date
from math import ceil
from statistics import median

START, END = date(2036, 1, 1), date(2036, 12, 31)
SURFACE = {"road", "rail", "ferry", "other_surface"}


@dataclass(frozen=True)
class Route:
    site_pair: str
    verified_geodesic_km: float
    linked_customer_pairs: frozenset[str]


@dataclass(frozen=True)
class Flight:
    original_id: str
    program: str
    site_pair: str
    day: date
    ordinary_authorized: bool
    actual_vertical_departure_and_landing: bool
    approved_reserve_and_diversion: bool
    verified_passengers_excluding_crew: int
    verified_passenger_and_baggage_kg: float
    airborne_minutes: float
    linked_door_to_door_minutes: float | None
    power_class: str
    no_onboard_pilot: bool


@dataclass(frozen=True)
class Pair:
    code: str
    independent_market: str
    customer_geodesic_miles: float
    ordinary_air_available: bool
    prospectively_declared: bool


@dataclass(frozen=True)
class Journey:
    original_id: str
    pair: str
    day: date
    ordinary_eligible_person_or_business: bool
    completed: bool
    stages: tuple[tuple[str, float], ...]
    operator: str = ""
    weight: float = 1.0


def timed(values):
    if len(values) < 20:
        return False
    ranks = sorted(values)
    return median(ranks) <= 40 and ranks[ceil(.9 * len(ranks)) - 1] <= 50


def all_unique(records, field):
    values = [getattr(record, field) for record in records]
    if len(set(values)) != len(values):
        raise ValueError(f"Repeated original identifier in {field}")


def flight_groups(routes, flights):
    eligible = {route.site_pair for route in routes if 150 <= route.verified_geodesic_km <= 170}
    groups = defaultdict(list)
    for flight in flights:
        if (
            START <= flight.day <= END
            and flight.site_pair in eligible
            and flight.ordinary_authorized
            and flight.actual_vertical_departure_and_landing
            and flight.approved_reserve_and_diversion
            and flight.verified_passengers_excluding_crew > 0
            and flight.verified_passenger_and_baggage_kg >= 100 * flight.verified_passengers_excluding_crew
            and flight.airborne_minutes > 0
        ):
            groups[flight.program, flight.site_pair].append(flight)
    return groups


def longest_stage(stages):
    if not stages or any(distance <= 0 for _, distance in stages):
        return "unknown"
    farthest = max(distance for _, distance in stages)
    modes = {mode for mode, distance in stages if distance == farthest}
    return next(iter(modes)) if len(modes) == 1 else "unknown"


def pair_outcomes(pairs, journeys):
    codes = {p.code for p in pairs}
    counts = {code: Counter() for code in codes}
    operators = {code: set() for code in codes}
    for row in journeys:
        if row.pair not in codes or not START <= row.day <= END or not row.ordinary_eligible_person_or_business:
            continue
        if row.weight <= 0:
            raise ValueError("Survey weights must be positive")
        mode = longest_stage(row.stages) if row.completed else "unserved"
        counts[row.pair][mode] += row.weight
        if mode == "air_taxi" and row.operator:
            operators[row.pair].add(row.operator)
    return counts, operators


def mode_majority(counts, category):
    completed = counts.total() - counts["unserved"]
    confirmed = sum(counts[mode] for mode in category)
    if completed <= 0:
        return False
    # A missing or tied mode stays in the denominator.
    return 2 * confirmed > completed


def complete_markets(pairs, passed):
    per_market = Counter(p.independent_market for p in pairs if passed[p.code])
    return {market for market, n in per_market.items() if market and n >= 2}


def score(routes, flights, pairs, journeys):
    for rows, key in ((routes, "site_pair"), (flights, "original_id"), (pairs, "code"), (journeys, "original_id")):
        all_unique(rows, key)
    predeclared = [p for p in pairs if p.prospectively_declared and p.ordinary_air_available and 10 <= p.customer_geodesic_miles <= 100]
    groups = flight_groups(routes, flights)
    timed_keys = {key for key, rows in groups.items() if timed([r.airborne_minutes for r in rows])}
    door = any(timed([r.linked_door_to_door_minutes for r in rows if r.linked_door_to_door_minutes is not None
                      and r.linked_door_to_door_minutes >= r.airborne_minutes]) for rows in groups.values())
    by_type = {
        label: any(timed([r.airborne_minutes for r in rows if condition(r)]) for rows in groups.values())
        for label, condition in (
            ("piloted_conventional", lambda r: r.power_class == "conventional" and not r.no_onboard_pilot),
            ("piloted_battery_winged", lambda r: r.power_class == "battery_winged" and not r.no_onboard_pilot),
            ("piloted_nonbattery_electric", lambda r: r.power_class == "nonbattery_electric" and not r.no_onboard_pilot),
            ("pilotless_any", lambda r: r.no_onboard_pilot),
        )
    }
    counts, operators = pair_outcomes(predeclared, journeys)
    air = {code: mode_majority(values, {"air_taxi"}) for code, values in counts.items()}
    surface = {code: mode_majority(values, SURFACE) for code, values in counts.items()}
    air_markets = complete_markets(predeclared, air)
    route_links = {route.site_pair: route.linked_customer_pairs for route in routes}
    qualifying_pairs = {p.code for p in predeclared if p.independent_market in air_markets and air[p.code]}
    return {
        "timed_flight": bool(timed_keys), "timed_door_to_door": door, **by_type,
        "one_or_more_air_majority_pairs": any(air.values()),
        "two_pair_majority_markets": len(air_markets),
        "air_default": len(air_markets) >= 2,
        "surface_default": len(complete_markets(predeclared, surface)) >= 2,
        "joint_linked_timed_service_and_default": len(air_markets) >= 2 and any(
            program in operators[pair]
            for program, route in timed_keys for pair in route_links[route] & qualifying_pairs
        ),
        "unserved_weighted_journeys": sum(group["unserved"] for group in counts.values()),
        "unknown_weighted_journeys": sum(group["unknown"] for group in counts.values()),
    }


def examples():
    routes = (Route("long_route", 160, frozenset({"a"})),)
    flights = tuple(
        Flight(f"flight-{i}", "air_operator", "long_route", START, True, True, True, 4, 400, 39 if i < 18 else 50, 70,
               "conventional", False)
        for i in range(20)
    )
    pairs = tuple(Pair(p, "first" if p in "ab" else "second", 99, True, True) for p in "abcd")
    journeys = tuple(
        Journey(f"trip-{p}-{i}", p, START, True, True,
                (("road", 5), ("air_taxi" if i < 51 else "road", 95)), "air_operator")
        for p in "abcd" for i in range(100)
    )
    return {
        "linked_two_markets_and_loaded_route": score(routes, flights, pairs, journeys),
        "flight_clock_valid_door_clock_only_on_19": score(routes, tuple(
            replace(f, linked_door_to_door_minutes=f.airborne_minutes + 1 if i else None)
            for i, f in enumerate(flights)), pairs, journeys),
        "20_linked_door_journeys_with_limits_met": score(routes, tuple(
            replace(f, linked_door_to_door_minutes=f.airborne_minutes + 1) for f in flights), pairs, journeys),
        "19_loaded_trips": score(routes, flights[:-1], pairs, journeys),
        "400_kg_required_per_four_excluding_crew": score(routes, tuple(
            replace(f, verified_passenger_and_baggage_kg=399.9) for f in flights), pairs, journeys),
        "p90_exceeds_50_at_third_slowest": score(routes, tuple(
            replace(f, airborne_minutes=51) if i >= 17 else f for i, f in enumerate(flights)), pairs, journeys),
        "median_above_40_despite_valid_p90": score(routes, tuple(
            replace(f, airborne_minutes=41) if i >= 9 else f for i, f in enumerate(flights)), pairs, journeys),
        "different_operator_cannot_score_joint": score(routes, tuple(
            replace(f, program="different") for f in flights), pairs, journeys),
        "different_endpoints_cannot_score_joint": score(
            (replace(routes[0], linked_customer_pairs=frozenset({"outside"})),), flights, pairs, journeys
        ),
        "exactly_half_one_pair_blocks_default": score(routes, flights, pairs, tuple(
            replace(r, stages=(("rail", 99),)) if r.original_id == "trip-d-50" else r for r in journeys)),
        "four_pairs_in_one_market_do_not_count": score(routes, flights, tuple(
            replace(p, independent_market="first") for p in pairs), journeys),
        "longest_surface_stage_reverses_booked_air_mode": score(routes, flights, pairs, tuple(
            replace(r, stages=(("air_taxi", 4), ("road", 95))) for r in journeys)),
        "missing_mode_stays_and_unserved_stays_separate": score(routes, flights, pairs, tuple(
            replace(r, stages=()) if r.original_id == "trip-d-50" else r for r in journeys
        ) + (Journey("unserved", "a", START, True, False, ()),)),
        "customer_pair_just_over_100_miles": score(routes, flights, tuple(
            replace(p, customer_geodesic_miles=100.1) if p.code=="a" else p for p in pairs), journeys)
    }
