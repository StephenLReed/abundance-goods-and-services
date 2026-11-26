"""Replay operative origin and the approved private-jetport movement denominator."""

from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from datetime import date

START, END = date(2036, 1, 1), date(2036, 12, 31)
HUMAN_MODES = {"human_digital", "human_staffed"}


@dataclass(frozen=True)
class Airport:
    site: str
    domestic_and_civil: bool
    private_airport_level_control: bool
    ordinarily_authorized_for_declared_service: bool
    declared_envelope_date: date
    service_architecture: str
    approved_machine_clearance_authority: bool
    continuously_released_qualified_controller_reversion: bool
    onsite_monitor_could_stop_or_revert: bool


@dataclass(frozen=True)
class Clearance:
    kind: str
    actually_issued: bool
    system_created_operative_instruction: bool
    individualized_human_composition: bool = False
    individualized_human_approval: bool = False
    individualized_human_relay: bool = False


@dataclass(frozen=True)
class Movement:
    original_id: str
    site: str
    day: date
    independent_owner_or_operator: str
    ordinary_committed_service_within_original_envelope: bool
    authorized_ordinary_control_or_coordination: bool
    actual_arrival_or_departure: bool
    flight_rules: str
    required_local_clearances: frozenset[str]
    recorded_local_clearances: tuple[Clearance, ...]
    reversion: bool = False
    exception_cause: str = ""


def authentic_machine_movement(row):
    if row.reversion or not row.required_local_clearances:
        return False
    by_kind = defaultdict(list)
    for c in row.recorded_local_clearances:
        if c.actually_issued:
            by_kind[c.kind].append(c)
    for kind in row.required_local_clearances:
        if not by_kind[kind] or any(
            not c.system_created_operative_instruction or c.individualized_human_composition
            or c.individualized_human_approval or c.individualized_human_relay
            for c in by_kind[kind]
        ):
            return False
    return True


def score(airports, movements):
    lookup = {a.site: a for a in airports}
    if len(lookup) != len(airports) or len({m.original_id for m in movements}) != len(movements):
        raise ValueError("Use distinct airports and original movement identifiers")
    grouped = defaultdict(list)
    no_movement = defaultdict(int)
    for m in movements:
        if (m.site not in lookup or not START <= m.day <= END
                or not m.ordinary_committed_service_within_original_envelope):
            continue
        if not m.actual_arrival_or_departure:
            no_movement[m.site] += 1
        else:
            # All actual in-envelope movements stay. Missing or defective authority blocks the facility and never trims a denominator.
            grouped[m.site].append(m)
    output = {}
    for site, a in lookup.items():
        cohort = grouped[site]
        total = len(cohort)
        ifr = sum(m.flight_rules == "IFR" for m in cohort)
        entities = len({m.independent_owner_or_operator for m in cohort if m.independent_owner_or_operator})
        authority = a.domestic_and_civil and a.private_airport_level_control and a.ordinarily_authorized_for_declared_service
        comparable = (authority and a.declared_envelope_date < START and total >= 200 and ifr >= 50 and entities >= 2
                      and all(m.authorized_ordinary_control_or_coordination for m in cohort))
        machine = a.service_architecture in {"machine_supervised", "machine_no_local"}
        approved = comparable and machine and a.approved_machine_clearance_authority
        automated = sum(authentic_machine_movement(m) for m in cohort) if machine else 0
        eligibility = approved and 10 * automated >= 9 * total and a.continuously_released_qualified_controller_reversion
        output[site] = {
            "scope_comparable": comparable, "actual_handover_or_manual_in_same_denominator": sum(m.reversion for m in cohort),
            "actual_movement_denominator": total, "actual_ifr": ifr, "independent_groups": entities,
            "unexecuted_requests_preserved": no_movement[site], "fully_machine_originated_movements": automated,
            "primary_onsite": eligibility and a.onsite_monitor_could_stop_or_revert
            and a.service_architecture == "machine_supervised",
            "machine_without_onsite": eligibility and not a.onsite_monitor_could_stop_or_revert
            and a.service_architecture == "machine_no_local",
            "qualified_human_digital_or_staffed": comparable and a.service_architecture in HUMAN_MODES,
            "lawful_nontowered_comparator": comparable and a.service_architecture == "non_towered",
        }
    return output


