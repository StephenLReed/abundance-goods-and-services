"""Match paid autonomous towing, dock fitting and drone spotting at the same venues."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Venue:
    site: str
    physical_water_and_dock_location: str
    ordinary_us_tow_and_water_operation_approved: bool | None
    falling_and_abort_attempt_register_complete: bool
    all_known_falls_assessed_and_site_criteria_supported: bool | None
    actual_fall_coverage_independently_adequate: bool
    controlled_fall_program_meets_site_criteria: bool | None
    expressly_approved_separate_observer_replacement: bool | None


@dataclass(frozen=True)
class Session:
    session: str
    site: str
    day: date
    rider: str
    paid: bool
    authorized_start: bool
    completed_with_finish_or_documented_safe_recovery: bool
    skier_never_acted_as_helmsman: bool
    ordinary_tow_start_through_finish_seconds: int
    verified_auto_steer_and_speed_during_ordinary_seconds: int
    total_service_including_safety_handoff_seconds: int
    verified_auto_steer_and_speed_full_clock_seconds: int
    no_onboard_helm_or_safety_worker_during_session: bool
    verified_usable_approved_drone_coverage_through_tow_and_response: bool | None
    no_person_held_separate_observer_duty: bool


@dataclass(frozen=True)
class Fit:
    session: str
    fitted_at: datetime
    machine_measures_and_selects_equipment: bool
    machine_physically_adjusts_or_fastens_binding: bool
    no_manual_fit_correction_needed: bool
    rider_or_qualified_staff_confirmed: bool


@dataclass(frozen=True)
class Validation:
    source_event: str
    site: str
    date: date
    independent_authority_approved_representative_recovery_trial: bool
    matched_scored_configuration_and_site_conditions: bool = True


def recurring(sessions):
    return len(sessions) >= 100 and len({r.rider for r in sessions}) >= 30 and len({r.day.month for r in sessions}) >= 3


def observed_by_air(sessions):
    return len(sessions) >= 100 and len({r.day.month for r in sessions}) >= 3


def fit_enough(audits, scope):
    if scope == "physical":
        relevant = [f for f in audits if f.machine_physically_adjusts_or_fastens_binding]
    else:
        relevant = [f for f in audits if f.machine_measures_and_selects_equipment or f.machine_physically_adjusts_or_fastens_binding]
    first = sorted(relevant, key=lambda r: (r.fitted_at, r.session))[:50]
    passed = sum(f.rider_or_qualified_staff_confirmed and f.no_manual_fit_correction_needed for f in first)
    return len(first) == 50 and passed >= 45, len(first), passed


def is_accepted_session(r):
    ordinary, auto = r.ordinary_tow_start_through_finish_seconds, r.verified_auto_steer_and_speed_during_ordinary_seconds
    full, all_auto = r.total_service_including_safety_handoff_seconds, r.verified_auto_steer_and_speed_full_clock_seconds
    if not (0 <= auto <= ordinary <= full and auto <= all_auto <= full and all_auto - auto <= full - ordinary):
        raise ValueError("Ordinary and full service automation clocks do not reconcile")
    return (
        r.day.year == 2036 and bool(r.rider) and r.paid and r.authorized_start
        and r.completed_with_finish_or_documented_safe_recovery and r.skier_never_acted_as_helmsman
        and ordinary > 0 and 10 * auto >= 9 * ordinary
    )


def score(venues, sessions, audits, trials, *, source_complete):
    sites = {v.site: v for v in venues}
    payments = {r.session: r for r in sessions}
    if (len(sites) != len(venues) or len(payments) != len(sessions) or len({f.session for f in audits}) != len(audits)
            or len({t.source_event for t in trials}) != len(trials)):
        raise ValueError("Use one canonical ID per venue, attempted session, binding audit and controlled validation")
    if any(not v.physical_water_and_dock_location for v in venues):
        raise ValueError("Canonical physical operations location is required")
    if (any(r.site not in sites for r in sessions) or any(f.session not in payments for f in audits)
            or any(t.site not in sites for t in trials)):
        raise ValueError("Unlinked tow operation or test record")
    if any(f.fitted_at.date() != payments[f.session].day for f in audits):
        raise ValueError("Binding audit requires a fitting in the scored paid operating session")
    accepted = defaultdict(list)
    audit_by_site = defaultdict(list)
    controlled_trials = defaultdict(int)
    actual_attempts = defaultdict(list)
    for r in sessions:
        ok = is_accepted_session(r)
        if r.day.year == 2036:
            actual_attempts[r.site].append(r)
            if ok:
                accepted[r.site].append(r)
    counted_ids = {r.session for pool in accepted.values() for r in pool}
    for f in audits:
        if f.session in counted_ids:
            audit_by_site[payments[f.session].site].append(f)
    for t in trials:
        if (t.date <= date(2038, 9, 30) and t.independent_authority_approved_representative_recovery_trial
                and t.matched_scored_configuration_and_site_conditions):
            controlled_trials[t.site] += 1
    scopes = ("tow", "tow_and_physical_fitting", "full_supplemental_or_replacement", "broader_fitting_and_drone",
              "no_operator_or_safety_staff_aboard", "full_with_observer_replacement")
    certain = defaultdict(set)
    possible = defaultdict(set)
    records_by_site = {}
    for v in venues:
        paid = accepted[v.site]
        count_scope = recurring(paid)
        direct_or_trial = (
            v.actual_fall_coverage_independently_adequate or
            (controlled_trials[v.site] >= 20 and v.controlled_fall_program_meets_site_criteria is True)
        )
        qualified = (
            count_scope and v.ordinary_us_tow_and_water_operation_approved is True and v.falling_and_abort_attempt_register_complete
            and v.all_known_falls_assessed_and_site_criteria_supported is True and direct_or_trial
        )
        unresolved_tow = count_scope and v.ordinary_us_tow_and_water_operation_approved is not False
        fit_rows = audit_by_site[v.site]
        fit, n_fit, exact = fit_enough(fit_rows, "physical")
        broad_fit, _, _ = fit_enough(fit_rows, "physical_or_sizing")
        drone = [r for r in paid if r.verified_usable_approved_drone_coverage_through_tow_and_response is True]
        drone_possible = [r for r in paid if r.verified_usable_approved_drone_coverage_through_tow_and_response is not False]
        replaces = [r for r in drone if r.no_person_held_separate_observer_duty]
        replaces_possible = [r for r in drone_possible if r.no_person_held_separate_observer_duty]
        no_crew = recurring([r for r in paid if r.no_onboard_helm_or_safety_worker_during_session])
        results = (True, fit, fit and observed_by_air(drone), broad_fit and observed_by_air(drone),
                   no_crew, fit and observed_by_air(replaces) and v.expressly_approved_separate_observer_replacement is True)
        maybe_results = (True, fit, fit and observed_by_air(drone_possible), broad_fit and observed_by_air(drone_possible),
                         no_crew, fit and observed_by_air(replaces_possible) and v.expressly_approved_separate_observer_replacement is not False)
        region = v.physical_water_and_dock_location
        for scope, ok, maybe in zip(scopes, results, maybe_results):
            if qualified and ok:
                certain[scope].add(region)
            if unresolved_tow and maybe:
                possible[scope].add(region)
        records_by_site[v.site] = {
            "paid_completed_qualified_clock": len(paid), "first_fifty_physical_audit_n": n_fit,
            "approved_confirmed_no_manual_correction": exact, "drone_corroborated_sessions": len(drone),
            "independent_controlled_recovery_trials": controlled_trials[v.site],
            "total_attempted_sessions_2036": len(actual_attempts[v.site]),
            "incomplete_or_aborted_disclosed": sum(not r.completed_with_finish_or_documented_safe_recovery for r in actual_attempts[v.site]),
            "all_attempts_elapsed_seconds": sum(r.total_service_including_safety_handoff_seconds for r in actual_attempts[v.site]),
            "underway_seconds_in_counted_service": sum(r.ordinary_tow_start_through_finish_seconds for r in paid),
            "ordinary_auto_steer_and_speed_seconds": sum(r.verified_auto_steer_and_speed_during_ordinary_seconds for r in paid),
            "total_full_service_seconds": sum(r.total_service_including_safety_handoff_seconds for r in paid),
            "full_service_automatic_motion_seconds": sum(r.verified_auto_steer_and_speed_full_clock_seconds for r in paid),
        }
    return {
        "venues": records_by_site,
        "scope": {k: True if len(certain[k]) >= 2 else None if len(possible[k]) >= 2 or not source_complete else False
                  for k in scopes},
        "verified_distinct_sites_by_scope": {k: sorted(certain[k]) for k in scopes},
    }
