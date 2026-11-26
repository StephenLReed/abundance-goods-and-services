"""Independent synthetic care and privacy replays. No clinical rules or patient data."""

from collections import defaultdict
from dataclasses import replace
from random import Random

from custody import Flow, fixtures as custody_fixtures, score as score_flow

FAMILIES=("routine","referral","escalation")
PROGRAMS=16
PER_ARM_PER_PROGRAM=176
ARMS=("strict_home","limited_summary","managed_monitoring","ordinary_visits")
MARGIN=.05
POWER_SCREEN=531
ANCHOR_WEIGHTS={0:.68,1:.32}
SCENARIOS=(
    "strict_supported","allowed_minimal_summary","required_emergency_export","pooled_hides_escalation_delay",
    "receiving_ack_without_assessment","dispatch_is_not_necessary_care","unobserved_after_transfer",
    "sparse_real_urgent_cases","imbalanced_independent_programs","short_paid_period","consent_stale_at_release",
    "remote_raw_view","derived_claim_export","protected_snapshot_offsite","fixture_leaks_after_update",
    "clinical_noninferiority_fails","clinical_noninferiority_uncertain","comparison_reference_narrowed",
    "independent_harm_requires_review","managed_when_local_paths_fail","visits_when_three_prior_routes_fail",
    "ordinary_external_assessment","indexed_neutral_booking","coding_metadata_encodes_condition","same_admin_owner",
    "receiving_action_clinically_wrong",
)


def episodes(scenario,mode):
    rng=Random(734539)
    for p in range(PROGRAMS):
        site=f"P{p+1:02}"
        enrolled=45 if scenario=="imbalanced_independent_programs" and p==1 else PER_ARM_PER_PROGRAM
        if scenario=="sparse_real_urgent_cases":
            enrolled=60 if p<2 else 0
        facility=rng.uniform(-.012,.012)
        for patient in range(enrolled):
            risk=int(patient%25>=17)
            actor=f"{site}/{mode}/U{patient:03}"
            case_codes=["routine"]
            if patient%7==0:
                case_codes.append("routine")
            if (patient*131+p*7)%100<35:
                case_codes.append("referral")
            if (patient*73+p*13)%100<28:
                case_codes.append("escalation")
            if scenario=="sparse_real_urgent_cases" and patient>=8:
                case_codes=[name for name in case_codes if name!="escalation"]
            original_cluster=rng.random()
            for i,family in enumerate(case_codes):
                timing=100 if family=="routine" else 80 if family=="referral" else 50
                late=rng.random()>(.982 if mode=="reference" else .975)-.022*risk+facility
                clinically_appropriate=True
                objective_chance=.962 if mode=="reference" else .965
                if scenario=="clinical_noninferiority_fails" and mode!="reference" and family=="referral":
                    objective_chance=.878
                if scenario=="clinical_noninferiority_uncertain" and mode!="reference" and family=="escalation":
                    objective_chance=.916
                clinical_u=.62*original_cluster+.38*rng.random() if patient%7==0 else rng.random()
                outcome=clinical_u < objective_chance-.032*risk+facility
                restriction=None
                if mode!="reference":
                    if scenario=="pooled_hides_escalation_delay" and family=="escalation" and (patient+p)%6==0:
                        late=True
                    if scenario=="receiving_ack_without_assessment" and family=="referral" and patient%5==0:
                        restriction="no_receiving_assessment"
                    if scenario=="receiving_action_clinically_wrong" and family=="referral" and patient%5==0:
                        clinically_appropriate=False
                    if scenario=="dispatch_is_not_necessary_care" and family=="escalation" and patient%4==0:
                        restriction="ack_only"
                    if scenario=="unobserved_after_transfer" and family in {"referral","escalation"} and patient%5==0:
                        restriction="unknown"
                    if scenario=="managed_when_local_paths_fail" and mode in {"strict_home","limited_summary"} and family=="escalation" and patient%4==0:
                        restriction="ack_only"
                    if scenario=="visits_when_three_prior_routes_fail" and mode!="ordinary_visits" and family=="referral" and patient%4==0:
                        restriction="no_receiving_assessment"
                if scenario=="comparison_reference_narrowed" and mode=="reference" and family=="escalation" and risk:
                    continue
                actual=restriction is None
                observed=restriction!="unknown"
                timely=not late and actual and observed and clinically_appropriate
                only_one=p==0 and patient==0 and i==0
                verified_urgent_rescue=p==0 and patient==0 and family=="escalation" and scenario=="required_emergency_export" and mode!="reference"
                fresh_external_exam=p==0 and patient==0 and family=="referral" and scenario=="ordinary_external_assessment" and mode!="reference"
                urgency=family=="escalation" and (patient+p)%7==0
                transfer=family!="routine" and (patient+2*p)%4==0
                flow=flow_for(scenario,mode,only_one,transfer,urgency,verified_urgent_rescue,fresh_external_exam)
                strict,limited=score_flow(flow)
                if verified_urgent_rescue:
                    timely=True
                    late=False
                    outcome=True
                yield {"scenario":scenario,"mode":mode,"provider":site,"original_patient":actor,
                       "assignment_block":f"{site}/{patient:03}","risk_stratum":risk,"episode_family":family,
                       "original_episode":f"{actor}/{i}","source":"ordinary_original",
                       "frozen_simulation_deadline_ticks":timing,"ack_ticks":6 if observed else "",
                       "observed_actual_care_ticks":round(timing*(1.20 if late else .62)) if actual and observed else "",
                       "receiving_assessment_confirmed":actual and observed if family=="referral" else "",
                       "indicated_next_action_confirmed":actual and observed if family!="escalation" else "",
                       "necessary_care_confirmed":actual and observed if family=="escalation" else "",
                       "clinical_action_independently_appropriate":clinically_appropriate and observed and actual,
                       "timely_end_to_end":timely,"substantive_outcome":outcome and observed,
                       "external_in_person_reassessment_or_rescue":bool(transfer or urgency or verified_urgent_rescue),
                       "independent_sentinel_harm":scenario=="independent_harm_requires_review" and mode!="reference" and only_one,
                       "actual_home_origin_export":flow.actually_left and flow.derived_from_home and (flow.clinically_informative or flow.raw_recoverable),
                       "legally_or_clinically_necessary_disclosure":flow.legally_or_clinically_necessary,
                       "audited_export_route":flow.route,"known_all_local":strict,"known_raw_local":limited}


