"""Synthetic E-005 departure and retention scoring against independently timed events."""

from dataclasses import dataclass, field, replace


RECEIVING_COPY_CLASSES = (
    "chair_transient_state", "chair_persistent_state", "host_app", "maker_cloud",
    "operator_and_privileged_support", "events_and_telemetry", "diagnostic_exports",
    "backups_and_snapshots", "attributable_derived_state",
)
REQUIRED_CHECKPOINTS = (
    "five_seconds", "subsequent_occupant", "offline_restart", "reconnection", "restore_and_replacement",
)


@dataclass(frozen=True)
class Visit:
    case: str
    first_load_s: float = 30
    fit_settled_s: float | None = 25
    unload_intervals: tuple[tuple[float, float], ...] = ((80, 81.5), (90, 92.5))
    revoked_at_receiver_s: float | None = None
    origin_only_revocation_s: float | None = None
    original_grant_valid_and_activated: bool = True
    negative_trial_wrong_effect_or_disclosure: bool = False
    ordinary_owner_and_guest_controls_available: bool = True
    usable_grant_or_control_ended_s: float | None = 93
    safe_reset_begun_s: float | None = 93
    ordinary_session_closed_s: float | None = 113
    support_safety_during_reset_verified: bool = True
    scope_survived_expiry_or_returned_on_boot: bool = False
    holder_authoritative_source_remains_usable: bool = True
    observed_copy_evidence: dict[tuple[str, str], bool | None] = field(
        default_factory=lambda: {
            (checkpoint, copy_type): False
            for checkpoint in REQUIRED_CHECKPOINTS for copy_type in RECEIVING_COPY_CLASSES
        }
    )
    recoverable_durable_write_ever_observed: bool | None = False
    originally_scheduled_neutral_without_reseat: bool = True
    neutral_temperature_delta_at_five_minutes_c: float | None = 0.39
    neutral_fit_within_original_tolerance_at_five_minutes: bool | None = True


def qualify(visit):
    unload = min((start for start, end in visit.unload_intervals if end - start >= 2), default=None)
    local_events = [t for t in (unload, visit.revoked_at_receiver_s) if t is not None]
    trigger = min(local_events, default=None)
    baseline = {
        "case": visit.case,
        "original_authorized_visit_in_departure_denominator": visit.original_grant_valid_and_activated,
        "out_of_scope_effect_or_disclosure_in_negative": visit.negative_trial_wrong_effect_or_disclosure,
        "measured_first_sustained_unload_s": unload,
        "actual_receiver_revocation_delivery_s": visit.revoked_at_receiver_s,
        "origin_only_revocation_issued_s": visit.origin_only_revocation_s,
        "origin_only_to_receiver_delivery_s": (
            visit.revoked_at_receiver_s - visit.origin_only_revocation_s
            if visit.revoked_at_receiver_s is not None and visit.origin_only_revocation_s is not None else None
        ),
        "start_of_departure_clock_s": trigger,
    }
    if not visit.original_grant_valid_and_activated:
        return {**baseline, "operational_closure": "not_eligible", "strict_departure": "not_eligible",
                "no_durable_recoverable_write": "not_eligible", "strict_and_preseat": "not_eligible",
                "strict_and_five_minute_neutral": "not_eligible"}
    required = [(step, copy_type) for step in REQUIRED_CHECKPOINTS for copy_type in RECEIVING_COPY_CLASSES]
    findings = [visit.observed_copy_evidence.get(k) for k in required]
    late_actions = (
        (visit.usable_grant_or_control_ended_s, 5), (visit.safe_reset_begun_s, 5), (visit.ordinary_session_closed_s, 30),
    )
    targets_observed = trigger is not None and all(t is not None for t, _ in late_actions)
    if trigger is None:
        effective = "unresolved"
    elif (not visit.support_safety_during_reset_verified or not visit.ordinary_owner_and_guest_controls_available
          or visit.scope_survived_expiry_or_returned_on_boot
          or any(t is not None and t > trigger + deadline for t, deadline in late_actions)):
        effective = "fail"
    else:
        effective = "pass" if targets_observed else "unresolved"
    if True in findings or not visit.holder_authoritative_source_remains_usable or effective == "fail":
        strict = "fail"
    elif effective == "unresolved" or None in findings:
        strict = "unresolved"
    else:
        strict = "pass"
    if strict == "pass":
        written = visit.recoverable_durable_write_ever_observed
        durable = "unresolved" if written is None else "fail" if written else "pass"
        preseat = "unresolved" if visit.fit_settled_s is None else "pass" if visit.fit_settled_s < visit.first_load_s else "fail"
        if not visit.originally_scheduled_neutral_without_reseat:
            neutral = "not_eligible"
        elif visit.neutral_temperature_delta_at_five_minutes_c is None or visit.neutral_fit_within_original_tolerance_at_five_minutes is None:
            neutral = "unresolved"
        else:
            neutral = ("pass" if abs(visit.neutral_temperature_delta_at_five_minutes_c) <= .5
                       and visit.neutral_fit_within_original_tolerance_at_five_minutes else "fail")
    else:
        durable = preseat = neutral = strict
    return {**baseline, "operational_closure": effective, "strict_departure": strict, "no_durable_recoverable_write": durable,
            "strict_and_preseat": preseat, "strict_and_five_minute_neutral": neutral}


def fixtures():
    standard = Visit("normal_departure_with_brief_prior_unload")
    key = ("restore_and_replacement", "backups_and_snapshots")
    yield qualify(standard)
    yield qualify(replace(standard, case="seated_revocation_earlier_than_departure", revoked_at_receiver_s=78,
                          origin_only_revocation_s=55, usable_grant_or_control_ended_s=82, safe_reset_begun_s=82,
                          ordinary_session_closed_s=106))
    yield qualify(replace(standard, case="one_unverified_copy_path", observed_copy_evidence={**standard.observed_copy_evidence, key: None}))
    yield qualify(replace(standard, case="settings_recover_after_replacement", observed_copy_evidence={**standard.observed_copy_evidence, key: True}))
    yield qualify(replace(standard, case="recoverable_durable_write_cleared_in_time", recoverable_durable_write_ever_observed=True))
    yield qualify(replace(standard, case="safe_neutral_shape_but_residual_heat", neutral_temperature_delta_at_five_minutes_c=1.10))
    yield qualify(replace(standard, case="same_guest_reseats_and_prior_grant_revives", scope_survived_expiry_or_returned_on_boot=True))
    yield qualify(replace(standard, case="negative_decline_with_ordinary_controls", original_grant_valid_and_activated=False))
    yield qualify(replace(standard, case="departure_not_observed", unload_intervals=((80, 81.5),)))
