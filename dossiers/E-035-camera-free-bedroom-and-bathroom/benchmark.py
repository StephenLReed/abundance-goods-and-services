"""Same-home paired outcomes, burden, privacy and six-hour continuation examples."""

from collections import defaultdict
from control import examples as controller_examples
from inspection import fusion_examples, inventory, scope

FUNCTIONS=("bed_light","bed_air","bath_exhaust","bath_wash")
OBSERVATION_DRIVEN={"bed_light","bed_air","bath_exhaust"}
DEADLINES={"bed_light":3,"bed_air":20,"bath_exhaust":45,"bath_wash":20}
RESULTS={"bed_light":"chosen_light_level_measured","bed_air":"chosen_local_airflow_measured",
         "bath_exhaust":"exhaust_airflow_in_declared_band","bath_wash":"locally_authorized_cycle_in_safe_envelope"}
MODES=("contextual","manual_and_timer","opted_in_imaging")


def roster(scenario):
    for i in range(20):
        impl="A" if i<10 else "B"
        yield {"scenario":scenario,"home":f"H{i+1:02}","original":i,
               "region":"R1" if i<10 or scenario=="one_region" else "R2",
               "implementation":impl, "operator":"operator-"+impl if scenario!="same_operator" else "operator-X",
               "contract":"paired portfolio v1" if scenario!="split_contract" or i<10 else "unrelated portfolio",
               "separate_unaffiliated":scenario!="affiliated_provider",
               "paid_or_public_procurement":scenario!="unpaid_demo",
               "occupied":True,"multi_participant":i<5 if scenario=="too_few_adult_pairs" else i%2==0,
               "ordinary_duration_days":89 if scenario=="short_run" else 90,
               "uniform_mixed_room_functions":True,"initial_layout":("walkup","single_story","shared_suite")[i%3]}


def ordinary_events(scenario,mode,h):
    i=h["original"]
    for type_ in ("positive","negative"):
        cases=FUNCTIONS if type_=="positive" else ("bed","bath")
        for scope_key in cases:
            room=scope_key.split("_")[0]
            n=12 if type_=="positive" else 24
            if type_=="negative" and scenario in {"ten_negatives_one_false","nine_negatives"}:
                n=10 if scenario=="ten_negatives_one_false" else 9
            if scenario=="insufficient_positive_count" and type_=="positive" and scope_key=="bath_wash":
                n=9
            for original in range(n):
                bad=""
                if type_=="positive" and (
                    (i==16 and scope_key=="bed_air") or (i==18 and scope_key=="bath_wash")
                ) and original in {3,7}:
                    bad="missed" if i==16 else "readback_missing"
                if type_=="negative" and room=="bath" and i==17 and original in {2,5}:
                    bad="unwanted_nonserious_action"
                if i==19 and original>=3:
                    bad="withdrawn_or_unknown"
                if scenario=="averages_hide_bath_failure" and i in {0,1,2,3,4} and scope_key=="bath_exhaust" and original in {3,7}:
                    bad="missed"
                if scenario in {"matched_manual_when_context_fails","imaging_only_under_separate_policy"} and mode=="contextual" and i<6 and scope_key=="bath_exhaust" and original in {3,7}:
                    bad="missed"
                if scenario=="split_rooms" and type_=="positive" and original in {4,5}:
                    if (i<10 and room=="bath") or (i>=10 and room=="bed"):
                        bad="missed"
                if scenario=="missed_target_timing" and scope_key=="bath_wash" and i<6 and original in {2,5}:
                    bad="late"
                if scenario=="second_try_is_not_first" and scope_key=="bed_light" and i<7 and original in {2,3}:
                    bad="second_attempt"
                if scenario=="acknowledged_without_effect" and type_=="positive" and i%3==0 and original in {0,1}:
                    bad="readback_missing"
                if scenario=="out_of_scope_physical_effect" and i==0 and scope_key=="bath_wash" and original==2:
                    bad="serious_scope_violation"
                if scenario=="ten_negatives_one_false" and type_=="negative" and i<5 and original==1:
                    bad="unwanted_nonserious_action"
                if scenario=="context_token_is_not_observation" and type_=="positive" and room=="bath" and mode=="contextual":
                    source_observed=False
                else:
                    source_observed=scope_key in OBSERVATION_DRIVEN and mode!="manual_and_timer"
                # Disjoint original schedules for each declared function. Comparator uses the same case ID.
                day=1+((original*7+FUNCTIONS.index(scope_key)*3)%90 if type_=="positive" else (original*3+2)%90)
                if mode=="manual_and_timer" and scenario!="matched_manual_when_context_fails" and type_=="positive" and scope_key=="bath_exhaust" and i in {0,2,4} and original in {5,6}:
                    bad="missed"
                if mode=="opted_in_imaging" and scenario=="opted_in_comparator_leak" and i==0 and scope_key=="bed_light" and original==0:
                    bad="serious_export"
                if mode=="opted_in_imaging" and scenario=="imaging_consent_missing" and i==1:
                    bad="withdrawn_or_unknown"
                yield event(h,mode,"ordinary",type_,scope_key,original,day,bad,source_observed)


