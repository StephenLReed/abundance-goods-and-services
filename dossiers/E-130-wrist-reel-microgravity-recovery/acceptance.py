"""Verify prospective recovery samples and the separately approved onboard configuration."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from itertools import combinations
from math import isfinite


@dataclass(frozen=True)
class Period:
    period: str
    vehicle_platform: str
    occupied_cabin: str
    flight: str
    started_on: date
    verified_us_operated_occupied_cabin_in_microgravity: bool
    prospectively_scheduled_and_records_independently_verified: bool
    approved_recovery_procedure: bool | None
    declared_passenger_couch_count: int | None
    couches_with_approved_recovery_reel: int | None
    all_required_ring_variants_passed_independent_acceptance: bool | None


@dataclass(frozen=True)
class Attempt:
    attempt: str
    period: str
    occupant: str
    prospective_cohort: str
    originally_assigned_sequence: int
    actual_use_day: date
    wore_the_cabin_wrist_reel_from_unattached_start: bool
    nearest_load_rated_anchor_from_occupant_com_m: float
    signed_grip_to_anchor_reach_gap_m: float
    successful_engagement_with_approved_load_rated_anchor: bool
    translation_into_reach_or_stable_support: bool
    approved_force_speed_approach_and_release_limits_respected: bool
    backstop_never_provided_useful_tension: bool
    acquisition: str
    physical_contact_with_other_hold_while_acquiring_target: bool
    jam_occurred: bool = False
    independently_verified_recovery_after_jam: bool = False


def can_count(p):
    return (p.started_on<=date(2036,12,31) and p.verified_us_operated_occupied_cabin_in_microgravity
            and p.prospectively_scheduled_and_records_independently_verified and p.approved_recovery_procedure is not False)


def recurring_pair(left,right):
    return (left.vehicle_platform==right.vehicle_platform and left.occupied_cabin==right.occupied_cabin
            and abs((left.started_on-right.started_on).days)>=30)


def success(r,strict):
    if r.acquisition not in {"wearer_deployed_stored_tip","partner","prepositioned_line_end","already_attached","failed"}:
        raise ValueError("Classify actual acquisition and assistance without skipping failures")
    if not all(isfinite(v) for v in (r.nearest_load_rated_anchor_from_occupant_com_m,r.signed_grip_to_anchor_reach_gap_m)):
        raise ValueError("Record useful starting geometry")
    return (r.wore_the_cabin_wrist_reel_from_unattached_start and r.nearest_load_rated_anchor_from_occupant_com_m>=1
            and r.signed_grip_to_anchor_reach_gap_m>0 and r.successful_engagement_with_approved_load_rated_anchor
            and r.translation_into_reach_or_stable_support and r.approved_force_speed_approach_and_release_limits_respected
            and r.backstop_never_provided_useful_tension and r.acquisition not in {"already_attached","failed"}
            and (not strict or (r.acquisition=="wearer_deployed_stored_tip" and not r.physical_contact_with_other_hold_while_acquiring_target)))


def complete_couches(p):
    if p.declared_passenger_couch_count is None or p.couches_with_approved_recovery_reel is None:
        return None
    if not 0<=p.couches_with_approved_recovery_reel<=p.declared_passenger_couch_count or p.declared_passenger_couch_count == 0:
        raise ValueError("Actual installation cannot exceed a positive couch count")
    return p.declared_passenger_couch_count==p.couches_with_approved_recovery_reel


def score(periods,attempts,*,source_complete):
    registry={r.period:r for r in periods}
    ids={r.attempt for r in attempts}
    sequence={(r.period,r.prospective_cohort,r.originally_assigned_sequence) for r in attempts}
    if len(registry)!=len(periods) or len(ids)!=len(attempts) or len(sequence)!=len(attempts):
        raise ValueError("Canonical periods, trial IDs and prospective cohort sequences must be unique")
    data=defaultdict(list)
    diagnostic={}
    unknown=not source_complete
    for r in attempts:
        if r.period not in registry or r.prospective_cohort not in {"general","strict"}:
            raise ValueError("Each attempt needs a documented period and prospective cohort")
        if not r.occupant or r.originally_assigned_sequence<1 or not registry[r.period].started_on<=r.actual_use_day<=date(2036,12,31):
            raise ValueError("Trials need their actual occupant and date")
        data[r.period,r.prospective_cohort].append(r)
    for p in periods:
        for cohort in ("general","strict"):
            first=[r for r in data[p.period,cohort] if r.originally_assigned_sequence<=5]
            later_present=any(r.originally_assigned_sequence>5 for r in data[p.period,cohort])
            if can_count(p) and len(first)<5 and later_present:
                unknown=True
            diagnostic[p.period,cohort]={"eligible_attempt_records":len(first),
                                        "successes":sum(success(r,cohort=="strict") for r in first),
                                        "unique_people":{r.occupant for r in first},
                                        "actual_prepositioned_examples":sum(r.acquisition=="prepositioned_line_end" for r in first)}
    def meets_pair(first,second,cohort):
        x,y=(diagnostic[p.period,cohort] for p in (first,second))
        outcomes=(x["successes"],y["successes"])
        return (x["eligible_attempt_records"]==y["eligible_attempt_records"]==5 and min(outcomes)>=3
                and sum(outcomes)>=8 and len(x["unique_people"] | y["unique_people"])>=3)
    general=couches=open_target=ring=False
    couch_unknown=ring_unknown=False
    for first,second in combinations([p for p in periods if can_count(p)],2):
        if not recurring_pair(first,second) or not meets_pair(first,second,"general"):
            continue
        if None in (first.approved_recovery_procedure,second.approved_recovery_procedure):
            unknown=True
            continue
        general=True
        provisioning=(complete_couches(first),complete_couches(second))
        variants=(first.all_required_ring_variants_passed_independent_acceptance,second.all_required_ring_variants_passed_independent_acceptance)
        if None in provisioning and False not in provisioning:
            couch_unknown=True
        if None in variants and False not in variants:
            ring_unknown=True
        couches |= all(provisioning)
        ring |= all(variants)
        open_target |= all(provisioning) and meets_pair(first,second,"strict")
    jam=any(r.jam_occurred and r.independently_verified_recovery_after_jam
            and success(r,False) and can_count(registry[r.period])
            and registry[r.period].approved_recovery_procedure is True for r in attempts)
    def result(ok,extra=False):
        return True if ok else None if unknown or extra else False
    return {
        "recurring_assisted_recovery":result(general),"every_couch_on_recurring_platform":result(couches,couch_unknown),
        "every_couch_plus_repeat_unaided_recovery":result(open_target,couch_unknown),
        "all_approved_passenger_ring_variants":result(ring,ring_unknown),
        "independent_success_after_jam":True if jam else None,
        "first_five_by_period_and_cohort":diagnostic,
    }
