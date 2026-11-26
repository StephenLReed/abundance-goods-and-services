"""Distinguish private passenger voyages, unoccupied passages and dockside hosting."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

YEAR = 2036


@dataclass(frozen=True)
class Yacht:
    hull: str
    owner_group: str
    loa_m: float
    installed_guest_berths: int
    private_motor_yacht_with_equivalent_luxury: bool
    class_and_flag_case_verified: bool | None


@dataclass(frozen=True)
class Passage:
    original_passage: str
    hull: str
    date: date
    origin: str
    destination: str
    origin_us: bool
    destination_us: bool
    completed_nm: float
    completed_passage: bool
    permitted_ordinary_passage_on_declared_mode_at_both_ports: bool | None
    signed_manifest_and_duty_allocation: bool
    invited_nonpaying_guests_including_owner: int
    assigned_onboard_operating_emergency_or_service_people: int
    actual_while_underway_crossed_local_midnight: bool
    scheduled_hours_underway: float
    approved_sheltered_daytime_outing: bool = False
    ordinary_navigation_automation_fraction: float = 0


@dataclass(frozen=True)
class DocksideNight:
    original_stay: str
    hull: str
    date: date
    approved_us_berth: bool
    guests_stayed_overnight: bool
    no_assigned_staff_remained_after_handover: bool


@dataclass(frozen=True)
class EmptyLeg:
    original_passage: str
    hull: str
    loa_m: float
    date: date
    distance_nm: float
    everyone_ashore_verified: bool
    completed_under_an_ordinary_approved_regime: bool = False
    separately_authorized_test_scope_key: str = ""
    separate_trial_authorization_id: str = ""


def empty_variant(legs, *, source_complete):
    """An ordinary unoccupied transit or three separately authorized comparable trials."""
    unique = {leg.original_passage for leg in legs}
    if len(unique) != len(legs):
        raise ValueError("Duplicate unoccupied operation")
    trials = defaultdict(set)
    for leg in legs:
        if not (160 <= leg.loa_m <= 200 and leg.date.year == YEAR and leg.distance_nm >= 50
                and leg.everyone_ashore_verified):
            continue
        if leg.completed_under_an_ordinary_approved_regime:
            return True
        if leg.separately_authorized_test_scope_key and leg.separate_trial_authorization_id:
            trials[leg.hull, leg.separately_authorized_test_scope_key].add(leg.separate_trial_authorization_id)
    return True if any(len(ids) >= 3 for ids in trials.values()) else False if source_complete else None


def eligible_hull(yacht):
    return (
        160 <= yacht.loa_m <= 200 and yacht.installed_guest_berths >= 12
        and yacht.private_motor_yacht_with_equivalent_luxury
    )


def eligible(yacht):
    return eligible_hull(yacht) and yacht.class_and_flag_case_verified is True


def passage_scope(rows, hours, require_us):
    return (
        len(rows) >= 10 and len({port for r in rows for port in (r.origin, r.destination)}) >= 2
        and (not require_us or any(r.origin_us or r.destination_us for r in rows))
        and sum(r.invited_nonpaying_guests_including_owner >= 10 for r in rows) >= 6
        and sum(r.invited_nonpaying_guests_including_owner >= 10 and r.actual_while_underway_crossed_local_midnight
                and r.scheduled_hours_underway >= hours for r in rows) >= 2
    )


def score(yachts, passages, dockside, *, source_complete, empty_comparable=()):
    hulls = {y.hull: y for y in yachts}
    if len(hulls) != len(yachts):
        raise ValueError("Use a canonical physical hull, independent of name changes")
    identifiers = [r.original_passage for r in passages]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Reconcile each attempted passage to one physical movement")
    approved = defaultdict(list)
    sheltered = defaultdict(list)
    limited_team = defaultdict(list)
    larger_automated = defaultdict(list)
    dock = defaultdict(set)
    uncertain = not source_complete or any(eligible_hull(y) and y.class_and_flag_case_verified is None for y in yachts)
    excluded = 0
    scope_rejection = 0
    for r in passages:
        if r.hull not in hulls:
            raise ValueError("Unknown hull in passage record")
        if r.date.year != YEAR or not eligible(hulls[r.hull]):
            continue
        if r.permitted_ordinary_passage_on_declared_mode_at_both_ports is None or not r.signed_manifest_and_duty_allocation:
            uncertain = True
            continue
        people = r.assigned_onboard_operating_emergency_or_service_people
        if (min(people, r.invited_nonpaying_guests_including_owner, r.completed_nm, r.scheduled_hours_underway) < 0
                or not 0 <= r.ordinary_navigation_automation_fraction <= 1):
            raise ValueError("Impossible people, movement or automation field")
        if not (r.permitted_ordinary_passage_on_declared_mode_at_both_ports and r.completed_passage):
            excluded += 1
            continue
        marine_scope = r.completed_nm >= 50 and r.origin and r.destination
        if people == 0 and marine_scope:
            approved[r.hull].append(r)
        elif 8 <= people <= 24 and marine_scope:
            limited_team[r.hull].append(r)
        elif people > 24 and marine_scope and r.ordinary_navigation_automation_fraction > 0.5:
            larger_automated[r.hull].append(r)
        else:
            scope_rejection += 1
        if people == 0 and (r.approved_sheltered_daytime_outing and r.completed_nm >= 2
                            and (r.origin_us or r.destination_us) and r.invited_nonpaying_guests_including_owner >= 10):
            sheltered[r.hull].append(r)
    for r in dockside:
        if (r.hull in hulls and eligible(hulls[r.hull]) and r.date.year == YEAR
                and r.approved_us_berth and r.guests_stayed_overnight and r.no_assigned_staff_remained_after_handover):
            dock[r.hull].add(r.date)

    def outcome(value):
        return True if value else None if uncertain else False

    main = {hull for hull, rows in approved.items() if passage_scope(rows, 6, True)}
    any_place = {hull for hull, rows in approved.items() if passage_scope(rows, 6, False)}
    long_night = {hull for hull, rows in approved.items() if passage_scope(rows, 12, True)}
    short = {hull for hull, rows in sheltered.items() if len(rows) >= 6 and len({r.date.month for r in rows}) >= 3}
    hotel = {hull for hull, nights in dock.items() if len(nights) >= 3}
    smaller = {hull for hull, rows in limited_team.items() if passage_scope(rows, 6, True)}
    larger = {hull for hull, rows in larger_automated.items() if passage_scope(rows, 6, True)}
    unoccupied = empty_variant(empty_comparable, source_complete=source_complete)
    owner_groups = {hulls[h].owner_group for h in main if hulls[h].owner_group}
    return {
        "u_s_calling_guest_voyages": outcome(main),
        "any_country_qualifying_guest_voyages": outcome(any_place),
        "u_s_twelve_hour_overnights": outcome(long_night),
        "two_independently_owned_u_s_qualifying_yachts": (
            None if len(main) >= 2 and len(owner_groups) < 2 and any(not hulls[h].owner_group for h in main)
            else outcome(len(owner_groups) >= 2)
        ),
        "main_or_sheltered_daytime": outcome(main | short),
        "main_sheltered_or_dockside_hotel": outcome(main | short | hotel),
        "comparable_approved_empty_navigating_vessel": unoccupied,
        "u_s_main_or_approved_empty_comparable_vessel": True if unoccupied is True else outcome(main),
        "qualified_comparator_hulls_with_8_to_24_aboard": sorted(smaller),
        "qualified_comparator_hulls_with_large_team_and_automation": sorted(larger),
        "qualifying_u_s_hulls": sorted(main),
        "ordinarily_approved_completed_crew_free_passages_by_hull": {h: len(v) for h, v in approved.items()},
        "incomplete_or_explicitly_unapproved_recorded_attempts": excluded,
        "recorded_completed_passages_outside_main_or_staffed_comparator_scope": scope_rejection,
    }
