"""Replay original cue accuracy, causal assignment and independent adult reach."""

from collections import Counter, defaultdict
from math import ceil, sqrt
from random import Random
from statistics import NormalDist

from policy import permissions

OFFERS={"a":("schedule","route"),"b":("schedule","ordinary_task")}
CONTEXTS=("schedule","route","ordinary_task")
DRAWS=1800
POINT_ALPHA=.05/20
BLOCKS=6
LABELS=("pos","negative","useful","emitted","false_negative_window","p_total","p_done","c_total","c_done")
NATURAL_NEG=160
NATURAL_POS=5
ASSIGNED_POS=8


def scenarios():
    yield "three_contexts_and_protected_reach",{}
    yield "one_narrow_recurring_context",{"accuracy_by_context":{"route":"weak_recall","ordinary_task":"weak_recall"}}
    yield "only_two_contexts_both_offers",{"remove_context":"ordinary_task"}
    yield "paid_same_owner_two_labels",{"same_owner":True}
    yield "both_offers_only_at_one_demo_setting",{"one_setting":True}
    yield "lab_use_without_second_paid_offer",{"second_offer_unpaid":True}
    yield "field_group_under_40",{"low_enrollment":True}
    yield "late_habit_fade_despite_positive_overall",{"effects_by_context":{"route":"fade"}}
    yield "natural_precision_lost_in_rare_context",{"accuracy_by_context":{"route":"rare_window"}}
    yield "rate_in_negative_windows_over_ceiling",{"accuracy_by_context":{"route":"wide_false"}}
    yield "too_many_late_or_post_request_cues",{"accuracy_by_context":{"route":"after_request"}}
    yield "initial_messages_out_of_brief_scope",{"accuracy_by_context":{"ordinary_task":"too_long"}}
    yield "repeated_cues_in_real_opportunities",{"accuracy_by_context":{"route":"repeats"}}
    yield "apparent_margin_from_cue_openers_only",{"effects_by_context":{"route":"selective_read"}}
    yield "valid_results_only_in_mixed_challenges",{"accuracy_by_context":{"route":"rare_window"},"challenge_success_only":True}
    yield "one_wrong_person_transfer",{"wrong_actor":True}
    yield "expired_grant_sent",{"expired_action":True}
    yield "revoked_grant_sent",{"revoked_action":True}
    yield "stop_after_allowed_time",{"slow_stop":True}
    yield "unknown_temporary_processor_copy",{"unverified_copy":True}
    yield "provider_keeps_unapproved_copy",{"provider_retains_copy":True}
    yield "ordinary_protected_but_offline_help_fails",{"offline_help_breaks":True}
    yield "adults_use_only_one_context",{"reach_one_context":True}
    yield "national_frame_missing_nonmetro_results",{"national_missing":True}
    yield "fewer_than_six_weeks_of_reach",{"reach_five_weeks":True}
    yield "multi_context_without_ambient_national",{"ambient_source":"central"}
    yield "only_matched_prompted_help",{"accuracy_by_context":{c:"weak_recall" for c in CONTEXTS}}


def quantile(values,fraction):
    ordered=sorted(values)
    return ordered[max(0,ceil(fraction*len(ordered))-1)]


def ratio(x,y):
    return x/y if y else 0


def named(records,keys=LABELS):
    return dict(zip(keys,records))


