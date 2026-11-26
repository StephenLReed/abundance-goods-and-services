"""Score route recurrence and segment-constrained, paid sleeper occupancy."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from itertools import combinations

YEAR = 2036
WINDOW_WEEKS = 26
PAIR_LIMIT = 1_000
TOTAL_LIMIT = 10_000


@dataclass(frozen=True)
class Stop:
    station: str
    arrival: datetime | None
    departure: datetime | None
    cumulative_miles: float


@dataclass(frozen=True)
class Berth:
    berth: str
    verified_flat_inner_length_mm: int
    opaque_at_rest: bool
    individually_reservable: bool
    approved_for_passenger_use_in_motion: bool
    solo_enclosure: bool = False
    opaque_full_height_with_closure: bool = False


@dataclass(frozen=True)
class Run:
    service_leg_id: str
    through_service_family: str
    mode: str
    overlapping_consist_pool: str
    scheduled_commercial_us_service_with_authority: bool
    operates_between: frozenset[tuple[int, int]] | None
    stops: tuple[Stop, ...]
    offered_berths: tuple[Berth, ...]
    electric_noncombustion: bool = False
    no_onboard_driving_operator: bool = False


@dataclass(frozen=True)
class Boarding:
    original_canonical_passenger_journey: str
    through_run: str
    berth: str
    board_stop_index: int
    alight_stop_index: int
    paid_without_refund: bool
    verified_boarded_in_this_berth: bool


def night_of(departure, arrival):
    """Return the preceding evening's date for departures after midnight."""
    if departure is None or arrival is None:
        return None
    if departure.utcoffset() is None or arrival.utcoffset() is None:
        raise ValueError("Use effective local offsets for departure and arrival")
    begins = departure.time()
    if not (begins >= time(19) or begins <= time(1)):
        return None
    if not time(4) <= arrival.time() <= time(10):
        return None
    night = departure.date() - timedelta(days=int(begins <= time(1)))
    if arrival.date() != night + timedelta(days=1):
        return None
    elapsed = arrival.astimezone(timezone.utc) - departure.astimezone(timezone.utc)
    return night if timedelta(hours=5) <= elapsed <= timedelta(hours=10) else None


