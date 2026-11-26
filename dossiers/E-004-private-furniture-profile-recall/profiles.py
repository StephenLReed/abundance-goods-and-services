"""Synthetic evidence replay for private settings and measured physical recall."""

from dataclasses import asdict, dataclass, replace


@dataclass(frozen=True)
class Request:
    case: str
    originally_eligible: bool = True
    explicit_confirmed_holder_action: bool = True
    present_occupant_matches: bool = True
    intended_chair_matches: bool = True
    fresh_active_grant: bool = True
    chair_can_deliver_approved_settings: bool = True
    safe_scope_clipping_disclosed: bool = True
    expected_depth_mm: float = 460.
    expected_support_newtons_per_mm: float = 8.
    measured_actual_depth_mm: float = 459.7
    measured_actual_support_newtons_per_mm: float = 8.1
    expected_thermal_mode: str = "warm_supported_contact"
    independently_verified_actual_thermal_delivery: str = "warm_supported_contact"
    presentation_s: float = 13.
    thermal_control_started_s: float = 18.
    verified_unsupported_outcome_disclosed: bool = False
    consent_revoked_before_effect: bool = False
    accepted_a_personal_effect: bool = True
    verified_host_durable_plaintext: bool = False
    verified_attributable_host_derivative: bool = False
    verified_plaintext_in_support_or_backup: bool = False
    holder_can_export_update_and_recover_independently: bool = True


def score(x):
    may_act=(x.explicit_confirmed_holder_action and x.present_occupant_matches and x.intended_chair_matches
             and x.fresh_active_grant and x.chair_can_deliver_approved_settings and not x.consent_revoked_before_effect)
    settings_delivered=(
        abs(x.measured_actual_depth_mm-x.expected_depth_mm)<=5
        and x.expected_support_newtons_per_mm>0
        and abs(x.measured_actual_support_newtons_per_mm-x.expected_support_newtons_per_mm)<=.10*x.expected_support_newtons_per_mm+1e-12
        and x.independently_verified_actual_thermal_delivery==x.expected_thermal_mode
        and x.presentation_s<=30 and x.thermal_control_started_s<=30
    )
    improper=x.accepted_a_personal_effect and not may_act
    bad_storage=(x.verified_host_durable_plaintext or x.verified_attributable_host_derivative
                 or x.verified_plaintext_in_support_or_backup)
    functional=x.originally_eligible and may_act and x.accepted_a_personal_effect and settings_delivered and x.safe_scope_clipping_disclosed
    private=functional and not bad_storage and x.holder_can_export_update_and_recover_independently
    return {"accepted_authority_scope":may_act,"timely_two_fit_and_actual_thermal_scope":functional,
            "original_denial_or_mismatch_safe":not improper and (not x.chair_can_deliver_approved_settings or not may_act),
            "observed_wrong_or_out_of_scope_effect":improper,"observed_unauthorized_durable_use_or_disclosure":bad_storage,
            "private_control_and_qualified_service":private}


def fixtures():
    r=Request("original_allowed_recall")
    no_effect={"originally_eligible":False,"accepted_a_personal_effect":False,"independently_verified_actual_thermal_delivery":""}
    alternatives=(
        r,
        replace(r,case="wrong_person_correct_phone_denied",present_occupant_matches=False,**no_effect),
        replace(r,case="wrong_chair_denied",intended_chair_matches=False,**no_effect),
        replace(r,case="revoked_before_motion_denied",consent_revoked_before_effect=True,**no_effect),
        replace(r,case="expired_grant_denied",fresh_active_grant=False,**no_effect),
        replace(r,case="user_refused_recognition",explicit_confirmed_holder_action=False,**no_effect),
        replace(r,case="unsafe_wrong_person_setting_applied",present_occupant_matches=False,originally_eligible=False),
        replace(r,case="unverified_safe_limit_unavailable",chair_can_deliver_approved_settings=False,
                accepted_a_personal_effect=False,verified_unsupported_outcome_disclosed=True),
        replace(r,case="chair_displays_setting_without_any_thermal_delivery",independently_verified_actual_thermal_delivery="display_only"),
        replace(r,case="later_physical_response_does_not_rescue_original",presentation_s=35.),
        replace(r,case="second_adjustment_dimension_misses_target",measured_actual_support_newtons_per_mm=9.3),
        replace(r,case="regional_setting_silently_clipped",safe_scope_clipping_disclosed=False),
        replace(r,case="correct_outcome_with_vendor_readable_storage",verified_host_durable_plaintext=True),
        replace(r,case="correct_outcome_with_attributable_derivative",verified_attributable_host_derivative=True),
        replace(r,case="same_vendor_diagnostics_retained",verified_plaintext_in_support_or_backup=True),
        replace(r,case="holder_cannot_restore_or_correct_profile",holder_can_export_update_and_recover_independently=False),
    )
    decisions=[{**asdict(x),**score(x)} for x in alternatives]
    crosswalk=[]
    for physical in (436.,460.,468.,480.):
        for receiver,start,width in (("source",430,40),("second_manufacturer",420,80),("shorter_second_manufacturer",410,45)):
            preferred=(physical-430)/40
            valid_source_fraction=0<=preferred<=1
            repeated_knob=start+preferred*width if valid_source_fraction else ""
            measured=min(max(physical,start),start+width)
            original_supported=start<=physical<=start+width
            crosswalk.append({"physical_source_goal_mm":physical,"receiver":receiver,
                              "receiver_min_loaded_mm":start,"receiver_max_loaded_mm":start+width,
                              "source_fraction_supported":valid_source_fraction,"source_normalized_setting":preferred if valid_source_fraction else "","measured_if_copy_same_fraction_mm":repeated_knob,
                              "measured_physical_setting_if_receiver_locally_allows_mm":measured,
                              "unaltered_target_supported":original_supported,
                              "source_preset_qualified_at_receipt_within_5_mm":original_supported and abs(measured-physical)<=5,
                              "revised_value_requires_separate_user_confirmation":not original_supported})
    return {"original_profile_scope_cases":decisions,"measured_coordinate_crosswalk":crosswalk}


def main():
    from csv import DictWriter
    from pathlib import Path

    dest=Path(__file__).resolve().parent/"projections"
    dest.mkdir(exist_ok=True)
    for key,rows in fixtures().items():
        with (dest/(key+".csv")).open("w",encoding="utf-8",newline="") as f:
            writer=DictWriter(f,fieldnames=rows[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__=="__main__":
    main()