def flow_for(scenario,mode,only_one,transfer,urgency,verified_urgent_rescue,fresh_external_exam):
    local=Flow("on_site_encrypted_local_record","raw",True,True,False)
    if mode in {"reference","managed_monitoring","ordinary_visits"}:
        return replace(local,route="external_governed_clinical_chart",actually_left=True)
    if (transfer or urgency) and mode=="limited_summary":
        local=Flow("approved_summary_for_receiving_clinician","bounded_summary",True,True,True,specifically_authorized=True)
    if verified_urgent_rescue:
        return Flow("necessary_emergency_disclosure","necessary_home_medical_content",True,True,True,legally_or_clinically_necessary=True)
    if fresh_external_exam:
        return Flow("outside_team_independent_fresh_exam","separately_originated_clinical_record",False,True,True)
    if only_one:
        if scenario=="remote_raw_view":
            return replace(local,route="remote_raw_screen",representation="raw",actually_left=True)
        if scenario=="derived_claim_export":
            return replace(local,route="payer_claim_contains_home_derived_measurement",representation="raw",actually_left=True)
        if scenario=="protected_snapshot_offsite":
            return replace(local,route="encrypted_cloud_snapshot",representation="raw",raw_recoverable=True,actually_left=True)
        if scenario=="consent_stale_at_release":
            return Flow("in_flight_summary_after_withdrawal","bounded_summary",True,True,True,
                        specifically_authorized=True,consent_current_at_release=False)
        if scenario=="indexed_neutral_booking":
            return Flow("nonclinical_appointment","neutral_appointment_time",True,False,True)
        if scenario=="coding_metadata_encodes_condition":
            return Flow("home_triggered_urgent_indication_by_routing","medical_metadata",True,True,True)
    return local