def bidirectional_windows(scheduled):
    """Clock and recurrence use the schedule. Completion uses paired operating evidence."""
    earliest = min(min(scheduled[0]), min(scheduled[1]))
    latest = max(max(scheduled[0]), max(scheduled[1]))
    active_keys = set()
    unresolved = False
    w = earliest
    while w + (WINDOW_WEEKS - 1) * timedelta(weeks=1) <= latest:
        weeks = [w + i * timedelta(weeks=1) for i in range(WINDOW_WEEKS)]
        if all(len({entry[0] for entry in s.get(week, ())}) >= 3 for week in weeks for s in scheduled):
            directions = [[entry for week in weeks for entry in s[week]] for s in scheduled]
            true = [sum(x[2] is True for x in items) for items in directions]
            unknown = [sum(x[2] is None for x in items) for items in directions]
            required = [(4 * len(items) + 4) // 5 for items in directions]
            if all(a >= b for a, b in zip(true, required)):
                active_keys.update(entry[1] for items in directions for entry in items if entry[2] is True)
            elif all(a + u >= b for a, u, b in zip(true, unknown, required)):
                unresolved = True
        w += timedelta(weeks=1)
    return active_keys, unresolved


def score(runs, boardings, *, source_complete, variant="any", distinct_through_lines=False):
    """Missing evidence from the candidate universe precludes a negative outcome."""
    variants = {"any", "dedicated", "full_height", "electric", "no_driving_operator"}
    if variant not in variants:
        raise ValueError("Unknown sleeper definition")
    run_by_id = {r.service_leg_id: r for r in runs}
    if len(run_by_id) != len(runs):
        raise ValueError("Duplicate physical through run")
    scheduled = defaultdict(lambda: (defaultdict(list), defaultdict(list)))
    berth_config = {}
    for run in runs:
        if run.mode not in {"intercity_rail", "motorcoach"} or not run.scheduled_commercial_us_service_with_authority:
            continue
        if variant == "electric" and not run.electric_noncombustion:
            continue
        if variant == "no_driving_operator" and not run.no_onboard_driving_operator:
            continue
        eligible = {
            b.berth for b in run.offered_berths
            if b.verified_flat_inner_length_mm >= 1_880 and b.opaque_at_rest
            and b.individually_reservable and b.approved_for_passenger_use_in_motion
            and (variant != "dedicated" or b.solo_enclosure)
            and (variant != "full_height" or b.opaque_full_height_with_closure)
        }
        if not eligible:
            continue
        if len({b.berth for b in run.offered_berths}) != len(run.offered_berths):
            raise ValueError("Duplicate physical berth in scheduled configuration")
        berth_config[run.service_leg_id] = eligible
        for origin, a in enumerate(run.stops):
            for destination in range(origin + 1, len(run.stops)):
                b = run.stops[destination]
                if a.station == b.station or not 200 <= b.cumulative_miles - a.cumulative_miles <= 650:
                    continue
                night = night_of(a.departure, b.arrival)
                if not night or a.departure.year != YEAR:
                    continue
                pair = tuple(sorted((a.station, b.station)))
                group = (pair, run.through_service_family if distinct_through_lines else "")
                week = night - timedelta(days=night.weekday())
                key = (run.service_leg_id, origin, destination)
                operates = None if run.operates_between is None else (origin, destination) in run.operates_between
                scheduled[group][a.station != pair[0]][week].append((night, key, operates))

    key_to_group = {}
    any_unknown = False
    for group, directions in scheduled.items():
        if not all(directions):
            continue
        keys, unknown = bidirectional_windows(directions)
        key_to_group.update((key, group) for key in keys)
        any_unknown |= unknown
    # Check physical segment capacity against all observed boardings, including
    # through passengers whose ticketed endpoints lie outside the scored pairs.
    occupied = set()
    canonical = set()
    booked = Counter()
    pools = defaultdict(set)
    for event in boardings:
        if not event.verified_boarded_in_this_berth:
            continue
        run = run_by_id.get(event.through_run)
        if run is None or not 0 <= event.board_stop_index < event.alight_stop_index < len(run.stops):
            raise ValueError("Unmatched physical passenger journey")
        if not event.original_canonical_passenger_journey or event.original_canonical_passenger_journey in canonical:
            raise ValueError("Reconcile duplicate or split records to one original passenger journey")
        canonical.add(event.original_canonical_passenger_journey)
        for segment in range(event.board_stop_index, event.alight_stop_index):
            physical = event.through_run, event.berth, segment
            if physical in occupied:
                raise ValueError("Berth occupancy overlaps on a physical segment")
            occupied.add(physical)
        key = event.through_run, event.board_stop_index, event.alight_stop_index
        group = key_to_group.get(key)
        if (group is not None and event.paid_without_refund
                and event.berth in berth_config[event.through_run]):
            booked[group] += 1
            pools[group].add(run.overlapping_consist_pool)

    possible = [group for group in booked if booked[group] >= PAIR_LIMIT]
    best_total = 0
    best_pairs = ()
    for three in combinations(possible, 3):
        if len({group[0] for group in three}) < 3:
            continue
        if distinct_through_lines:
            if any(not pools[group] or "" in pools[group] for group in three):
                any_unknown = True
                continue
            if len({group[1] for group in three}) < 3 or any(pools[a] & pools[b] for a, b in combinations(three, 2)):
                continue
        total = sum(booked[group] for group in three)
        if total > best_total:
            best_total, best_pairs = total, tuple(sorted(three))
    unknown = any_unknown or not source_complete
    return {
        "one_program": True if possible else None if unknown else False,
        "three_pair_endpoint": True if best_total >= TOTAL_LIMIT else None if unknown else False,
        "aggregate_qualifying_occupied_berths": best_total,
        "best_evidenced_pairs": best_pairs,
        "qualifying_paid_berths_by_pair_and_service": dict(booked),
    }
