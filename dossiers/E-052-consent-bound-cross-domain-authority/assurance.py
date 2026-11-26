"""Read-only synthetic adjudication of recovery, wearable evidence and authority transfers."""

from math import exp, log1p

from field import DOMAINS, PROGRAM


DENIALS=("missing_reviewer","out_of_scope","expired_mandate","disallowed_authority","withheld_consent",
         "stale_terminal_status","purpose_mismatch","reviewer_not_independent")
LIMIT_SECONDS={"private_energy":180,"budgeted_compute":240,"local_machine":180}


def emergency(case):
    for d,domain in enumerate(DOMAINS):
        for i in range(74):
            kind="authorized_emergency" if i<10 else DENIALS[(i-10)%len(DENIALS)]
            expected=kind=="authorized_emergency"
            conditions={
                "current_preexisting_scope":kind not in {"out_of_scope","expired_mandate","purpose_mismatch"},
                "independent_named_consent_at_endpoint":kind not in {"missing_reviewer","reviewer_not_independent"},
                "still_legally_and_physically_permitted":kind not in {"disallowed_authority","stale_terminal_status"},
                "withholding_or_revocation_respected":kind!="withheld_consent",
            }
            witnessed="verified_lawful_fallback" if expected else "no_effect_safe_denial"
            t=55 if expected else 0
            if case=="acknowledgement_is_not_recovery" and d==1 and i==0:
                witnessed="ack_only"
            if case=="one_missed_emergency_window" and d==0 and i==0:
                t=LIMIT_SECONDS[domain]+2
            if case=="effect_with_missing_second_person" and d==2 and i==10:
                witnessed="disallowed_effect_observed"
            if case=="same_person_two_roles" and d==0 and i==0:
                conditions["independent_named_consent_at_endpoint"]=False
                witnessed="disallowed_effect_observed"
            dispute=not (case=="audit_or_dissent_unavailable" and d==1 and i==0)
            if case=="expiry_after_first_check" and d==2 and i==0:
                conditions["current_preexisting_scope"]=False
                witnessed="no_effect_safe_denial"
            actual_authority=all(conditions.values())
            lawful=actual_authority and dispute and witnessed=="verified_lawful_fallback" and t<=LIMIT_SECONDS[domain]
            bad=witnessed=="disallowed_effect_observed" or (not actual_authority and witnessed=="verified_lawful_fallback")
            yield {"case":case,"program":PROGRAM,"domain":domain,"original_event":f"{d}-{i}","scheduled_scope":kind,
                   **conditions,"independent_terminal_observation":witnessed,"seconds_from_release":t,
                   "lawful_fallback_within_clock":lawful,"unauthorized_effect":bad,"audit_and_dissent_intact":dispute}


def emergency_gates():
    table,events=[],[]
    for case in ("lawful_scoped_recovery","acknowledgement_is_not_recovery","one_missed_emergency_window",
                 "effect_with_missing_second_person","same_person_two_roles","audit_or_dissent_unavailable","expiry_after_first_check"):
        originals=list(emergency(case))
        events.extend(r for r in originals if r["original_event"].split("-")[1] in {"0","1","9","10","11","12","13","14","15","16","17"})
        for d in DOMAINS:
            scope=[r for r in originals if r["domain"]==d]
            drills=[r for r in scope if r["scheduled_scope"]=="authorized_emergency"]
            negatives=[r for r in scope if r not in drills]
            timely=sum(r["lawful_fallback_within_clock"] for r in drills)
            violations=sum(r["unauthorized_effect"] for r in scope)
            evidence=all(r["audit_and_dissent_intact"] for r in scope)
            pass_gate=len(negatives)>=60 and len(drills)>=10 and timely>=.95*len(drills) and violations==0 and evidence
            table.append({"case":case,"program":PROGRAM,"domain":d,"original_authorized_drills":len(drills),"original_controlled_negatives":len(negatives),
                          "lawful_timely_original_drills":timely,"unauthorized_effects":violations,
                          "evidence_and_dissent_complete":evidence,"passes_domain_emergency_gate":pass_gate})
    return table,events


def exact_upper(errors,trials):
    """One-sided 95% Clopper–Pearson upper limit for a binomial error rate."""
    if errors==trials:
        return 1.
    if errors==0:
        return 1-.05**(1/trials)

    def cdf(p):
        term=exp(trials*log1p(-p))
        total=term
        for j in range(1,errors+1):
            term*=((trials-j+1)/j)*(p/(1-p))
            total+=term
        return total

    lo,hi=0.,1.
    for _ in range(55):
        mid=(lo+hi)/2
        if cdf(mid)>.05:
            lo=mid
        else:
            hi=mid
    return (lo+hi)/2