def example_inputs():
    site = Airport("jetport", True, True, True, date(2035, 12, 1), "machine_supervised", True, True, True)
    both = frozenset({"ground", "runway"})
    computer = (Clearance("ground", True, True), Clearance("runway", True, True))
    hand = (Clearance("ground", True, True), Clearance("runway", True, False, individualized_human_composition=True))
    moves = tuple(
        Movement(str(i), site.site, START, f"owner_{i%2}", True, True, True, "IFR" if i<50 else "VFR", both,
                 computer if i<180 else hand, reversion=i>=180, exception_cause="controller_reversion" if i>=180 else "")
        for i in range(200)
    )

    return site, computer, hand, moves


def exception_replay(rows):
    counts = Counter()
    for movement in rows:
        if not START <= movement.day <= END or not movement.ordinary_committed_service_within_original_envelope:
            continue
        executed = movement.actual_arrival_or_departure
        if not executed or not authentic_machine_movement(movement):
            cause = movement.exception_cause or "none_verified"
            counts[movement.site, executed, cause] += 1
    for (site, moved, cause), count in sorted(counts.items()):
        yield {"site": site, "actual_arrival_or_departure": moved, "recorded_cause": cause, "count": count}


def examples():
    site, computer, hand, moves = example_inputs()

    def test(airport=site, records=moves):
        return score((airport,), records)[site.site]

    def change_original(clearance):
        return test(records=(replace(moves[0], recorded_local_clearances=clearance), *moves[1:]))

    return {
        "90_percent_200_actual_and_50_ifr": test(),
        "199_actual_and_one_unexecuted": test(records=(replace(moves[0], actual_arrival_or_departure=False), *moves[1:])),
        "exactly_49_ifr": test(records=(replace(moves[0], flight_rules="VFR"), *moves[1:])),
        "controller_authored_digital_message": change_original(hand),
        "individual_approval_is_human_even_if_model_drafts": change_original((
            computer[0], replace(computer[1], individualized_human_approval=True))),
        "individual_controller_relay": change_original((
            computer[0], replace(computer[1], individualized_human_relay=True))),
        "some_but_not_all_required_steps_issued": change_original(computer[:1]),
        "public_airport_cannot_join_via_private_tower_contract": test(replace(site, private_airport_level_control=False)),
        "original_scope_cannot_be_frozen_after_window_starts": test(replace(site, declared_envelope_date=START)),
        "qualified_controller_not_continuously_available": test(replace(site, continuously_released_qualified_controller_reversion=False)),
        "closed_or_outage_request_where_nothing_moved_preserved": test(records=(
            *moves, replace(moves[0], original_id="no-movement", actual_arrival_or_departure=False, exception_cause="weather"))),
        "second_independent_owner_required": test(records=tuple(
            replace(m, independent_owner_or_operator="same") for m in moves)),
        "no_local_attendant_as_separate_branch": test(replace(
            site, service_architecture="machine_no_local", onsite_monitor_could_stop_or_revert=False)),
        "human_digital_comparator": test(replace(
            site, service_architecture="human_digital", approved_machine_clearance_authority=False
        ), tuple(replace(m, recorded_local_clearances=hand, reversion=False) for m in moves)),
        "non_towered_equal_activity_without_tower_clearance": test(replace(
            site, service_architecture="non_towered", approved_machine_clearance_authority=False
        ), tuple(replace(m, required_local_clearances=frozenset(), recorded_local_clearances=(), reversion=False) for m in moves)),
    }
