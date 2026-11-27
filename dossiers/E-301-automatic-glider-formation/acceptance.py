"""Audit verified recreational flight, performance, rotation and recovery evidence."""

from dataclasses import dataclass
from datetime import date
from fractions import Fraction


@dataclass(frozen=True)
class OriginalSession:
    original_id: str
    independent_program: str
    originally_authorized_on: date
    flown_on: date | None
    actual_group_count: int
    responsible_pilot_authority_verified: bool
    authorized_eligible_rigid_foot_launch_airframes: bool
    inside_qualified_conditions_and_separation: bool
    automatic_position_hold: bool
    automated_position_changes: bool
    automated_rotations_completed: int
    pilot_initiated_rotations_completed: int
    simultaneous_hold_through_two_rotations: bool
    continuous_pilot_correction: bool
    original_duty_completed: bool
    independently_witnessed_actual_abort_exercise: bool
    unresolved_hazard: bool = False

    def real_eligible(self):
        return (self.flown_on is not None and self.flown_on >= self.originally_authorized_on
                and self.flown_on.year in (2035,2036)
                and self.actual_group_count >= 3 and self.responsible_pilot_authority_verified
                and self.authorized_eligible_rigid_foot_launch_airframes
                and self.inside_qualified_conditions_and_separation and not self.unresolved_hazard)


@dataclass(frozen=True)
class Improvement:
    follower_savings: Fraction
    follower_one_sided_95_lower: Fraction | None
    group_savings: Fraction
    group_one_sided_95_lower: Fraction | None
    qualified_comparable_flight_and_independent_reference: bool
    frozen_matched_method_and_time_weights: bool
    independently_verified_released_evidence: bool

    def status(self):
        if (not self.qualified_comparable_flight_and_independent_reference or not self.frozen_matched_method_and_time_weights
                or not self.independently_verified_released_evidence):
            return None
        if self.follower_savings < Fraction(1,10) or self.group_savings < Fraction(2,25):
            return False
        bounds = self.follower_one_sided_95_lower, self.group_one_sided_95_lower
        if any(x is None for x in bounds):
            return None
        if bounds[0] > self.follower_savings or bounds[1] > self.group_savings:
            raise ValueError("Lower bounds exceed the estimated benefit.")
        return all(x > 0 for x in bounds)


def branch_duty(row, mode):
    if not row.real_eligible() or not row.original_duty_completed or not row.automatic_position_hold:
        return False
    if row.continuous_pilot_correction:
        return False
    if mode == "hold":
        return True
    automatically_rotated = row.automated_position_changes and row.automated_rotations_completed >= 2
    if mode == "simultaneous":
        return automatically_rotated and row.simultaneous_hold_through_two_rotations
    if mode == "pilot_initiated_union":
        return automatically_rotated or row.pilot_initiated_rotations_completed >= 2
    return automatically_rotated


def session_gates(sessions, approved_independent_programs, original_roster_independently_verified,
                  no_material_collision_control_hazard, independent_safety_envelope_and_real_abort_review):
    rows = list(sessions)
    ids = [row.original_id for row in rows]
    if len(set(ids)) != len(ids) or any(not key for key in ids):
        raise ValueError("Reconcile each initial session once in the original ledger.")
    if any(row.independent_program not in approved_independent_programs or row.originally_authorized_on.year not in (2035,2036)
           or min(row.actual_group_count,row.automated_rotations_completed,row.pilot_initiated_rotations_completed) < 0 for row in rows):
        raise ValueError("Assess the original qualified programme, session dates and counts.")
    eligible = [row for row in rows if row.real_eligible()]
    sites = {row.independent_program for row in eligible}
    real_abort = any(row.independently_witnessed_actual_abort_exercise for row in eligible)
    performance = {}
    for mode in ("hold","automatic","simultaneous","pilot_initiated_union"):
        count = sum(branch_duty(row,mode) for row in rows)
        frac = Fraction(count,len(rows)) if rows else Fraction(0)
        performance[mode] = (count, frac)
    observed = (original_roster_independently_verified and independent_safety_envelope_and_real_abort_review
                and no_material_collision_control_hazard is not None)
    unresolved = any(row.unresolved_hazard for row in rows)
    qualified_header = (no_material_collision_control_hazard and real_abort and len(eligible) >= 30 and len(sites) >= 2)
    safety_resolved = not unresolved or no_material_collision_control_hazard is False
    return dict(original_sessions=len(rows),flown_eligible=len(eligible),operative_programs=len(sites),
                actual_abort_verified=real_abort,mode_duty=performance,
                recurring_scope_verified=qualified_header if observed and safety_resolved else None)


def evaluate(sessions, branch_improvements, approved_independent_programs, *, original_roster_independently_verified,
             no_material_collision_control_hazard, independent_safety_envelope_and_real_abort_review,
             alternate_same_dates_programs_and_session_count_verified=False,
             alternate_qualified_safety_success_and_95pct_original_mission_time=False):
    result = session_gates(sessions, approved_independent_programs,original_roster_independently_verified,
                           no_material_collision_control_hazard,independent_safety_envelope_and_real_abort_review)
    for mode, (_, ratio) in result["mode_duty"].items():
        evidence = branch_improvements.get(mode)
        scope = result["recurring_scope_verified"]
        if scope is None:
            state = None
        elif not scope or ratio < Fraction(9,10):
            state = False
        else:
            state = evidence.status() if evidence else None
        result[mode] = state
    result["ordered_alternative"] = (result["automatic"] is False and alternate_same_dates_programs_and_session_count_verified
                                     and alternate_qualified_safety_success_and_95pct_original_mission_time)
    return result
