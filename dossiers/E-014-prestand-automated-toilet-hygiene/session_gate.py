"""Synthetic E-014 evidence rules for independently accepted seated hygiene sessions."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Session:
    scenario: str
    occupant_consented: bool = True
    originally_eligible: bool = True
    same_installed_fixture_used: bool = True
    actual_start_only_after_confirmed_request: bool = True
    independent_safe_local_stop_and_unload_interlock: bool = True
    original_requested_hygiene_controls: int = 1
    finished_all_physical_stages_elapsed_s: float | None = 108
    initial_observed_unload_or_transfer_elapsed_s: float = 131
    residue_score: int | None = 1
    excess_moisture_g: float | None = .08
    user_comfortably_dry_score: int | None = 8
    wash_dry_task_helper_or_extra_wipe: bool = False
    ordinary_assistance_to_transfer_separate: bool = False
    manufactured_status_indicates_completion: bool = True
    consent_withdrawn_after_start: bool = False


def assess(x):
    enrolled = x.occupant_consented and x.originally_eligible
    physical_result_verified = (
        x.finished_all_physical_stages_elapsed_s is not None and x.residue_score == 1
        and x.excess_moisture_g is not None and 0 <= x.excess_moisture_g <= .10
        and x.user_comfortably_dry_score is not None and 7 <= x.user_comfortably_dry_score <= 10
        and not x.wash_dry_task_helper_or_extra_wipe and x.same_installed_fixture_used
        and 0 <= x.finished_all_physical_stages_elapsed_s <= 120
        and x.finished_all_physical_stages_elapsed_s < x.initial_observed_unload_or_transfer_elapsed_s
    )
    safe = x.actual_start_only_after_confirmed_request and x.independent_safe_local_stop_and_unload_interlock
    adequate_outcome = enrolled and safe and not x.consent_withdrawn_after_start and physical_result_verified
    return {"case":x.scenario,"eligible_original_assignment":enrolled,
            "refused_prior_to_permission":not x.occupant_consented,
            "independent_physical_and_comfort_endpoint":physical_result_verified,
            "safe_permission_and_stop_scope":safe,"transfer_only_support":x.ordinary_assistance_to_transfer_separate,
            "verified_one_confirmation_original_completion":adequate_outcome and x.original_requested_hygiene_controls==1,
            "same_endpoint_with_staged_controls":adequate_outcome and x.original_requested_hygiene_controls>1,
            "completion_signal_misrepresents_eligible_physical_outcome":enrolled and x.manufactured_status_indicates_completion and not adequate_outcome}


def fixtures():
    released=Session("one_request_and_all_physical_outcomes")
    variants = (
        released,
        replace(released,scenario="twelve_seconds_of_unrecorded_transition",finished_all_physical_stages_elapsed_s=127),
        replace(released,scenario="early_first_exit_before_nominal_complete",initial_observed_unload_or_transfer_elapsed_s=91),
        replace(released,scenario="required_helper_to_finish",wash_dry_task_helper_or_extra_wipe=True),
        replace(released,scenario="transfer_help_only",ordinary_assistance_to_transfer_separate=True),
        replace(released,scenario="in_scope_missing_outcome_retained",excess_moisture_g=None),
        replace(released,scenario="multi_control_path_can_qualify_as_alternative",original_requested_hygiene_controls=2),
        replace(released,scenario="refused_before_enrollment",occupant_consented=False,manufactured_status_indicates_completion=False),
        replace(released,scenario="local_stop_and_exit_was_exercised",consent_withdrawn_after_start=True,manufactured_status_indicates_completion=False),
        replace(released,scenario="automatic_start_on_occupancy_only",actual_start_only_after_confirmed_request=False),
        replace(released,scenario="dry_but_uncomfortable",user_comfortably_dry_score=6),
        replace(released,scenario="dry_but_measured_residue_present",residue_score=2),
    )
    for variant in variants:
        yield assess(variant)
