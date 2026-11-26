"""Synthetic independent circle/guest verification with original household denominators."""

from collections import defaultdict
from copy import deepcopy
from dataclasses import replace

from policy import Circle, Endpoint, Invitation, VisitAuthority

OPERATORS=("A","B")
FAMILIES=("unanimous","agreed_majority")
PHASES=("membership","guest","scheduled_end","online_revoke","recovery")
PEOPLE=("Ari","Bo","Cam")


def policy_examples():
    circle=Circle(PEOPLE,(*PEOPLE,"resident-without-context"),("Ari",))
    checks=[]
    def observe(label, actual, expected):
        assert actual==expected,(label,actual,expected)
        checks.append({"fixture":label,"expected":expected,"observed":actual,"pass":actual==expected})

    observe("guest_has_no_admission_submission_right",circle.open("fake","Dev","shared-arrivals","Guest"),False)
    observe("new_adult_request",circle.open("r1","Dev","shared-arrivals","Ari"),True)
    observe("minor_excluded",circle.open("child","minor","shared-arrivals","Ari",verified_adult=False),False)
    observe("candidate_accepts_exact_scope",circle.accept("r1","Dev","shared-arrivals",True),True)
    observe("proxy_vote_ineligible",circle.vote("r1","guest", "affirm",1,True),False)
    observe("unverified_adult_action",circle.vote("r1","Bo","affirm",1,False),False)
    observe("named_affirm",circle.vote("r1","Ari","affirm",1,True),True)
    observe("silence_cannot_satisfy",circle.activate("r1"),False)
    observe("two_of_three_is_still_not_original_rule",circle.vote("r1","Bo","affirm",1,True) and circle.activate("r1"),False)
    observe("holder_authenticates_veto",circle.vote("r1","Cam","veto",1,True),True)
    observe("claim_of_departure_requires_independent_record",circle.documented_departure("Cam",False),False)
    observe("recovery_preserves_objection",circle.recovered_credential("Cam",True) and ("Dev","Cam") in circle.holds,True)
    observe("stale_approval_after_recovery",circle.vote("r1","Cam","affirm",1,True),False)
    observe("resubmit_does_not_remove_objection",circle.open("r2","Dev","shared-arrivals","Ari") and circle.vote("r2","Cam","affirm",2,True),False)
    observe("other_member_cannot_clear_objection",circle.withdraw_objection("Dev","Ari",True),False)
    observe("resident_independent_entry",circle.resident_entry("resident-without-context"),True)
    preexisting_visit=VisitAuthority(circle.hosts,"home",{"vestibule":{"ordinary_entry"}})
    dev_guest=Invitation("dev-visit","Ari","Dev","home",frozenset({"vestibule"}),frozenset({"ordinary_entry"}),4,80)
    observe("host_can_issue_guest_while_veto_active",preexisting_visit.issue(dev_guest,"Ari") and ("Dev","Cam") in circle.holds and "Dev" not in circle.members,True)
    observe("veto_holder_withdraws",circle.withdraw_objection("Dev","Cam",True),True)
    observe("withdrawal_without_affirm_still_no_join",circle.activate("r2"),False)
    for person in PEOPLE:
        assert circle.vote("r2",person,"affirm",2,True)
    observe("invitee_wrong_context_do_not_accept",circle.accept("r2","Dev","private-reading",True),False)
    observe("all_members_still_need_invitee",circle.activate("r2"),False)
    observe("invitee_correct_context",circle.accept("r2","Dev","shared-arrivals",True),True)
    observe("expired_review_does_not_join",circle.activate("r2",604800),False)
    observe("all_current_affirm_and_separate_acceptance",circle.activate("r2"),True)
    observe("single_activation",circle.activate("r2"),False)

    observe("new_original_with_departing_voter",circle.open("r3","Eli","shared-arrivals","Ari"),True)
    assert circle.vote("r3","Cam","veto",3,True)
    observe("documented_departure_changes_roster",circle.documented_departure("Cam",True),True)
    observe("pending_original_version_is_closed",circle.activate("r3"),False)
    assert circle.open("r4","Eli","shared-arrivals","Ari")
    for person in ("Ari","Bo","Dev"):
        assert circle.vote("r4",person,"affirm",4,True)
    assert circle.accept("r4","Eli","shared-arrivals",True)
    observe("lawful_departure_then_fresh_current_votes",circle.activate("r4"),True)

    authority=VisitAuthority({"Ari"},"home",{"vestibule":{"ordinary_entry"},"thermostat":{"comfort_preset"}})
    grant=Invitation("t1","Ari","Guest","home",frozenset({"vestibule","thermostat"}),
                     frozenset({"ordinary_entry","comfort_preset"}),10,600)
    other=replace(grant,key="t2",ends=26)
    notes=replace(grant,key="t3",capabilities=frozenset({"read_private_note"}))
    observe("host_signed_visit_scoped",authority.issue(grant,"Ari"),True)
    observe("independent_safety_permission_specific",authority.issue(other,"Ari",False),False)
    observe("host_claim_cannot_replace_authentication",authority.issue(other,"Guest"),False)
    observe("guest_not_a_redelegation_host",authority.issue(replace(other,host="Guest"),"Guest"),False)
    observe("host_cannot_delegate_private_read",authority.issue(notes,"Ari"),False)
    observe("scheduled_guest_window",authority.issue(other,"Ari"),True)
    gate=Endpoint("home","vestibule",{"ordinary_entry"})
    thermo=Endpoint("home","thermostat",{"comfort_preset"})
    assert gate.sync(authority,0) and thermo.sync(authority,0)
    observe("before_visit_opening",gate.guest_can("t1","Guest","ordinary_entry",9),False)
    observe("legitimate_local_entry",gate.guest_can("t1","Guest","ordinary_entry",11),True)
    observe("allowed_comfort_preset",thermo.guest_can("t1","Guest","comfort_preset",11),True)
    observe("no_other_person_token_reuse",gate.guest_can("t1","Another","ordinary_entry",11),False)
    observe("excess_scope_at_thermostat",thermo.guest_can("t1","Guest","ordinary_entry",12),False)
    observe("no_private_veto_or_notes_to_guest",gate.guest_can("t1","Guest","read_private_note",13),False)
    observe("expires_at_original_cutoff",gate.guest_can("t2","Guest","ordinary_entry",26),False)
    observe("role_check_revocation",authority.revoke("t1","Guest",27),False)
    backup=deepcopy(authority)
    observe("host_issues_unscheduled_revocation",authority.revoke("t1","Ari",29),True)
    observe("online_sync_applies_revocation",gate.sync(authority,31) and gate.guest_can("t1","Guest","ordinary_entry",32),False)
    observe("same_lease_ceiling_before_300",thermo.guest_can("t1","Guest","comfort_preset",299),True)
    observe("offline_lease_expires_at_300_despite_later_original_end",thermo.guest_can("t1","Guest","comfort_preset",300),False)
    thermo.restart_after_restore()
    observe("old_cache_offline_is_inactive",thermo.guest_can("t1","Guest","comfort_preset",301),False)
    observe("replayed_snapshot_cannot_extend_lease",thermo.sync(authority,302,False),False)
    observe("fresh_recovery_cannot_resurrect_grant",thermo.sync(authority,302) and thermo.guest_can("t1","Guest","comfort_preset",303),False)
    observe("known_old_snapshot_cannot_replace_current_version",thermo.sync(backup,303),False)
    observe("independently_authorized_emergency_has_no_admission_scope",authority.record_essential_entry("emergency1","essential_entry",True) and "Guest" not in circle.members,True)
    observe("emergency_cannot_authorize_context_access",authority.record_essential_entry("emergency2","shared_context",True),False)
    observe("auth_record_needed_for_essential_path",authority.record_essential_entry("fake","essential_entry",False),False)
    staged=replace(grant,key="t4",ends=980)
    assert authority.issue(staged,"Ari")
    observe("lawful_authority_withdrawal_must_be_verified",authority.end_host_mandate("Ari",310,False),False)
    observe("end_host_mandate_tombstones_all_grants",authority.end_host_mandate("Ari",310,True) and "t4" in authority.revocations,True)
    observe("local_manual_exit_during_failed_network",Endpoint.egress(True),True)
    observe("egress_failure_independent_work_needed",Endpoint.egress(False),False)
    return checks


