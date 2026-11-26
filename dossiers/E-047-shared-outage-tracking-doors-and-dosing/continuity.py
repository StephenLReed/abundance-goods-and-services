"""Matched readiness and restart records for generic, nonclinical equipment trials."""

from random import Random


def matched_protections():
    # Alternative policies take the original 120 opportunities per domain in a fixed fictional region.
    options = {
        "dependent_services_scene":(.53,.48,.99,.91,.80,.36),
        "locally_authorized_edges_and_staffed_care":(.82,.85,.982,.99,.91,.10),
        "unequal_remote_links_and_operations":(.78,.74,.961,.97,.88,.22),
        "staff_only_and_preagreed_meeting":(.57,0.,.975,.969,.83,.36),
        "local_design_staff_capacity_shortfall":(.74,.86,.982,.927,.91,.09),
        "communications_restored_but_shared_power_unavailable":(.54,.51,.972,.938,.92,.14),
    }
    rows=[]
    # Pair ranks across the alternatives. These are speculative operating hypotheses.
    rng=Random(26619)
    base=[[rng.random() for _ in range(6)] for _ in range(120)]
    for name,(loc,automat,safe,care,alert,dependent) in options.items():
        received_location=sum(r[0]<loc for r in base)
        doors_affected=[r for r in base if r[1]>=automat]
        doors_safely_local=sum(r[2]<safe for r in doors_affected)
        timely_dose=sum(r[3]<care for r in base)
        timely_alert=sum(r[4]<alert for r in base)
        requests_requiring_staff=sum(r[5]<dependent for r in base)
        rows.append({"alternative":name,"original_opportunities_per_service":len(base),
                     "timely_verified_location_or_confirmation":received_location,
                     "automatic_crossings_affected":len(doors_affected),"verified_safe_local_access_and_egress":doors_safely_local,
                     "actual_clinically_accepted_continuity":timely_dose,"timely_clinician_requested_alerts":timely_alert,
                     "location_cases_needing_staff_time":requests_requiring_staff,
                     "modeled_prep_trial_staff_minutes":requests_requiring_staff*8+(len(base)-timely_dose)*14+(len(doors_affected)-doors_safely_local)*11,
                     "goals_of_matched_essential_continuity_met":received_location>=60 and 20*doors_safely_local>=19*len(doors_affected) and timely_dose>114})
    return rows


def restoration():
    for case, time_good, rights_current, local_history_agrees, clinical_human_review, site_inspection, duplicate, expected in (
        ("normal_authorization_before_supervised_restart",True,True,True,True,True,False,True),
        ("past_missed_medication_initial_state_unknown",True,True,False,False,True,False,False),
        ("delayed_location_request_outside_current_scope",True,False,True,True,True,False,False),
        ("earlier_action_already_observed",True,True,True,True,True,True,False),
        ("local_clock_has_not_reconciled",False,True,True,True,True,False,False),
        ("operator_permission_changed",True,True,True,False,True,False,False),
        ("access_route_under_independent_inspection",True,True,True,True,False,False,False),
    ):
        resume_new_service_opportunity=all((time_good,rights_current,local_history_agrees,clinical_human_review,site_inspection,not duplicate))
        assert resume_new_service_opportunity==expected
        yield {"fixture":case,"time_reconciled":time_good,"current_scope_confirmed":rights_current,
               "local_actuation_records_reconciled":local_history_agrees,"clinician_review_completed_when_needed":clinical_human_review,
               "authorized_site_inspection_passed":site_inspection,"duplicate_outcome_record":duplicate,
               "may_begin_new_separately_authorized_normal_service":resume_new_service_opportunity,
               "queued_actions_replayed_automatically":False}