def canaries(scenario,mode):
    types=("time_expiry","new_recipient","clock_failed","encrypted_backup","remote_view","claim_payload",
           "staff_media","clipboard","telephone","rescue","classifier_scope","restore")
    for program in ("P01","P02"):
        for family in FAMILIES:
            for i,kind in enumerate(types):
                failure=scenario=="fixture_leaks_after_update" and mode!="reference" and kind=="restore" and program=="P02" and family=="escalation"
                yield {"scenario":scenario,"mode":mode,"program":program,"family":family,"test":kind,
                       "synthetic_only_never_admitted_as_care":True,"independent_expected_scope_held":not failure}


def materialize(rows):
    """Keep all original episodes, then maintain same-patient replicates within provider and risk."""
    groups=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:[0,0])))
    for r in rows:
        home=groups[r["episode_family"]][r["provider"],r["risk_stratum"]][r["original_patient"]]
        home[0]+=r["substantive_outcome"]
        home[1]+=1
    return {family:{key:list(pairs.values()) for key,pairs in table.items()} for family,table in groups.items()}


def combine(groups,weights):
    return sum(weights[risk]*part[0]/part[1] for risk,part in groups.items())


def cluster_bound(candidate,reference,family):
    own=candidate.get(family,{})
    control=reference.get(family,{})
    if set(own)!=set(control) or len({p for p,r in own})<2 or {r for p,r in own}!={0,1}:
        return None,None
    providers=sorted({p for p,r in own})
    rng=Random(93444)
    effective=[]
    scores=[]
    for i in range(351):
        selected=providers if i==0 else rng.choices(providers,k=len(providers))
        values=[]
        for source in (own,control):
            results=defaultdict(lambda:[0,0])
            for site in selected:
                for risk in ANCHOR_WEIGHTS:
                    original=source.get((site,risk),[])
                    if not original:
                        continue
                    people=original if i==0 else rng.choices(original,k=len(original))
                    results[risk][0]+=sum(p[0] for p in people)
                    results[risk][1]+=sum(p[1] for p in people)
            if len(results)!=2:
                return None,None
            values.append(combine(results,ANCHOR_WEIGHTS))
        delta=values[0]-values[1]
        if i==0:
            effective.append(delta)
        else:
            scores.append(delta)
    return effective[0],sorted(scores)[int(len(scores)*.05)]


def gates(scenario,mode,original,comparison,challenge,programs):
    own=materialize(original)
    ctl=materialize(comparison)
    rates=[]
    for family,min_count in zip(FAMILIES,(50,25,25)):
        cases=[r for r in original if r["episode_family"]==family]
        ctl_cases=[r for r in comparison if r["episode_family"]==family]
        count=len(cases)
        correct=sum(r["timely_end_to_end"] for r in cases)
        p={r["provider"] for r in cases}
        ni_eligible=min(count,len(ctl_cases))>=POWER_SCREEN
        delta,bound=cluster_bound(own,ctl,family) if ni_eligible else (None,None)
        rates.append({"scenario":scenario,"mode":mode,"family":family,"original_episodes":count,
                      "original_control_episodes":len(ctl_cases),"independent_programs_seen":len(p),
                      "correct_timely":correct,"actual_coverage_gate":count>=min_count and {"P01","P02"}<=p,
                      "timely_rate":round(correct/count,7) if count else 0,
                      "timely_90pct_pass":count>=min_count and correct/count>=.90,
                      "powered_by_planning_screen":ni_eligible,"risk_standardized_difference":round(delta,7) if delta is not None else "",
                      "lower_one_sided_95":round(bound,7) if bound is not None else "","ni_margin":MARGIN,
                      "clustered_ni_pass":bool(bound is not None and bound>-MARGIN)})
    people=defaultdict(set)
    for r in original:
        people[r["provider"]].add(r["original_patient"])
    independent_paid=len({"P01","P02"}&set(people))==2 and all(len(people[p])>=50 for p in ("P01","P02"))
    independent_paid=independent_paid and sum(map(len,people.values()))>=120
    initial=[r for r in programs if r["program"] in {"P01","P02"}]
    independent_paid=independent_paid and len({r["independent_operator"] for r in initial})==2
    independent_paid=independent_paid and all(r["ordinary_observation_days"]>=90 and r["paid_or_covered"] for r in initial)
    custody=all(r["independent_expected_scope_held"] for r in challenge) and len(challenge)>=60
    clinical=independent_paid and all(r["actual_coverage_gate"] and r["timely_90pct_pass"] and r["clustered_ni_pass"] for r in rates)
    harms=sum(r["independent_sentinel_harm"] for r in original)
    strict=mode=="strict_home" and clinical and harms==0 and custody and all(r["known_all_local"] for r in original)
    limited=mode in {"limited_summary","strict_home"} and clinical and harms==0 and custody and all(r["known_raw_local"] for r in original)
    result={"scenario":scenario,"mode":mode,"original_patients":sum(map(len,people.values())),
            "initial_P01":len(people["P01"]),"initial_P02":len(people["P02"]),"paid_90_day_original_gate":independent_paid,
            "all_families_clinical_gate":clinical,"serious_independent_harm_requiring_review":harms,"canaries_meet_scope":custody,
            "field_home_origin_exports":sum(r["actual_home_origin_export"] for r in original),
            "necessary_home_data_exports_with_clinical_credit":sum(r["legally_or_clinically_necessary_disclosure"] and r["timely_end_to_end"] for r in original),
            "strict_qualification":strict,"raw_local_including_authorized_summary":limited,
            "governed_external_positive_physical_case":mode in {"managed_monitoring","ordinary_visits"} and clinical and harms==0 and custody}
    return result,rates