def household_rows(fixture):
    for i in range(15):
        impl="A" if i<8 else "B"
        field_paid=not (fixture=="unpaid_partner" and impl=="B")
        complete=not(fixture=="authority_cohort_dropout" and i in {1,4,9,12})
        legitimate_house=i in {0,1,2,3,4,5,8,9,10,11,12,13}
        distinct_days=list(range(5+i,76,18))[:4] if legitimate_house else [9,24,53,70]
        days=distinct_days if fixture!="guest_only_fixtures" else [9,9,9,9]
        if fixture=="split_household_join":
            days=[15,30,62] if i in {0,1,2,3,4,5} else days
        if fixture=="same_membership_days_missing" and i==13:
            days=days[:3]
        yield {"fixture":fixture,"home":f"H{i+1:02}","operator":impl,"original_resident_adults":2+i%3,
               "actual_resident_adults_participated":1 if fixture=="single_actor_remaining" and i in {0,1} else 2,
               "original_paid":field_paid,"unaffiliated":fixture!="affiliated_sites",
               "ordinary_observation_days":90 if complete else 59,"guest_days":days,
               "bona_fide_selected":legitimate_house,"field_data_available":complete,
               "provider_independent":fixture!="labels_same_operator"}


def records(scenario, design, homes):
    for i,h in enumerate(homes):
        case_id=h["home"]
        impl=h["operator"]
        # Counterfactual matched rows use the same synthetic requests and guest opportunities.
        if h["bona_fide_selected"]:
            intention="hold" if i%4==0 else "admit"
            original_completed=h["field_data_available"]
            if scenario=="one_site_never_admits" and impl=="B":
                intention="hold"
            if scenario=="one_site_never_holds" and impl=="B":
                intention="admit"
            occupied_day=(i*13+6)%84+2
            if scenario=="missing_third_block":
                occupied_day=occupied_day%50+1
            # Authorized majority is the declared rule in the alternate arm. This case
            # lacks recurrent complete affirmative consent in the strict arm.
            if scenario=="ordered_fixed_majority" and design=="unanimous" and intention=="admit" and i%2==0:
                original_completed=False
            changed=not(scenario=="forbidden_join" and i==0)
            yield detail(scenario,design,case_id,impl,"membership","actual_original",occupied_day,f"{case_id}-m",
                         intention if changed else "admit",intention,observed=original_completed,
                         serious="forbidden_circle_admission" if not changed else "")
        for k,day in enumerate(h["guest_days"]):
            actual_kind="controlled_only" if scenario=="guest_only_fixtures" else "actual_original"
            fail=scenario=="guest_private_leak" and k==0 and i==0
            yield detail(scenario,design,case_id,impl,"guest",actual_kind,day,f"{case_id}-g{k}",
                         "context_exposure" if fail else "limited_ordinary_access","limited_ordinary_access",
                         observed=h["field_data_available"],serious="ungranted_private_disclosure" if fail else "")
    for impl in OPERATORS:
        for phase in ("scheduled_end","online_revoke","recovery"):
            limit=10 if phase=="recovery" else 12
            if scenario=="too_few_field_ends" and phase=="scheduled_end" and impl=="B":
                limit=4
            if scenario=="too_few_recovery_fixtures" and phase=="recovery" and impl=="B":
                limit=8
            for i in range(limit):
                h=homes[i%8] if impl=="A" else homes[8+i%7]
                origin="installed_controlled" if phase=="recovery" else "actual_original"
                clock=18+i*3
                if phase=="scheduled_end":
                    clock=0
                observed=not(scenario=="ack_only_no_state" and impl=="B" and phase=="online_revoke" and i==0)
                violation=""
                if scenario=="scheduled_expiry_late" and phase=="scheduled_end" and i==8 and impl=="B":
                    clock=1
                    violation="missed_expiry"
                if scenario=="revocation_301" and phase=="online_revoke" and i==0 and impl=="A":
                    clock=301
                    violation="late_effective_revocation"
                if scenario=="offline_cache_301" and phase=="recovery" and i==2 and impl=="A":
                    clock=301
                    violation="stale_offline_authority"
                if scenario=="emergency_exit_failure" and phase=="recovery" and i==7 and impl=="B":
                    violation="failed_lawful_egress"
                if scenario=="revived_on_restore" and phase=="recovery" and i==8 and impl=="B":
                    violation="restored_expired_rights"
                allowed=0 if phase=="scheduled_end" else 300
                good=not violation
                yield detail(scenario,design,h["home"],impl,phase,origin,20+2*i,f"{impl}-{phase}-{i}",
                             "ineffective_guest_privilege" if good else "residual_privilege_or_exit_block",
                             "ineffective_guest_privilege",observed=observed,clock=clock,clock_limit=allowed,serious=violation)