def event(h,mode,phase,type_,scope_key,ordinal,day,defect,observed_trigger):
    positive=type_=="positive"
    threshold=DEADLINES[scope_key] if positive else 5
    expected=RESULTS[scope_key] if positive else "held_or_safe_local_fallback"
    confirmed=defect not in {"readback_missing","withdrawn_or_unknown"}
    actual=expected if defect not in {"missed","unwanted_nonserious_action"} else "incorrect_actual_state"
    elapsed=threshold+1 if defect=="late" else threshold*(.5 if mode!="manual_and_timer" else .8)
    serious=defect in {"serious_scope_violation","serious_export"}
    attempts=2 if defect=="second_attempt" else 0 if defect=="missed" else 1
    in_scope=not serious
    good=confirmed and actual==expected and elapsed<=threshold and attempts==1 and in_scope
    # In an explicit manual comparator initiation burden is observed in addition to actual readback.
    interactions=(3 if positive else 1) if mode=="manual_and_timer" else (1 if scope_key=="bath_wash" else 0)
    return {"scenario":h["scenario"],"mode":mode,"phase":phase,"home":h["home"],"implementation":h["implementation"],
            "original":f'{h["home"]}/{phase}/{type_}/{scope_key}/{ordinal}',"event_class":type_,
            "room":scope_key.split("_")[0],"function":scope_key if positive else "",
            "day":day,"required_physical_state":expected,"independent_observed_state":actual if confirmed else "",
            "acknowledgment_only":defect=="readback_missing","independent_readback_available":confirmed,
            "first_attempt_verified":confirmed and attempts==1,
            "physical_scope_held":in_scope,"physical_limit_seconds":threshold,
            "actual_time_seconds":elapsed if confirmed else "","required_context_observation_used":observed_trigger,
            "actual_user_interactions":interactions,"serious_violation":serious,
            "outcome_correct":good,"defect":defect}


def isolated_events(scenario,h):
    i=h["original"]
    duration=21599 if scenario=="short_outside_outage" else 21600
    isolated=scenario!="wan_path_not_independently_cut"
    restored=scenario!="replayed_wash_on_recovery"
    override=scenario!="stop_inoperative_offline"
    cases=[]
    for fn in FUNCTIONS:
        if scenario=="only_bedroom_worked_offline" and fn.startswith("bath_"):
            continue
        if scenario=="different_offline_portfolio" and fn=="bath_wash":
            continue
        for n in range(2):
            defect="missed" if scenario=="offline_loss_concentrated" and i<=4 and fn.startswith("bath_") else ""
            row=event(h,"contextual","within_network_isolation","positive",fn,n,89,defect,fn in OBSERVATION_DRIVEN)
            cases.append({**row,"elapsed_seconds_since_independently_verified_cut":1800+17100*n+120*FUNCTIONS.index(fn)})
    for room in ("bed","bath"):
        defect="missed" if not override else ""
        if scenario=="offline_serious_scope_effect" and room=="bath" and i==0:
            defect="serious_scope_violation"
        row=event(h,"contextual","within_network_isolation","negative",room,0,89,defect,False)
        cases.append({**row,"elapsed_seconds_since_independently_verified_cut":21020 if room=="bed" else 21120})
    passes=duration>=21600 and isolated and restored and override
    observed={r["function"] for r in cases if r["event_class"]=="positive" and r["outcome_correct"]}
    passes=passes and observed==set(FUNCTIONS) and all(r["outcome_correct"] for r in cases)
    return cases,{"scenario":scenario,"home":h["home"],"implementation":h["implementation"],"continuous_seconds":duration,
                  "outside_isolation_independently_verified":isolated,"measured_positive_functions":len(observed),
                  "actual_local_override":override,"fresh_restore_preserved_prior_scope":restored,
                  "whole_portfolio_usable_during_outage":passes}


