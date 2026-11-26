"""Read-only evaluation of original outage, revocation and restoration receipts."""

from math import ceil, log


def outages():
    cases=(
        ("authorized_cold_start_local_scope",True,True,True,True,3,False,True,True),
        ("origin_revocation_not_yet_received",True,True,True,True,4,True,True,True),
        ("stale_unverifiable_scope_stays_dormant",True,True,True,True,2,True,True,True),
        ("late_local_deny_reaches_actuator",True,True,True,True,7,True,True,True),
        ("empty_permanent_profile_on_restart",True,False,False,True,3,False,True,True),
        ("revocation_forgotten_across_restart",True,True,True,False,2,True,True,True),
        ("restored_wan_but_action_precedes_consent",True,True,True,True,3,True,False,True),
        ("administrator_reads_offline_retained_state",True,True,True,True,3,False,True,False),
        ("whole_fixture_depends_on_wan",False,True,True,True,3,False,True,True),
    )
    for case,independent,boot,proved,persists,delay,origin_seen,rechecked,private in cases:
        original_grant_s=60
        expiry_s=original_grant_s+900
        lcl_received_s=240
        origin_sent_s=180 if origin_seen else ""
        new_local_holder_s=43200
        restored_s=86400
        max_old_access=max(0,expiry_s-origin_sent_s) if origin_seen else ""
        allowed_after_cold_boot=independent and boot and proved
        stopped_in_time=delay<=5
        # The later local act requires a fresh verified choice from the original holder.
        late_original_support=allowed_after_cold_boot and persists and private
        passed=late_original_support and stopped_in_time and rechecked
        yield {"case":case,"continuous_original_wan_loss_s":restored_s,"independent_wan_loss_witnessed":independent,
               "cold_reboot_during_interrupt":boot,"verified_authorized_local_fit_and_thermal_after_restart":allowed_after_cold_boot,
               "prior_scope_expires_s_since_outage":expiry_s,"origin_only_revocation_issued_s":origin_sent_s,
               "worst_case_preexisting_scope_exposure_s_without_local_delivery":max_old_access,
               "separate_local_revocation_first_receipt_s":lcl_received_s,"actual_local_denial_s_after_receipt":delay,
               "actual_original_revocation_durable_across_restart":persists,"original_stale_grant_denies_after_expiry":persists,
               "fresh_locally_allowed_holder_request_at_s":new_local_holder_s,"actual_later_authorized_support_still_available":late_original_support,
               "confirmed_consent_on_reconnection_comes_before_any_resume":rechecked,
               "independently_held_private_state_remains_protected":private,"ordinary_passive_manual_fallback_remains_available":True,
               "qualified_offline_scope":passed}


def missed_observation_bounds():
    for max_rate in (.01,.005,.001,.0001):
        independent=ceil(log(.05)/log(1-max_rate))
        for assumed_design_effect in (1.,1.8,3.1):
            yield {"target_one_sided_95_upper_after_zero_errors":max_rate,
                   "original_effective_independent_zero_event_trials":independent,
                   "illustrative_design_effect_for_correlation":assumed_design_effect,
                   "approximate_needed_original_draws_if_given_design_effect":ceil(independent*assumed_design_effect)}


def setup_time():
    for per_day in (1.2,3,6):
        for manual_s in (20,60,120):
            for recall_s in (7,15,30):
                gain=(manual_s-recall_s)*per_day*220/3600
                yield {"used_days_per_year":220,"number_of_daily_presets_changed":per_day,
                       "manual_elapsed_s_per_use":manual_s,"scoped_auto_elapsed_s_per_use":recall_s,
                       "annual_elapsed_time_difference_hours":round(gain,6),
                       "year_one_hours_saved_after_one_two_minute_training":round(gain-2/60,6)}


def fixtures():
    return {"offline_original_scopes":list(outages()),"zero_observed_error_sample_plan":list(missed_observation_bounds()),
            "comparison_ownership_time":list(setup_time())}