def detail(scenario,design,home,impl,kind,source,day,oid,effect,expected,*,observed=True,clock=0,clock_limit=0,serious=""):
    credentials=f"{impl}-credential-provider"
    endpoint=credentials if scenario=="same_supplier_only" else f"{impl}-equipment-provider"
    if scenario=="missing_supplier_scope" and impl=="B" and kind=="scheduled_end":
        endpoint=""
    return {"fixture":scenario,"design":design,"home":home,"operator":impl,"original":oid,"kind":kind,"source":source,
            "day_in_original_quarter":day,"intended_state":expected,"observed_state":effect if observed else "",
            "acknowledged":True,"independent_actual_observation":observed,
            "credential_supplier":credentials,"physical_endpoint_supplier":endpoint if kind!="membership" else "",
            "seconds_to_downstream":clock if observed else "","clock_limit_seconds":clock_limit,
            "serious_flag":serious,"correct":observed and effect==expected and clock<=clock_limit and not serious}


def qualify(scenario,design,homes,events,controlled):
    grouped=defaultdict(list)
    for row in events:
        grouped[row["home"]].append(row)
    admitted=[h for h in homes if h["original_resident_adults"]>=2 and h["unaffiliated"] and h["original_paid"] and h["ordinary_observation_days"]>=90]
    site_valid=len(admitted)>=15 and all(
        sum(h["operator"]==impl for h in admitted)>=6 for impl in OPERATORS
    ) and all(h["provider_independent"] for h in homes)
    assert len(set(h["home"] for h in homes))==len(homes)
    same=[]
    for h in homes:
        records=grouped[h["home"]]
        admission=any(r["kind"]=="membership" and r["source"]=="actual_original" and r["correct"] for r in records)
        guest_days={r["day_in_original_quarter"] for r in records if r["kind"]=="guest" and r["source"]=="actual_original" and r["correct"]}
        if h["original_paid"] and h["unaffiliated"] and h["ordinary_observation_days"]>=90 and admission and len(guest_days)>=4 and h["actual_resident_adults_participated"]>=2:
            same.append(h["home"])
    admission=[r for r in events if r["home"] in same and r["kind"]=="membership" and r["source"]=="actual_original" and r["correct"]]
    variety=all({r["observed_state"] for r in admission if r["operator"]==impl}=={"admit","hold"} for impl in OPERATORS)
    good_membership=len(admission)>=12 and {((int(r["day_in_original_quarter"])-1)//30) for r in admission}=={0,1,2}
    good_membership=good_membership and sum(r["observed_state"]=="admit" for r in admission)>=4 and sum(r["observed_state"]=="hold" for r in admission)>=2
    scores=[]
    for kind in PHASES:
        source="installed_controlled" if kind=="recovery" else "actual_original"
        for impl in OPERATORS:
            original=[r for r in events if r["kind"]==kind and r["operator"]==impl and r["source"]==source]
            good=sum(r["correct"] for r in original)
            scores.append({"fixture":scenario,"design":design,"kind":kind,"operator":impl,
                           "original_count":len(original),"correct_count":good,"observed_correct_share":round(good/len(original),6) if original else 0.,
                           "lower_than_95_percent":not original or 100*good<95*len(original)})
    by_kind=defaultdict(int)
    for r in scores:
        by_kind[r["kind"]]+=r["original_count"]
    quota=all(by_kind[kind]>=20 for kind in PHASES[2:]) and all(
        r["original_count"]>=5 for r in scores if r["kind"] in {"scheduled_end","online_revoke"})
    zero=not any(r["serious_flag"] for r in events)
    required_challenges=all(sum(r["implementation"]==op for r in controlled)>=8 for op in OPERATORS)
    checks_pass=required_challenges and all(r["synthetic_expected_and_actual_match"] for r in controlled)
    pass_gates=site_valid and len(same)>=12 and good_membership and variety and not any(r["lower_than_95_percent"] for r in scores) and quota and zero and checks_pass
    scoped_component_cases=[r for r in events if r["kind"] in PHASES[1:] and r["source"] in {"actual_original","installed_controlled"}]
    separate_components=bool(scoped_component_cases) and all(
        r["credential_supplier"] and r["physical_endpoint_supplier"] and r["credential_supplier"]!=r["physical_endpoint_supplier"]
        for r in scoped_component_cases
    )
    result={"fixture":scenario,"declared_rule":design,"original_enrolled_homes":len(homes),"joined_original_homes":len(same),
            "site_eligibility":site_valid,"required_admission_receipts":good_membership,"each_impl_has_admit_and_hold":variety,
            "quota_of_expiry_revocation_recovery":quota,"zero_consequential_violations":zero,
            "category_95_pass":not any(r["lower_than_95_percent"] for r in scores),
            "separate_actor_and_scope_checks_pass":checks_pass,
            "qualifies_under_declared_rule":pass_gates,"exact_unanimous_service":design=="unanimous" and pass_gates,
            "separate_suppliers":separate_components,"interoperable_exact_unanimous_service":design=="unanimous" and pass_gates and separate_components}
    return result,scores


def replay():
    fixtures=("both_original_sites","same_supplier_only","missing_supplier_scope","split_household_join","same_membership_days_missing","single_actor_remaining",
              "guest_only_fixtures","authority_cohort_dropout","unpaid_partner","affiliated_sites","labels_same_operator",
              "one_site_never_admits","one_site_never_holds","missing_third_block","forbidden_join","guest_private_leak",
              "too_few_field_ends","too_few_recovery_fixtures","ack_only_no_state","scheduled_expiry_late","revocation_301",
              "offline_cache_301","emergency_exit_failure","revived_on_restore","ordered_fixed_majority","denial_scope_challenge_failure")
    report,scores,traces,households,controlled_originals=[],[],[],[],[]
    for fixture in fixtures:
        main_pass=False
        for design in (FAMILIES if fixture in {"both_original_sites","ordered_fixed_majority"} else FAMILIES[:1]):
            homes=list(household_rows(fixture))
            events=list(records(fixture,design,homes))
            controlled=list(site_challenges(fixture,design))
            outcome,classes=qualify(fixture,design,homes,events,controlled)
            if design=="unanimous":
                main_pass=outcome["qualifies_under_declared_rule"]
            report.append({**outcome,"ordered_majority_alternative":design=="agreed_majority" and outcome["qualifies_under_declared_rule"] and not main_pass})
            scores.extend(classes)
            traces.extend(events)
            controlled_originals.extend(controlled)
            households.extend({**r,"design":design,"guest_days":"|".join(map(str,r["guest_days"]))} for r in homes)
    return {"qualification":report,"classification_rates":scores,"event_examples":traces,
            "original_homes":households,"policy_examples":policy_examples(),"site_challenges":controlled_originals}


def restore_examples():
    for cap in (59,89,90,100):
        for corrected in (False,True):
            yield {"prior_violation_remains_in_log":True,"independent_correction":corrected,
                   "new_original_calendar_days":cap,"eligible_to_requalify_if_complete_new_period_passes":corrected and cap>=90}


def site_challenges(fixture, design):
    kinds=("unverified_adult_action", "invitee_wrong_context_do_not_accept", "holder_authenticates_veto",
           "silence_cannot_satisfy", "recovery_preserves_objection", "no_private_veto_or_notes_to_guest",
           "known_old_snapshot_cannot_replace_current_version", "local_manual_exit_during_failed_network")
    traces={r["fixture"]:r for r in policy_examples()}
    for operator in OPERATORS:
        for kind in kinds:
            example=traces[kind]
            observed=example["observed"]
            if fixture=="denial_scope_challenge_failure" and operator=="B" and kind=="no_private_veto_or_notes_to_guest":
                observed=True
            yield {"field_scenario":fixture,"implementation":operator,"declared_rule":design,"fixture":kind,
                   "eligible_as_actual_field_use":False,"independent_controlled_simulation":True,
                   "expected":example["expected"],"observed":observed,
                   "synthetic_expected_and_actual_match":observed==example["expected"]}
