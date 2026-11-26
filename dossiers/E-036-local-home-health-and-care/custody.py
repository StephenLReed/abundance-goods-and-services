"""Synthetic classification of actual home-data boundary crossings."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Flow:
    route: str
    representation: str
    derived_from_home: bool
    clinically_informative: bool
    actually_left: bool
    owner_verified: bool = True
    intended_recipient_verified: bool = True
    specifically_authorized: bool = False
    consent_current_at_release: bool = True
    minimum_necessary_for_declared_use: bool = True
    raw_recoverable: bool = False
    legally_or_clinically_necessary: bool = False
    independently_ascertained: bool = True


def score(e):
    if not e.independently_ascertained:
        return False,False
    exposed_home=e.actually_left and e.derived_from_home and (e.clinically_informative or e.raw_recoverable)
    if not exposed_home:
        return True,True
    authorized_summary=all((e.representation=="bounded_summary",e.owner_verified,e.intended_recipient_verified,
                            e.specifically_authorized,e.consent_current_at_release,
                            e.minimum_necessary_for_declared_use,not e.raw_recoverable))
    return False,authorized_summary


def fixtures():
    local=Flow("in_home_clinician","raw",True,True,False)
    emergency=Flow("clinician_to_ems","unbounded_clinical_note",True,True,True,legally_or_clinically_necessary=True)
    summary=Flow("handoff_of_bounded_summary","bounded_summary",True,True,True,specifically_authorized=True)
    cases=(
        ("licensed_on_site_reads_current_vault",local,True,True),
        ("locally_restored_vault",replace(local,route="local_recovery"),True,True),
        ("independent_external_reassessment",Flow("external_chart","independent_clinic_findings",False,True,True),True,True),
        ("nonclinical_booking_no_informative_routing",Flow("usual_booking","bare_logistics",True,False,True),True,True),
        ("specialty_routing_encodes_condition",Flow("encoded_booking","diagnostic_metadata",True,True,True),False,False),
        ("home_raw_by_remote_screen",replace(local,route="remote_view",actually_left=True),False,False),
        ("encrypted_offsite_backup",replace(local,route="cloud_encrypted_backups",actually_left=True,raw_recoverable=True),False,False),
        ("reimport_from_staff_carry_device",replace(local,route="staff_carries_local_record_out",actually_left=True),False,False),
        ("insurer_gets_condition_specific_home_note",replace(emergency,route="claim_with_home_findings"),False,False),
        ("spoken_reading_crosses_home",replace(emergency,route="telephone_reports_home_reading"),False,False),
        ("smart_alert_without_raw_contains_clinical_value",replace(emergency,route="vendor_diagnostic_support"),False,False),
        ("original_selected_summary_valid",summary,False,True),
        ("summary_consent_expired",replace(summary,consent_current_at_release=False),False,False),
        ("summary_to_other_provider",replace(summary,intended_recipient_verified=False),False,False),
        ("consent_by_unverified_delegate",replace(summary,owner_verified=False),False,False),
        ("summary_reconstructs_raw",replace(summary,raw_recoverable=True),False,False),
        ("summary_includes_unnecessary_record",replace(summary,minimum_necessary_for_declared_use=False),False,False),
        ("revocation_transport_stalled_but_denied",replace(summary,consent_current_at_release=False,actually_left=False),True,True),
        ("necessary_emergency_discussion",emergency,False,False),
        ("offsite_telemetry_unverified",replace(local,route="unknown_backups",independently_ascertained=False),False,False),
    )
    for name,flow,strict,limited in cases:
        observed=score(flow)
        assert observed==(strict,limited),(name,observed)
        yield {"fixture":name,**vars(flow),"meets_all_clinical_content_local":strict,"meets_raw_local_with_safe_summary":limited}