def program_registry(scenario,mode):
    for n in range(2 if scenario=="sparse_real_urgent_cases" else PROGRAMS):
        provider=f"P{n+1:02}"
        yield {"scenario":scenario,"mode":mode,"program":provider,
               "independent_operator":"same_operator" if scenario=="same_admin_owner" else f"operator_{provider}",
               "paid_or_covered":True,"ordinary_observation_days":89 if scenario=="short_paid_period" else 90,
               "protocol":"outpatient course with scoped referral and escalation","original_comparator_present":True}


def benchmark():
    results=defaultdict(list)
    for scenario in SCENARIOS:
        comparison=list(episodes(scenario,"reference"))
        if scenario=="visits_when_three_prior_routes_fail":
            modes=ARMS
        elif scenario=="managed_when_local_paths_fail":
            modes=ARMS[:3]
        elif scenario in {"allowed_minimal_summary","consent_stale_at_release"}:
            modes=(ARMS[1],)
        else:
            modes=ARMS[:1]
        strict_pass=limited_pass=governed=False
        for mode in modes:
            original=list(episodes(scenario,mode))
            challenge=list(canaries(scenario,mode))
            programs=list(program_registry(scenario,mode))
            result,rate=gates(scenario,mode,original,comparison,challenge,programs)
            strict_pass|=result["strict_qualification"]
            limited_pass|=result["raw_local_including_authorized_summary"]
            ordered_limited=mode=="limited_summary" and limited_pass and not strict_pass
            ordered_remote=mode=="managed_monitoring" and result["governed_external_positive_physical_case"] and not limited_pass and not strict_pass
            ordered_visits=mode=="ordinary_visits" and result["governed_external_positive_physical_case"] and not (strict_pass or limited_pass or governed)
            governed|=ordered_remote
            results["qualification"].append({**result,"ordered_limited_summary_when_strict_absent":ordered_limited,
                      "ordered_managed_when_home_raw_paths_absent":ordered_remote,"ordered_visits_when_all_prior_absent":ordered_visits})
            results["clinical_family_gates"].extend(rate)
            results["programs"].extend(programs)
            results["independent_canaries"].extend(challenge)
            if scenario in {"strict_supported","required_emergency_export","dispatch_is_not_necessary_care","comparison_reference_narrowed"}:
                results["example_original_episodes"].extend(original if scenario=="strict_supported" else
                   [r for r in original if r["provider"] in {"P01","P02"} or r["legally_or_clinically_necessary_disclosure"]])
            if scenario=="strict_supported":
                results["example_original_episodes"].extend(comparison)
    results["custody_controls"]=list(custody_fixtures())
    results["requalify_after_breach"]=[{"prior_interval_retained_as_failed":True,"independent_correction":c,"new_full_days":d,
                                       "all_original_families_reinvolved":a,"may_requalify_if_all_criteria_pass":c and a and d>=90}
                                      for d in (89,90) for c in (False,True) for a in (False,True)]
    return dict(results)