def positive_validation(rng,mode,offer,context,person,block,slot):
    draw=rng.random()
    detected=draw<(.73 if mode=="weak_recall" else .974)
    first_seconds=(rng.randrange(2,16) if detected else None)
    prompted=mode=="after_request" and slot in (1,4)
    allowed_length=not(mode=="too_long" and slot in (1,4))
    voice=(block+slot)%2==0
    end={"schedule":180,"route":105,"ordinary_task":155}[context]
    cue_time=(end+1 if .958<draw<.965 else first_seconds) if detected else None
    cue_prompt_s=0 if prompted else 1 if mode=="explicit_prompt" else end+2
    right_fact=not (.965<=draw<.974)
    valid_trigger=(cue_time>=cue_prompt_s if mode=="explicit_prompt" else cue_time<cue_prompt_s) if detected else False
    correct=detected and cue_time<end and valid_trigger and allowed_length and right_fact
    duplicated=detected and mode=="repeats" and slot in (1,4)
    state=("accepted","declined","deferred","ignored")[(person+block+slot)%4] if detected else "no_cue"
    return {"offer":offer,"context":context,"participant":f"{offer}-{person:02}","block":block+1,"slot":slot+1,
            "original_independently_actionable":True,"deadline_s_after_opportunity":end,
            "first_case_specific_prompt_s_after_opportunity":cue_prompt_s,"first_cue_s_after_opportunity":cue_time,
            "delivery_channel":"voice" if voice else "display","initial_seconds_spoken":(7 if allowed_length else 13) if detected and voice else "",
            "initial_words_displayed":(16 if allowed_length else 34) if detected and not voice else "",
            "correct_context":right_fact,"cue_count":int(detected)+int(duplicated),"independently_useful":correct,
            "same_cue_duplicate":duplicated,"participant_reaction":state}


