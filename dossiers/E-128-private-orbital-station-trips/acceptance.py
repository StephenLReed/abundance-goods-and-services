"""Match orbital destinations, privately funded travelers and actual paired returns."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from itertools import combinations
from math import isfinite

STAY = timedelta(hours=24)
SCORED_YEAR = 2036
HALO_CUTOFF = datetime(2036, 10, 1, tzinfo=timezone.utc)


@dataclass(frozen=True)
class Outbound:
    launch: str
    provider: str
    launched_at_utc: datetime
    destination_station: str
    market_accepts_qualified_us_private_customers: bool
    us_launch_or_us_licensed_provider: bool
    public_bona_fide_offer_for_this_provider_station_program: bool | None
    authorized_transport_and_completed_flight_verified: bool | None
    operational_station_visitor_access_and_completed_docking_verified: bool | None = None
    verified_orbital_free_flight_with_no_station_visit: bool = False
    operational_post_iss_commercial_station: bool = False
    exact_halo_guest_destination_scope_verified: bool = False


@dataclass(frozen=True)
class TravelerLeg:
    departure_launch: str
    pseudonymous_traveler: str
    station_aboard_duration_hours: float
    independently_verified_actual_return_capsule: str
    safe_return_time_utc: datetime | None
    role_and_funding_independently_verified: bool | None
    discretionary_and_no_government_or_essential_duty: bool
    funding: str
    executed_all_in_2026_usd: Decimal | None = None


def accepted_datetime(value):
    if value is None:
        return None
    if value.utcoffset() is None:
        raise ValueError("Mission timestamps must identify the time zone")
    return value.astimezone(timezone.utc)


def price_in_2026(agreed_total_usd, cpi_transaction_calendar_year, cpi_2026):
    if agreed_total_usd <= 0 or cpi_transaction_calendar_year <= 0 or cpi_2026 <= 0:
        raise ValueError("Positive price and CPI required")
    return Decimal(agreed_total_usd) * Decimal(cpi_2026) / Decimal(cpi_transaction_calendar_year)


def matching_pairs(entries, condition=lambda flight, members: True, needed_travelers=4):
    for first, second in combinations(entries, 2):
        if not all(members and condition(flight, members) for flight, members in (first, second)):
            continue
        if len({r.pseudonymous_traveler for _, members in (first, second) for r in members}) >= needed_travelers:
            yield first, second


def itinerary_has_two_launches(entries, condition=lambda flight, members: True, needed_travelers=4):
    return next(matching_pairs(entries,condition,needed_travelers),None) is not None


def score(outbound, travelers, *, source_complete, external_halo_threshold_verified_at=None):
    flights = {r.launch:r for r in outbound}
    passenger_keys = {(r.departure_launch,r.pseudonymous_traveler) for r in travelers}
    if len(outbound)!=len(flights) or len(passenger_keys)!=len(travelers):
        raise ValueError("Use one outbound launch ID and one traveler assignment on each launch")
    halo_trigger = accepted_datetime(external_halo_threshold_verified_at)
    halo_ready = halo_trigger is not None and halo_trigger < HALO_CUTOFF
    ready_station = defaultdict(list)
    ready_halo = defaultdict(list)
    possible_station = defaultdict(list)
    evidence_missing = not source_complete
    single = False
    free = False
    absent = 0
    roster = defaultdict(list)
    for r in travelers:
        if r.departure_launch not in flights or not r.pseudonymous_traveler:
            raise ValueError("Return evidence must match a known individual outbound launch")
        if not isfinite(r.station_aboard_duration_hours) or r.station_aboard_duration_hours < 0:
            raise ValueError("Invalid station occupancy")
        if r.funding not in {"self_paid","privately_gifted_or_sponsored_paid","invited_owner_funded_no_seat_payment","ineligible"}:
            raise ValueError("Funding must distinguish actual purchases, hosted seats and ineligible seats")
        if r.executed_all_in_2026_usd is not None and (not r.executed_all_in_2026_usd.is_finite() or r.executed_all_in_2026_usd <= 0):
            raise ValueError("All-in real price must be an independently established positive purchase")
        roster[r.departure_launch].append(r)
    paid_methods = {"self_paid","privately_gifted_or_sponsored_paid"}
    for o in outbound:
        launch_time=accepted_datetime(o.launched_at_utc)
        us_scope=o.market_accepts_qualified_us_private_customers and o.us_launch_or_us_licensed_provider
        halo_scope=bool(halo_ready and launch_time>=halo_trigger and o.exact_halo_guest_destination_scope_verified)
        if launch_time.year!=SCORED_YEAR or not (us_scope or halo_scope):
            continue
        if (o.authorized_transport_and_completed_flight_verified is None
                or (o.destination_station and o.operational_station_visitor_access_and_completed_docking_verified is None)):
            evidence_missing=True
            continue
        if (not o.authorized_transport_and_completed_flight_verified
                or (o.destination_station and not o.operational_station_visitor_access_and_completed_docking_verified)):
            absent+=1
            continue
        paid, hosted = [], []
        for r in roster[o.launch]:
            if not r.discretionary_and_no_government_or_essential_duty or r.funding=="ineligible":
                continue
            back = accepted_datetime(r.safe_return_time_utc)
            if r.role_and_funding_independently_verified is None or back is None or not r.independently_verified_actual_return_capsule:
                evidence_missing = True
                continue
            if not r.role_and_funding_independently_verified or back.year!=SCORED_YEAR or back<=launch_time:
                continue
            cleared = r.funding in paid_methods
            if o.verified_orbital_free_flight_with_no_station_visit and not o.destination_station and cleared and us_scope:
                free=True
            if not o.destination_station or r.station_aboard_duration_hours < STAY.total_seconds()/3600:
                continue
            if launch_time + timedelta(hours=r.station_aboard_duration_hours) > back:
                raise ValueError("Claimed station stay exceeds the actual mission interval")
            if cleared:
                paid.append(r)
                single |= us_scope
            if cleared or r.funding=="invited_owner_funded_no_seat_payment":
                hosted.append(r)
        if us_scope and paid and o.public_bona_fide_offer_for_this_provider_station_program is not False:
            key=o.provider,o.destination_station
            possible_station[key].append((o,paid))
            if o.public_bona_fide_offer_for_this_provider_station_program is True:
                ready_station[key].append((o,paid))
        if halo_scope and hosted:
            ready_halo[o.destination_station].append((o,hosted))

    def outcome(found, unknown=False):
        return True if found else None if evidence_missing or unknown else False

    def self_paid_only(group):
        return [(o,[m for m in members if m.funding=="self_paid"]) for o,members in group]

    def after_iss(o,_):
        return o.operational_post_iss_commercial_station

    ordinary=any(itinerary_has_two_launches(group) for group in ready_station.values())
    public_possible=any(itinerary_has_two_launches(group) for group in possible_station.values())
    self_paid=any(itinerary_has_two_launches(self_paid_only(group)) for group in ready_station.values())
    self_paid_possible=any(itinerary_has_two_launches(self_paid_only(group)) for group in possible_station.values())
    successor=any(itinerary_has_two_launches(group,after_iss) for group in ready_station.values())
    successor_possible=any(itinerary_has_two_launches(group,after_iss) for group in possible_station.values())
    bracket={}
    detail={}
    for cap in (25_000_000,10_000_000,2_000_000):
        def price_check(m):
            return m.executed_all_in_2026_usd is not None and m.executed_all_in_2026_usd<=cap
        witnessed=[
            (first,second) for group in ready_station.values()
            for first,second in matching_pairs(group,lambda _,members: any(price_check(m) for m in members))
        ]
        may_have_passed=any(itinerary_has_two_launches(group,lambda _, members: any(
            price_check(m) or m.executed_all_in_2026_usd is None for m in members))
            for group in possible_station.values())
        bracket[cap]=outcome(witnessed,may_have_passed)
        if witnessed:
            pair=max(witnessed,key=lambda p:sum(price_check(m) for _,members in p for m in members))
            detail[cap]={"matched_launches":tuple(f.launch for f,_ in pair),
                         "verified_paid_seats_at_or_below_cap":sum(price_check(m) for _,p in pair for m in p),
                         "other_known_paid_at_cap_beyond_one_per_flight":sum(price_check(m) for _,p in pair for m in p)-2}
    halo=any(itinerary_has_two_launches(g,needed_travelers=2) for g in ready_halo.values())
    halo_commercial=any(itinerary_has_two_launches(g,lambda o,m: (
        halo_ready and accepted_datetime(o.launched_at_utc)>=halo_trigger and o.exact_halo_guest_destination_scope_verified
        and any(r.executed_all_in_2026_usd is not None for r in m))) for g in ready_station.values())
    halo_commercial_possible=any(itinerary_has_two_launches(g,lambda o,_: (
        halo_ready and accepted_datetime(o.launched_at_utc)>=halo_trigger and o.exact_halo_guest_destination_scope_verified))
        for g in possible_station.values())
    return {
        "one_privately_paid_station_visit":outcome(single),
        "repeat_station_at_one_station_and_provider_four_paid_guests":outcome(ordinary,public_possible),
        "repeat_with_four_self_paying":outcome(self_paid,self_paid_possible),
        "repeat_at_successor_station":outcome(successor,successor_possible),
        "two_flights_with_purchases_under_price_caps_in_constant_2026_usd":bracket,
        "verified_price_cap_witness_details":detail,
        "one_eligible_orbital_free_flight":outcome(free),
        "exact_halo_hosted_or_paid":outcome(halo,external_halo_threshold_verified_at is None),
        "exact_halo_strict_commercial":outcome(halo_commercial,external_halo_threshold_verified_at is None or halo_commercial_possible),
        "ineligible_verified_transport_attempts":absent,
    }
