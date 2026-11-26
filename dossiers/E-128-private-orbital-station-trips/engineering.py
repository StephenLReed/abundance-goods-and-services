"""Initial commercial load, price and station capacity comparisons."""

from itertools import product
from pathlib import Path

SOURCE = Path("/home/reed/docs/designs/technical-reports/empire-of-abundance/sources/private-orbital-station-trips")


def mission_budget_ceiling():
    for buyers, cap, per_guest, especially_reserved in product((2, 3, 4, 6), (2_000_000, 10_000_000, 25_000_000),
                                                               (500_000, 1_500_000), (0, 15_000_000)):
        capacity = buyers * (cap - per_guest) + especially_reserved
        yield {
            "paying_guests": buyers, "gross_real_guest_price": cap, "variable_per_guest": per_guest,
            "separately_committed_sponsor_contract": especially_reserved,
            "break_even_allocated_fixed_mission_cost_ceiling_before_profit": capacity,
        }


def ports():
    for usable, escape_occupied, other_operations, visit_duration, goals in product(
        (1, 2, 3), (0, 1), (40, 130, 240), (4, 9, 16), (1, 2, 4)
    ):
        potential = usable * 365
        eligible_after_other_use = (usable - escape_occupied) * 365 - other_operations
        committed = visit_duration * goals
        yield {
            "available_compatible_ports": usable, "permanently_required_escape_occupancy_ports": escape_occupied,
            "other_reserved_and_operating_port_days": other_operations, "buffered_port_days_per_guest_mission": visit_duration,
            "target_visitor_missions": goals, "maximum_port_day_budget_before_assigning_intervals": max(0,eligible_after_other_use),
            "requested_guest_port_day_commitment": committed,
            "share_of_gross_annual_port_days_before_other_commitments": round(committed / potential, 5),
            "aggregate_budget_sufficient_before_matching_contiguous_windows": eligible_after_other_use>=committed,
        }


def contiguous_windows():
    """A sample station allocation, with one escape position held separately."""
    for label, blocked in (
        ("one_empty_compatible_visitor_port", ()),
        ("other_traffic_reserved_in_two_contiguous_blocks", ((0,117),(160,278))),
        ("same_reserved_days_with_no_contiguous_16_day_window", tuple((d, d + (5 if d == 345 else 10)) for d in range(0,360,15))),
        ("escape_occupies_the_only_compatible_port", ((0,365),)),
    ):
        calendar = [True]*365
        for a,b in blocked:
            calendar[a:b] = [False]*(b-a)
        spans = []
        start = None
        for i, free in enumerate([*calendar, False]):
            if free and start is None:
                start = i
            if not free and start is not None:
                spans.append(i-start)
                start = None
        yield {"layout":label,"nominal_free_visitor_port_days":sum(calendar),
               "longest_contiguous_free_span":max(spans,default=0),
               "compatible_sixteen_day_visit_blocks":sum(s//16 for s in spans)}


def forecast():
    track=""
    for line in (SOURCE/"OS00-scenarios-replay.txt").read_text().splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            track=line.lower()
        else:
            event,pct=line.strip().rsplit(": ",1)
            yield {"source_track":track,"event":event,"likelihood_pct":float(pct.rstrip("%"))}