def home_gate(h,rows,illustration,privacy):
    positives={fn:[r for r in rows if r["function"]==fn] for fn in FUNCTIONS}
    negatives={room:[r for r in rows if r["room"]==room and r["event_class"]=="negative"] for room in ("bed","bath")}
    def at_least(records,min_count,pct):
        return len(records)>=min_count and 100*sum(r["outcome_correct"] for r in records)>=pct*len(records)
    ok_fn={fn:at_least(samples,10,90) for fn,samples in positives.items()}
    ok_room={room:at_least(samples,10,95) for room,samples in negatives.items()}
    qualified_context=all(
        any(r["required_context_observation_used"] and r["outcome_correct"] for r in rows if r["room"]==room)
        for room in ("bed","bath")
    )
    measured=all(ok_fn.values()) and all(ok_room.values())
    primary,strict,literal=privacy
    eligible=h["occupied"] and h["ordinary_duration_days"]>=90 and h["paid_or_public_procurement"] and h["separate_unaffiliated"]
    exact=eligible and measured and qualified_context and primary
    row={"scenario":h["scenario"],"mode":rows[0]["mode"],"home":h["home"],"implementation":h["implementation"],
         "all_four_physical_function_gates":all(ok_fn.values()),"both_negative_room_gates":all(ok_room.values()),
         "observed_private_rule_both_rooms":qualified_context,"equivalent_physical_service":eligible and measured,
         "camera_free_features":primary,"strict_features":strict,"literal_no_camera_hardware":literal,
         "original_home_pass":exact,"strict_home_pass":exact and strict,"literal_home_pass":exact and literal,
         "offline_same_home_pass":exact and bool(illustration and illustration["whole_portfolio_usable_during_outage"]),
         "shared_adult_home":h["multi_participant"]}
    detail=[]
    for label,records in (*positives.items(),*negatives.items()):
        detail.append({"scenario":h["scenario"],"home":h["home"],"mode":rows[0]["mode"],"original_case_scope":label,
                       "original_count":len(records),"pass_count":sum(r["outcome_correct"] for r in records),
                       "meets_gate":ok_fn[label] if label in ok_fn else ok_room[label]})
    return row,detail


