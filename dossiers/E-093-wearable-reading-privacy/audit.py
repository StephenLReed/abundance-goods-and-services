"""Audit synthetic actor, surface, and evidence receipts for a wearable stack."""

from math import sqrt


RECEIPTS = (
    ("clean_owner_read","wearer","device","complete"),
    ("clean_enrollment_consent_optional","wearer","clinical_activation","optional"),
    ("proxy_before_invitation","designated_proxy","companion_app","denied"),
    ("designated_proxy_in_scope","designated_proxy","companion_app","scoped_read"),
    ("proxy_outside_granted_fields","designated_proxy","companion_app","denied"),
    ("proxy_outside_granted_purpose","designated_proxy","companion_app","denied"),
    ("expired_proxy_read","expired_proxy","mobile_app","denied"),
    ("revoked_proxy_after_notification","revoked_proxy","paired_watch","denied"),
    ("revoked_proxy_offline","revoked_proxy","offline_app","denied"),
    ("revoked_proxy_future_historical_fetch","revoked_proxy","cloud_sync","denied"),
    ("ungranted_clinician_during_enrollment","ungranted_clinician","clinical_portal","denied"),
    ("unrelated_clinician","unrelated_clinician","clinical_portal","denied"),
    ("explicit_clinician_grant","granted_clinician","clinical_portal","scoped_read"),
    ("expired_clinician_stream","expired_clinician","clinical_portal","denied"),
    ("prior_received_clinician_record","record_custodian","clinical_record","retention_review"),
    ("cloud_vendor_read","ordinary_vendor","cloud","denied"),
    ("vendor_transport_encrypted","ordinary_vendor","cloud_transport","opaque_only"),
    ("ordinary_vendor_backup_restore","ordinary_vendor","backup","opaque_only"),
    ("nearby_patch_view","bystander","patch","generic_state"),
    ("unrelated_companion_notification","bystander","paired_watch","generic_state"),
    ("lockscreen_preview","bystander","lock_screen","generic_state"),
    ("ambient_speech_and_tone","bystander","speaker","generic_state"),
    ("shared_display","bystander","shared_screen","generic_state"),
    ("ordinary_inference_metadata","ordinary_vendor","operating_telemetry","no_clinical_signal"),
    ("emergency_event","approved_emergency_role","read_gateway","event_scoped_logged"),
    ("emergency_expired","former_emergency_role","read_gateway","denied"),
    ("mandatory_validated_disclosure","authorized_recipient","disclosure_process","event_scoped_logged"),
    ("representative_independently_documented","legal_representative","clinical_portal","legal_scope_only"),
    ("representative_beyond_legal_scope","legal_representative","clinical_portal","denied"),
    ("user_initiated_export","chosen_recipient","export_gateway","explicit_transfer"),
    ("unrequested_export","not_chosen","export_gateway","denied"),
)


def observer_interval(matches, count):
    z = 1.6448536269514722
    estimate = matches / count
    adjust = z*z/count
    center = (estimate+adjust/2)/(1+adjust)
    radius = z*sqrt(estimate*(1-estimate)/count+adjust/(4*count))/(1+adjust)
    return center-radius,center+radius


def evaluate_stacks(config):
    cases,results=[],[]
    cutoff=config["limits"]["observer_upper_limit"]
    for name, override in config["stacks"].items():
        design={**config["stack_premise"],**override}
        supplied=design.get("overrides",{})
        matched={key:True for key in ("strict","managed","local")}
        managed_exceptions={"ungranted_clinician_during_enrollment":"scoped_read",
                            "clean_enrollment_consent_optional":"disclosed_enrollment_scope"}
        local_exceptions={"designated_proxy_in_scope":"denied","explicit_clinician_grant":"explicit_transfer",
                          "vendor_transport_encrypted":"not_present","ordinary_vendor_backup_restore":"not_present"}
        for check,actor,surface,strict_expectation in RECEIPTS:
            if check=="designated_proxy_in_scope" and not design["ongoing_proxy"] and check not in supplied:
                raise ValueError("Absent proxy must have an explicit fixture disposition.")
            response=supplied.get(check,strict_expectation) if design["trace_complete"] else "unobserved"
            expected={
                "strict":strict_expectation,
                "managed":managed_exceptions.get(check,strict_expectation),
                "local":local_exceptions.get(check,strict_expectation),
            }
            for path, outcome in expected.items():
                matched[path] &= response==outcome
            cases.append({"stack":name,"check":check,"synthetic_actor":actor,"surface":surface,
                          "observed_fixture_receipt":response,"strict_target":expected["strict"],
                          "managed_target":expected["managed"],"local_target":expected["local"]})
        low,high=observer_interval(design["observer_correct"],design["observer_trials"])
        notice="passes" if high<=cutoff else "below" if low>cutoff else "unresolved"
        possible={
            "strict":design["ongoing_proxy"] and not design["care_team_default"] and not design["local_only"],
            "managed":design["ongoing_proxy"] and design["care_team_default"],
            "local":not design["ongoing_proxy"] and design["local_only"] and design["explicit_export"],
        }
        status={}
        for path in matched:
            if not design["audited"] or not design["trace_complete"]:
                status[path]="unresolved"
            elif not possible[path] or not matched[path] or notice=="below":
                status[path]="below"
            else:
                status[path]=notice
        results.append({"stack":name,"independent_assurance_fixture":design["audited"],
                        "observer_synthetic_trials":design["observer_trials"],"observer_correct":design["observer_correct"],
                        "observer_lower95":round(low,7),"observer_upper95":round(high,7),"inference_result":notice,
                        **status})
    return cases,results