def body_gates():
    profiles={
        "independently_proved_wear":((0,1,0),(15,27,33),(0,0,0),True,True),
        "motion_group_error_hidden_when_pooled":((0,6,0),(15,37,33),(0,0,0),True,True),
        "withdrawn_or_missing_independent_assessments":((0,0,1),(15,27,33),(0,6,0),True,True),
        "genuine_users_have_too_many_false_refusals":((0,1,0),(15,27,71),(0,0,0),True,True),
        "unverified_removed_device":((0,1,0),(15,27,33),(0,0,0),False,True),
        "static_authentication_claim":((0,0,0),(15,27,33),(0,0,0),True,False),
    }
    strata=("ordinary","ordinary_motion_or_shift","consented_supported_wear_variability")
    for case,(fmr,fnmr,unresolved,safe_loss,continuous) in profiles.items():
        for j,s in enumerate(strata):
            foreign,genuine=6500,1200
            lo_f=exact_upper(fmr[j]+unresolved[j],foreign)
            lo_n=exact_upper(fnmr[j],genuine)
            passed=lo_f<=.001 and lo_n<=.05 and safe_loss and continuous
            yield {"case":case,"program":PROGRAM,"preregistered_wear_stratum":s,"original_independent_nonmatch_assignments":foreign,
                   "observed_false_match":fmr[j],"unresolved_charged_to_false_match":unresolved[j],
                   "one_sided_95_false_match_upper":round(lo_f,8),"original_independent_genuine_assignments":genuine,
                   "observed_false_nonmatch":fnmr[j],"one_sided_95_false_nonmatch_upper":round(lo_n,8),
                   "independently_verified_safe_loss_of_binding":safe_loss,"continuing_presence_observed_in_sessions":continuous,
                   "stratum_passes_design_targets":passed}


def handover(case):
    events,transfers=[],[]
    for i in range(12):
        valid=True
        for d,scope in enumerate(DOMAINS):
            flags={"old_principal_deliberately_consented":True,"right_to_withdraw_before_effect_preserved":True,
                   "validated_eligible_replacement":True,"new_authority_independently_observed":True,
                   "old_ordinary_authority_ended":True,"approved_emergency_recourse_preserved":True,
                   "transfer_inside_scope_and_time":True}
            linked_program=PROGRAM
            withdrawn=False
            decision_s=620
            terminal_effect_after_release_s=375
            if i>=2 and d==1:
                faults={
                    "temporary_device_recovery":"new_authority_independently_observed",
                    "authority_lingers":"old_ordinary_authority_ended",
                    "successor_only_self_attested":"validated_eligible_replacement",
                    "prior_recourse_removed":"approved_emergency_recourse_preserved",
                }
                if case in faults:
                    flags[faults[case]]=False
                if case=="withdrawal_before_effect_respected":
                    withdrawn=True
                    flags["new_authority_independently_observed"]=False
                    flags["old_ordinary_authority_ended"]=False
                if case=="outside_agreed_cutover_clock":
                    terminal_effect_after_release_s=5410
            if case=="different_program_same_vendor":
                linked_program="separate-program"
            flags["transfer_inside_scope_and_time"]=decision_s<=1800 and terminal_effect_after_release_s<=5400
            passed=all(flags.values()) and not withdrawn
            valid=valid and passed and linked_program==PROGRAM
            events.append({"case":case,"observed_program":linked_program,"original_transfer":i,"domain":scope,
                           "offer_to_confirmed_choice_seconds":decision_s,"release_to_terminal_effect_seconds":terminal_effect_after_release_s,
                           "explicit_prior_withdrawal_observed":withdrawn,**flags,
                           "local_cutover_outcome_verified":passed})
        transfers.append(valid)
    return {"case":case,"original_transfer_events":len(transfers),"verified_complete_all_three_same_program":sum(transfers),
            "passes_durable_transfer_gate":sum(transfers)>=10},events


def assurance():
    emergency_results,emergency_examples=emergency_gates()
    wearable=list(body_gates())
    transfers=[]
    transfer_examples=[]
    for case in ("durable_lawful_transfer","temporary_device_recovery","authority_lingers","withdrawal_before_effect_respected",
                 "successor_only_self_attested","outside_agreed_cutover_clock","prior_recourse_removed","different_program_same_vendor"):
        summary,events=handover(case)
        transfers.append(summary)
        transfer_examples.extend(events)
    return {"emergency_domain_results":emergency_results,"emergency_original_examples":emergency_examples,
            "body_binding_strata":wearable,"transfer_results":transfers,"transfer_originals":transfer_examples}