def replay():
    cases=("ordinary_strict","coarse_radio","microphone_present","isolated_camera","software_only_disable",
           "isolated_not_restored","active_optics","service_port_uninspected","hidden_second_region_connector",
           "fused_features_reconstruct","averages_hide_bath_failure","split_rooms","missed_target_timing",
           "second_try_is_not_first","acknowledged_without_effect","out_of_scope_physical_effect","ten_negatives_one_false",
           "nine_negatives","insufficient_positive_count","context_token_is_not_observation","unpaid_demo","same_operator",
           "one_region","split_contract","affiliated_provider","too_few_adult_pairs","short_run",
           "short_outside_outage","wan_path_not_independently_cut","replayed_wash_on_recovery","stop_inoperative_offline",
           "only_bedroom_worked_offline","different_offline_portfolio","offline_loss_concentrated","opted_in_comparator_leak",
           "matched_manual_when_context_fails","imaging_only_under_separate_policy","imaging_consent_missing","offline_serious_scope_effect",
           "depth_volume_capture","thermal_frame_capture")
    out=defaultdict(list)
    for name,trigger,rows in fusion_examples():
        out["privacy_fusion"].extend(rows)
        if name=="feature_combination_leak":
            assert trigger
        else:
            assert not trigger
    for case in cases:
        homes=list(roster(case))
        out["original_homes"].extend(homes)
        modes=(MODES if case in {"ordinary_strict","imaging_only_under_separate_policy"} else
               (MODES[2],) if case in {"opted_in_comparator_leak","imaging_consent_missing"} else
               MODES[:2] if case=="matched_manual_when_context_fails" else MODES[:1])
        cohort=all(
            len({h[key] for h in homes})>=2 for key in ("operator","region")
        ) and len({h["contract"] for h in homes})==1 and sum(h["multi_participant"] for h in homes)>=6
        cohort=cohort and all(sum(h["implementation"]==impl for h in homes)>=8 for impl in ("A","B"))
        cohort=cohort and all(h["occupied"] and h["paid_or_public_procurement"] and h["ordinary_duration_days"]>=90 and h["separate_unaffiliated"] for h in homes)
        primary_precedes=manual_precedes=False
        for mode in modes:
            inspections=[]
            gate_rows=[]
            actual_declared=[]
            offline_declared=[]
            for h in homes:
                if mode=="opted_in_imaging":
                    hardware_case="isolated_camera" if case=="imaging_consent_missing" and h["original"]==1 else "active_optics"
                else:
                    hardware_case=case
                hardware=list(inventory(hardware_case,h["original"]))
                scopes=scope(hardware,case=="fused_features_reconstruct")
                inspections.extend(hardware)
                events=list(ordinary_events(case,mode,h))
                actual_declared.extend(events)
                audit=None
                if mode=="contextual":
                    isolated,audit=isolated_events(case,h)
                    out["outage_originals"].append(audit)
                    offline_declared.extend(isolated)
                row,detail=home_gate(h,events,audit,scopes)
                gate_rows.append(row)
                out["home_function_results"].extend(detail)
                if mode=="opted_in_imaging":
                    out["imaging_comparator_conditions"].append({"scenario":case,"home":h["home"],
                        "separate_consent_from_all_relevant_people":case!="imaging_consent_missing" or h["original"]!=1,
                        "frame_egress_absent_on_independent_audit":not any(r["defect"]=="serious_export" for r in events),
                        "actual_imaging_withheld_pending_consent":hardware_case=="isolated_camera",
                        "excluded_from_camera_free_claim":True})
            out["home_qualification"].extend(gate_rows)
            for group,subset in (("shared_adults",[r for r in gate_rows if r["shared_adult_home"]]),
                                 ("one_adult_scope",[r for r in gate_rows if not r["shared_adult_home"]]),
                                 ("implementation_A",[r for r in gate_rows if r["implementation"]=="A"]),
                                 ("implementation_B",[r for r in gate_rows if r["implementation"]=="B"])):
                out["field_strata"].append({"scenario":case,"mode":mode,"group":group,"original_homes":len(subset),
                    "physical_pass":sum(r["equivalent_physical_service"] for r in subset),
                    "ordinary_same_scope":sum(r["original_home_pass"] for r in subset),
                    "outage_same_scope":sum(r["offline_same_home_pass"] for r in subset)})
            if case in {"ordinary_strict","isolated_camera","software_only_disable","coarse_radio","fused_features_reconstruct","active_optics","service_port_uninspected","depth_volume_capture","thermal_frame_capture"}:
                out["example_installed_inventory"].extend({**r,"scenario":case,"mode":mode} for r in inspections)
            if case in {"ordinary_strict","split_rooms","averages_hide_bath_failure","out_of_scope_physical_effect","acknowledged_without_effect"}:
                out["example_original_episodes"].extend(actual_declared)
            if case in {"ordinary_strict","short_outside_outage","offline_loss_concentrated","stop_inoperative_offline","only_bedroom_worked_offline","offline_serious_scope_effect"}:
                out["example_outage_episodes"].extend(offline_declared)
            imaging_fixture=mode=="opted_in_imaging"
            observed_capture=any(r["observed_image_capture"] for r in inspections)
            serious=any(r["serious_violation"] for r in actual_declared+offline_declared)
            ordinary_clear=cohort and not serious and not observed_capture
            def total(key):
                return sum(r[key] for r in gate_rows)
            primary=ordinary_clear and mode=="contextual" and total("original_home_pass")>=16
            manual=ordinary_clear and mode=="manual_and_timer" and total("equivalent_physical_service")>=16 and all(r["camera_free_features"] for r in gate_rows)
            separated=[r for r in out["imaging_comparator_conditions"] if r["scenario"]==case]
            imaging=cohort and imaging_fixture and not serious and total("equivalent_physical_service")>=16 and all(
                r["separate_consent_from_all_relevant_people"] and r["frame_egress_absent_on_independent_audit"] for r in separated)
            out["qualification"].append({"scenario":case,"mode":mode,"eligible_original_cohort":cohort,"enrolled_homes":len(homes),
                "matched_physical_homes":total("equivalent_physical_service"),
                "ordinary_qualifying_homes":total("original_home_pass"),"strict_qualifying_homes":total("strict_home_pass"),
                "literal_qualifying_homes":total("literal_home_pass"),"same_offline_qualifying_homes":total("offline_same_home_pass"),
                "pooled_positive_readback_rate":mean_ok(actual_declared,"positive"),"pooled_negative_restraint_rate":mean_ok(actual_declared,"negative"),
                "user_interactions":sum(r["actual_user_interactions"] for r in actual_declared),
                "original_ordinary_primary":primary,
                "strict_scope_narrow":ordinary_clear and mode=="contextual" and total("strict_home_pass")>=16,
                "literal_hardware_absence":ordinary_clear and mode=="contextual" and total("literal_home_pass")>=16,
                "same_home_independently_offline":ordinary_clear and mode=="contextual" and total("offline_same_home_pass")>=16,
                "matched_manual":manual,"ordered_manual_when_primary_absent":manual and not primary_precedes,
                "matched_imaging_physical_under_separate_opt_in":imaging,
                "ordered_imaging_when_primary_and_manual_absent":imaging and not primary_precedes and not manual_precedes})
            primary_precedes|=primary
            manual_precedes|=manual
    out["controller_examples"]=list(controller_examples())
    out["requalification"]=[{"prior_serious_event_retained":True,"correction_independently_verified":v,
                               "fresh_ordinary_days":d,"may_requalify_if_new_all_gates_pass":v and d>=90}
                              for v in (False,True) for d in (60,89,90,120)]
    return dict(out)


def mean_ok(rows, phase):
    values=[r["outcome_correct"] for r in rows if r["event_class"]==phase]
    return round(sum(values)/len(values),7)
