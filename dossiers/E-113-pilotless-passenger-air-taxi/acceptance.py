"""Evidence scoring for E-113 ordinary paid flights and distinct route pairs."""
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date
from math import asin, cos, radians, sin, sqrt

START=date(2036,1,1)
END=date(2036,12,31)


@dataclass(frozen=True)
class Site:
    code: str
    metro: str
    latitude: float
    longitude: float
    verified_routine_domestic_approval: bool


@dataclass(frozen=True)
class Flight:
    original_leg: str
    program: str
    active_aircraft_tail: str
    date: date
    origin: str
    destination: str
    design_and_normal_operation_authority: bool
    vertical_departure_and_arrival: bool
    independently_completed_point_to_point: bool
    independent_public_bookability: bool
    unaffiliated_paying_passengers: int
    assigned_aboard_pilot_or_standby: bool
    onboard_tactical_control: bool
    authorized_ground_monitoring_or_emergency_only: bool


def site_distance(left,right):
    a,b=radians(left.latitude),radians(right.latitude)
    u,v=radians(right.latitude-left.latitude),radians(right.longitude-left.longitude)
    h=sin(u/2)**2+cos(a)*cos(b)*sin(v/2)**2
    return 2*3958.7613*asin(sqrt(min(1,h)))


def by_pair(flight):
    return tuple(sorted((flight.origin,flight.destination)))


def enough(rows, minimum):
    pairs=Counter(map(by_pair,rows))
    qualified_pairs=[pair for pair,amount in pairs.items() if amount>=100]
    return (len(rows)>=minimum and len({r.active_aircraft_tail for r in rows})>=2
            and len(qualified_pairs)>=2 and len({x for pair in qualified_pairs for x in pair})>=3)


def score(sites,flights):
    known={site.code:site for site in sites}
    if len(known)!=len(sites) or len({row.original_leg for row in flights})!=len(flights):
        raise ValueError("Use each original site and each completed aircraft leg once")
    programs=defaultdict(list)
    for f in flights:
        if not (START<=f.date<=END and f.origin!=f.destination and f.origin in known and f.destination in known
                and f.design_and_normal_operation_authority and f.vertical_departure_and_arrival
                and f.independently_completed_point_to_point and f.independent_public_bookability
                and f.unaffiliated_paying_passengers>=1 and not f.assigned_aboard_pilot_or_standby):
            continue
        origin,destination=known[f.origin],known[f.destination]
        if origin.verified_routine_domestic_approval and destination.verified_routine_domestic_approval and 10<=site_distance(origin,destination)<=60:
            programs[f.program].append(f)

    any_main = any(enough(rows, 1000) for rows in programs.values())
    second = False
    for rows in programs.values():
        if not enough(rows, 1000):
            continue
        city_pairs = defaultdict(Counter)
        for row in rows:
            origin, destination = known[row.origin], known[row.destination]
            if origin.metro == destination.metro and origin.metro:
                city_pairs[origin.metro][by_pair(row)] += 1
        second |= sum(max(pairs.values()) >= 100 for pairs in city_pairs.values()) >= 2
    return {
        "scored_original_unique_paid_flights":sum(map(len,programs.values())),
        "eligible_paid_boardings_diagnostic":sum(f.unaffiliated_paying_passengers for rows in programs.values() for f in rows),
        "largest_operator_actual_flights":max(map(len,programs.values()),default=0),
        "qualifying_pilotless_1000":any_main,
        "no_routine_tactical_ground_control":any(
            enough([r for r in rows if r.onboard_tactical_control and r.authorized_ground_monitoring_or_emergency_only],1000)
            for rows in programs.values()
        ),
        "independent_second_metro_100":any_main and second,
        "qualifying_10000":any(enough(rows,10000) for rows in programs.values()),
    }


def examples():
    sites=(
        Site("a","first",32,-101,True),Site("b","first",32,-100.6,True),Site("c","first",32,-100.1,True),
        Site("d","second",37,-121,True),Site("e","second",37,-120.6,True),Site("overrange","first",32,-98,True)
    )
    routes=(("a","b"),("b","a"),("b","c"),("c","b"))
    base=tuple(
        Flight(str(i),"original",f"tail_{i%2}",date(2036,4+i%6,12),*routes[i%4],True,True,True,True,3,False,True,True)
        for i in range(1000)
    )
    second=tuple(replace(f,original_leg=f"new-metro-{i}",origin="d",destination="e") for i,f in enumerate(base[:100]))
    one_route=tuple(replace(f,origin="a",destination="b") if i%2 else replace(f,origin="b",destination="a")
                    for i,f in enumerate(base))
    split_markets = tuple(replace(r, origin="a", destination="b") for r in base[:900]) + second
    near_boundary = tuple(replace(r, date=date(2037, 1, 1)) if i == 0 else r for i, r in enumerate(base))
    return {
        "two_routes_tails_and_one_operator":score(sites,base),
        "2997_boardings_but_only_999_flights":score(sites,base[:-1]),
        "below_100_on_second_route":score(sites,(*one_route[:-99],*base[-99:])),
        "reciprocal_directions_only_one_pair":score(sites,one_route),
        "two_programs_cannot_pool_their_500_flights":score(sites,tuple(
            replace(f,program=f"operator_{i%2}") for i,f in enumerate(base))),
        "routine_ground_pilot_main_pass_only":score(sites,tuple(replace(f,onboard_tactical_control=False) for f in base)),
        "assigned_standby_pilot_aboard":score(sites,tuple(replace(f,assigned_aboard_pilot_or_standby=True) for f in base)),
        "unpaid_trial_occupants":score(sites,tuple(replace(f,unaffiliated_paying_passengers=0) for f in base)),
        "all_legs_on_one_tail":score(sites,tuple(replace(f, active_aircraft_tail="tail_0") for f in base)),
        "no_ordinary_design_and_operator_authority":score(sites,tuple(
            replace(f, design_and_normal_operation_authority=False) for f in base)),
        "substituted_original_routes":score(sites,tuple(
            replace(f, independently_completed_point_to_point=False) for f in base)),
        "actual_great_circle_route_over_60_even_if_market_claim_shorter":score(sites,tuple(
            replace(f,destination="overrange") for f in base)),
        "qualifying_main_and_second_metro":score(sites,base+second),
        "network_total_1000_split_across_two_metros":score(sites,split_markets),
        "one_leg_falls_outside_the_original_window":score(sites,near_boundary),
        "ten_thousand_unique_original_legs":score(sites,tuple(
            replace(r,original_leg=f"{i}:{r.original_leg}") for i in range(10) for r in base)),
    }