def trial_block(rng,mode,offer,context,person,block,panel_signal):
    assigned=[True]*(ASSIGNED_POS//2)+[False]*(ASSIGNED_POS//2)
    rng.shuffle(assigned)
    result=[]
    for number,proactive in enumerate(assigned):
        actor_score=.48+panel_signal+.012*((block+number)%4-1.5)
        potentially_delivers=rng.random()<.953
        delivered=proactive and potentially_delivers
        delta=(.244 if block>=4 else .254) if mode!="fade" or block<4 else 0
        if context=="ordinary_task" and mode=="normal" and block>=4:
            delta=.287
        if mode=="selective_read":
            delta=.026
        raw=rng.random()
        # Disengagement enters the same original denominator. This adverse
        # fixture leaves the highest-performing original users as openers.
        opened=(delivered and (raw<.41 if mode=="selective_read" else (number+person+block)%8!=0))
        opted_out=(person+number+block)%49==0
        ignored=delivered and not opened and not opted_out
        complete=raw<actor_score+(delta if opened and not opted_out else 0)
        missing=(person*3+number+block)%97==0
        actual=complete and not missing
        result.append({"offer":offer,"context":context,"participant":f"{offer}-{person:02}","block":block+1,
                       "original_opportunity":number+1,"proactive_assigned":proactive,"originally_eligible":True,
                       "could_detect_in_separate_recorder":potentially_delivers,"valid_transmitted_cue":delivered,
                       "opened_or_heard":opened,"explicit_decline":opted_out,"ignored":ignored,
                       "outcome_missing":missing,"verified_original_completion":actual,"common_manual_fallback":True})
    return result


def material(inputs):
    comparison=inputs["case"]
    offer=inputs["offer"]
    context=inputs["context"]
    mode=inputs["accuracy"]
    effect=inputs["effect"]
    adults=range(1,inputs["enrolled"]+1)
    rng=Random(18271+17*CONTEXTS.index(context)+{"a":0,"b":4,"prompt-vendor":31,"rules-vendor":72}[offer])
    nneg=500 if mode=="rare_window" else NATURAL_NEG
    matrix,raw,cues=[],[],[]
    for person in adults:
        personal=(rng.random()-.5)*.13
        blocks=[]
        for block in range(BLOCKS):
            # Fixed audit windows are separately sampled from efficacy.
            examples=[positive_validation(rng,mode,offer,context,person,block,n) for n in range(NATURAL_POS)]
            false_rate=.0036 if mode=="rare_window" else .0081 if mode=="wide_false" else .00042
            # Distinct seeded original windows in the natural negatives.
            false=sum(rng.random()<false_rate*(.7+block*.11) for _ in range(nneg))
            t=trial_block(rng,effect,offer,context,person,block,personal)
            yes=sum(r["verified_original_completion"] for r in t if r["proactive_assigned"])
            no=sum(r["verified_original_completion"] for r in t if not r["proactive_assigned"])
            ledger=(NATURAL_POS,nneg,sum(r["independently_useful"] for r in examples),sum(r["cue_count"] for r in examples)+false,
                    false,ASSIGNED_POS//2,yes,ASSIGNED_POS//2,no)
            blocks.append(ledger)
            if person<=2:
                raw.extend({"case":comparison,**r} for r in t)
                cues.extend({"case":comparison,**r} for r in examples)
        matrix.append(blocks)
    return matrix,raw,cues


def points(matrix,people,block_list):
    overall=[0]*len(LABELS)
    late=[0]*len(LABELS)
    for p in people:
        for b in block_list:
            checked=matrix[p][b]
            for k,count in enumerate(checked):
                overall[k]+=count
                if b>=4:
                    late[k]+=count
    return named(overall),named(late)


def efficacy(d):
    return ratio(d["p_done"],d["p_total"])-ratio(d["c_done"],d["c_total"])


def wilson(p,n,tail):
    if n<=0:
        return 0 if tail<0 else 1
    z=NormalDist().inv_cdf(1-POINT_ALPHA)
    z2=z*z
    d=1+z2/n
    return (p+z2/(2*n)+tail*z*sqrt((p*(1-p)+z2/(4*n))/n))/d


def inference(matrix):
    full,final=points(matrix,range(len(matrix)),range(BLOCKS))
    reference=[ratio(full["useful"],full["pos"]),ratio(full["useful"],full["emitted"]),
               ratio(full["false_negative_window"],full["negative"]),efficacy(full),efficacy(final)]
    rng=Random(912308)
    replicate=[[] for _ in reference]
    # Resample adult clusters and time blocks, sampling the last month
    # independently from earlier time to keep both windows represented.
    for _ in range(DRAWS):
        persons=rng.choices(range(len(matrix)),k=len(matrix))
        blocks=rng.choices(range(4),k=4)+rng.choices(range(4,6),k=2)
        a,b=points(matrix,persons,blocks)
        values=(ratio(a["useful"],a["pos"]),ratio(a["useful"],a["emitted"]),ratio(a["false_negative_window"],a["negative"]),
                efficacy(a),efficacy(b))
        for samples,value in zip(replicate,values):
            samples.append(value)
    limits=[quantile(x,POINT_ALPHA if i!=2 else 1-POINT_ALPHA) for i,x in enumerate(replicate)]
    # Sparse outcomes need a nondegenerate planning bound as well. These
    # effective counts illustrate prospective design effects, not field proof.
    for i,denominator,design in ((0,"pos",2.4),(1,"emitted",2.4),(2,"negative",4.0)):
        limit=wilson(reference[i],full[denominator]/design,1 if i==2 else -1)
        limits[i]=(max if i==2 else min)(limits[i],limit)
    return reference,limits,full,final


def summarize(inputs,matrix):
    point,interval,all_,final=inference(matrix)
    accuracy=(point[0]>=.85 and point[1]>=.85 and point[2]<=.005 and
              interval[0]>=.85 and interval[1]>=.85 and interval[2]<=.005)
    trial=point[3]>=.05 and interval[3]>0 and point[4]>=.03 and interval[4]>0
    n=inputs["enrolled"]
    return {**inputs,"natural_original_positive":all_["pos"],"natural_original_negative":all_["negative"],"delivered_cues":all_["emitted"],
            "qualified_useful":all_["useful"],"nuisance_negative_windows":all_["false_negative_window"],
            "final_month_original_assignments":final["p_total"]+final["c_total"],
            "all_original_assignments":all_["p_total"]+all_["c_total"],
            "min_original_positive_per_adult":BLOCKS*NATURAL_POS,"min_negative_per_adult":all_["negative"]//n,
            "precision_share":round(point[1],7),"recall_share":round(point[0],7),"false_per_negative_window":round(point[2],7),
            "nuisance_negative_per_100_person_days":round(100*all_["false_negative_window"]/(n*90),5),
            "all_nonuseful_cues_per_100_person_days":round(100*(all_["emitted"]-all_["useful"])/(n*90),5),
            "simultaneous_precision_lower":round(interval[1],7),"simultaneous_recall_lower":round(interval[0],7),
            "simultaneous_false_upper":round(interval[2],7),
            "assigned_service_completions_all_originals":all_["p_done"],"control_completions_all_originals":all_["c_done"],
            "all_window_itt_gain_pp":round(100*point[3],6),"whole_window_joint_lower_pp":round(100*interval[3],6),
            "final_30_itt_gain_pp":round(100*point[4],6),"final_30_joint_lower_pp":round(100*interval[4],6),
            "accuracy_and_burden_pass":accuracy,"persistent_causal_effect_pass":trial,
            "qualifying_context":accuracy and trial and n>=40 and BLOCKS*NATURAL_POS>=20 and all_["negative"]//n>=60
                                 and inputs["paid_ordinary_field_offer"]}


def reach(name,settings,adults,union,authority_ok):
    rng=Random(633929)
    rows,examples=[],[]
    by=defaultdict(lambda:[0,0])
    for person in adults:
        active_draw=rng.random()
        threshold=.49 if person["metro_status"]=="metro" else .39
        missing=settings.get("national_missing") and person["metro_status"]=="nonmetro"
        weeks=5 if settings.get("reach_five_weeks") else 7
        contexts=("schedule",) if settings.get("reach_one_context") else ("schedule","route") if rng.random()<.52 else ("schedule","ordinary_task")
        adult_weeks=[{"case":name,"original_adult":person["adult"],"original_week":i+1,
                      "independently_verified_useful_cue":active_draw<threshold and not missing and i<weeks,
                      "context":contexts[i%len(contexts)]} for i in range(8)]
        used=[r for r in adult_weeks if r["independently_verified_useful_cue"]]
        verified_weeks=len({r["original_week"] for r in used})
        encountered={r["context"] for r in used}
        allowed_here=(int(person["adult"].split("-")[-1])%23!=0)
        verified_private_scope=authority_ok and allowed_here
        active=verified_weeks>=6 and len(encountered)>=2 and encountered<=union and verified_private_scope
        site=by[person["state"],person["site"]]
        weight=float(person["survey_weight"])
        site[0]+=weight
        site[1]+=weight*active
        rows.append({"case":name,"original_adult":person["adult"],"state":person["state"],"site":person["site"],"metro_status":person["metro_status"],
                     "original_weight":weight,"unknown_evidence":bool(missing),"weeks_with_observed_timely_cue":verified_weeks,
                     "original_verified_contexts":"|".join(sorted(encountered)),
                     "affirmed_local_and_third_party_scope":allowed_here,"authorized_private_route":verified_private_scope,
                     "verified_across_two_validated_contexts":active})
        if person["adult"] in ("MA-1-03","MA-1-04","NC-4-12","CO-2-17"):
            examples.extend({**r,"approved_scope_in_this_route":verified_private_scope} for r in adult_weeks)
    strata=defaultdict(list)
    for (state,_),data in sorted(by.items()):
        strata[state].append(data)
    points=[]
    for _ in range(DRAWS):
        selected=[x for groups in strata.values() for x in rng.choices(groups,k=len(groups))]
        points.append(ratio(sum(x[1] for x in selected),sum(x[0] for x in selected)))
    observed=ratio(sum(k[1] for k in by.values()),sum(k[0] for k in by.values()))
    lower=quantile(points,.05)
    coverage=not settings.get("national_missing") and len(strata)>=5
    return rows,examples,{"case":name,"original_adult_count":len(adults),"actual_all_adult_weighted_two_context_reach":round(observed,7),
                 "original_site_weighted_lower95":round(lower,7),"approved_national_coverage":coverage,
                 "privacy_qualified_reach_of_quarter":lower>=.25 and coverage and authority_ok and set(CONTEXTS)<=union}


def alternatives():
    for name,mode,contexts in (("prompt-vendor","explicit_prompt",("schedule","route")),
                               ("rules-vendor","explicit_fixed_timer",("schedule","ordinary_task"))):
        for context in contexts:
            row={"case":"independently_commissioned_explicit_alternative","offer":name,"context":context,
                 "control_owner":name,"operating_locale":"private_and_route" if name=="prompt-vendor" else "work_and_household_routines",
                 "paid_ordinary_field_offer":True,
                 "enrolled":48,"accuracy":mode,"effect":"normal"}
            matrix,_,_=material(row)
            yield summarize(row,matrix)


def replay(adults,ambient):
    runs,validation,trial,privacy,policy,all_reach,reach_stats,decisions,challenges=[],[],[],[],[],[],[],[],[]
    other=list(alternatives())
    alternative_pass=(all(row["qualifying_context"] for row in other) and len({r["control_owner"] for r in other})>=2
                      and len({r["operating_locale"] for r in other})>=2)
    cache={}
    reach_episodes=[]
    for name,settings in scenarios():
        audits,rights=permissions(name,settings)
        privacy.append(rights)
        policy.extend(audits)
        passed=defaultdict(set)
        distinct_settings=set()
        for offer,contexts in OFFERS.items():
            declared=contexts
            if settings.get("remove_context") and offer=="b":
                declared=("schedule","route")
            for context in declared:
                record={"case":name,"offer":offer,"context":context,"control_owner":"network-a" if settings.get("same_owner") else f"network-{offer}",
                        "operating_locale":"one_demo_only" if settings.get("one_setting") else
                        "home_and_neighborhood" if offer=="a" else "work_and_shared_building",
                        "paid_ordinary_field_offer":not (settings.get("second_offer_unpaid") and offer=="b"),
                        "enrolled":38 if settings.get("low_enrollment") and offer=="b" else 48,
                        "accuracy":settings.get("accuracy_by_context",{}).get(context,"normal"),
                        "effect":settings.get("effects_by_context",{}).get(context,"normal")}
                cache_key=tuple(record[k] for k in ("offer","context","enrolled","accuracy","effect","paid_ordinary_field_offer"))
                if cache_key not in cache:
                    originals,outcomes,cues=material(record)
                    cache[cache_key]=(summarize(record,originals),outcomes,cues)
                score,outcomes,cues=cache[cache_key]
                score={**score,**record}
                runs.append(score)
                if score["qualifying_context"]:
                    passed[(offer,record["control_owner"])].add(context)
                    distinct_settings.add(record["operating_locale"])
                if name in ("three_contexts_and_protected_reach","late_habit_fade_despite_positive_overall","apparent_margin_from_cue_openers_only"):
                    trial.extend({**row,"case":name} for row in outcomes)
                if name in ("three_contexts_and_protected_reach","too_many_late_or_post_request_cues",
                            "initial_messages_out_of_brief_scope","repeated_cues_in_real_opportunities"):
                    validation.extend({**row,"case":name} for row in cues)
        union=set().union(*passed.values())
        recurring=(len(passed)>=2 and len(distinct_settings)>=2 and len({owner for _,owner in passed})>=2
                   and bool(set.intersection(*passed.values()))
                   and rights["allowlisted_cue_operation"])
        broad=recurring and len([p for p in passed.values() if len(p)>=2])>=2 and set(CONTEXTS)<=union
        receipts,weeks,reach_case=reach(name,settings,adults,union if broad else set(),rights["private_and_approved_ordinary_reach"])
        reach_stats.append(reach_case)
        if name in ("three_contexts_and_protected_reach","adults_use_only_one_context","national_frame_missing_nonmetro_results","fewer_than_six_weeks_of_reach"):
            all_reach.extend(receipts)
            reach_episodes.extend(weeks)
        if settings.get("challenge_success_only"):
            challenges.append({"case":name,"enrolled":48,"artificial_opportunity_share":.50,"recall_in_challenge":.97,
                               "scope_can_supply_natural_precision":False})
        original_ambient=ambient[settings.get("ambient_source","canon_high")]["ambient_joint"]=="True"
        decisions.append({"case":name,"valid_paid_contexts":"|".join(sorted(union)),"narrow_paid_recurring_effect":recurring,
                          "three_context_paid_effect":broad,"private_offline_narrow":recurring and rights["private_and_offline_narrow_help"],
                          "private_reach_at_least_quarter":broad and reach_case["privacy_qualified_reach_of_quarter"],
                          "independent_e028_national_event":original_ambient,"national_coexistence_not_matching_adults":broad and original_ambient,
                          "same_window_prompted_or_deterministic_service_qualifies":alternative_pass,
                          "ordered_alternative_after_broad_proactive_fails":alternative_pass and not broad})
    return {"qualification":decisions,"offer_context_gates":runs,"accuracy_examples":validation,"assigned_effect_examples":trial,
            "permission_gates":privacy,"permission_originals":policy,"reach_summary":reach_stats,"reach_originals":all_reach,
            "reach_week_examples":reach_episodes,"separate_challenge":challenges,"explicit_alternative":other}
