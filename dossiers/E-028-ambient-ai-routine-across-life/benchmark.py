"""Synthetic original eight-week diary, cohort and continuity acceptance for E-028."""

from collections import Counter, defaultdict
from math import ceil
from random import Random

DOMAINS=("home","work","public")
PUBLIC=("mobility","civic","retail","community")
THRESHOLDS={"home":.50,"work":.50,"public":.30,"continuity":.25}
STATES={
    "MA":("northeast",.75),"NY":("northeast",1.30),"PA":("northeast",1.05),
    "MI":("midwest",1.02),"OH":("midwest",1.06),"MN":("midwest",.78),
    "GA":("south",1.04),"NC":("south",1.00),"TX":("south",1.38),
    "CO":("west",.73),"WA":("west",.85),"CA":("west",1.45),
}
DRAWS=1400


def profiles():
    high={"adoption":(.87,.89,.67),"prompted":(.63,.65,.40),"continuity":.86,"intense":.74}
    yield "baseline",{"adoption":(.42,.48,.23),"prompted":(.62,.64,.39),"continuity":.58,"intense":.30}
    yield "central",{"adoption":(.58,.62,.35),"prompted":(.65,.68,.42),"continuity":.71,"intense":.38}
    yield "canon_high",high
    yield "same_people_use_but_no_credential_reaches_public",{**high,"break_link":"public_absent"}
    yield "same_people_revoked_second_receiver",{**high,"break_link":"public_revoked"}
    yield "same_people_public_used_a_stale_field",{**high,"break_link":"stale_version"}
    yield "wrong_subject_and_shared_vendor",{**high,"break_link":"wrong_and_single_owner"}
    yield "all_devices_enabled_shallow_chat",{**high,"passive":"fresh_prompt"}
    yield "hidden_ranking_no_active_result",{**high,"passive":"invisible_ranking"}
    yield "no_authorized_prior_state",{**high,"passive":"unauthorized"}
    yield "high_overall_work_workflow_is_only_one_type",{**high,"work_one_type":True}
    yield "one_public_type_only",{**high,"one_public_type":True}
    yield "repeated_public_booking_cannot_be_two_events",{**high,"public_repeat":True}
    yield "two_public_types_same_day",{**high,"public_same_day":True}
    yield "common_owner_controls_public_vendors",{**high,"public_one_owner":True}
    yield "high_adoption_nonmetro_original_sites_missing",{**high,"no_rural":True}
    yield "missingness_straddles_national_gate",{**high,"missing_rate":.47}
    yield "separate_populations_cannot_join",{**high,"split_frame":True}
    yield "public_threshold_only",{**high,"adoption":(.86,.88,.42),"intense":.39}
    yield "manual_public_referral_no_completed_result",{**high,"public_referral_only":True}


def frame():
    rng=Random(22390)
    details=Random(89203)
    out=[]
    for state,(region,state_weight) in STATES.items():
        for site in range(6):
            site_bias=rng.uniform(-.07,.07)
            geography="metro" if site<3 else "nonmetro"
            quality="established" if site%2 else "ordinary_constraints"
            for i in range(30):
                age=rng.choices(("18_34","35_49","50_64","65_plus"),(.26,.24,.22,.28))[0]
                disability=rng.random()<(.29 if age=="65_plus" else .13)
                employed=rng.random()<{"18_34":.74,"35_49":.79,"50_64":.72,"65_plus":.22}[age]
                schedule=rng.choices(("regular","short_week","leave"),(.938,.047,.015))[0] if employed else "not_employed"
                income="lower_half" if rng.random()<(.61 if geography=="nonmetro" else .43) else "higher_half"
                connection=rng.choices(("home_broadband","smartphone_only","offline_or_shared"),(.78,.16,.06))[0]
                common=rng.random()
                k=f"{state}-{site+1}-{i+1:02}"
                out.append({"adult":k,"state":state,"region":region,"site":f"{state}-{site+1}",
                            "metro_status":geography,"provider_grade":quality,"age":age,"disability":disability,
                            "income_band":income,"connection":connection,"worker":employed,"work_schedule":schedule,
                            "housing":details.choices(("owner","renter","other_or_shared"),(.57,.33,.10))[0],
                            "caregiver":details.random()<.28,
                            "owns_dedicated_home_device":details.random()<(.27 if connection!="home_broadband" else .55),
                            "has_public_service_account":details.random()<.71,
                            "employment_type":rng.choices(("employee","self_employed","contract_or_field"),(.72,.13,.15))[0]
                            if employed else "none",
                            "survey_weight":round(state_weight*(.90+.41*rng.random())*(.53 if geography=="nonmetro" else 1.12),6),
                            "site_bias":site_bias,"common":common,"access_draws":tuple(rng.random() for _ in DOMAINS),
                            "other_draws":tuple(rng.random() for _ in DOMAINS),
                            "missing":rng.random(),"continuation_draw":rng.random(),"intensity_draw":rng.random(),
                            "public_type_offset":rng.randrange(len(PUBLIC))})
    return out


def participation(person,draw,threshold):
    friction=(.10 if person["connection"]=="offline_or_shared" else .03 if person["connection"]=="smartphone_only" else 0)
    friction+=.032 if person["age"]=="65_plus" else 0
    friction+=.020 if person["income_band"]=="lower_half" else 0
    linked=.42*person["common"]+.58*draw
    # Strike the intended marginal with a mixture that includes common propensity.
    adjusted=.13+.74*threshold+person["site_bias"]-friction
    return linked<adjusted


def events(person,domain,level,route,profile):
    offset=person["public_type_offset"]
    intensive=person["intensity_draw"]<profile["intense"]
    cadence=person["work_schedule"]
    if domain=="work" and not person["worker"]:
        return
    if domain=="work" and cadence=="leave":
        return
    if domain=="public":
        days=[5,26,40] if level else [5]
        if profile.get("public_same_day") and route=="ambient":
            days=[5]*len(days)
    else:
        week_days=3 if domain=="home" else 2
        if domain=="work" and cadence=="short_week":
            week_days=1
        weeks=7 if level else 3
        days=[7*w+2*d for w in range(weeks) for d in range(week_days)]
    mode=profile.get("passive","established_context") if route=="ambient" else "fresh_prompt_or_fixed_rule"
    for count,day in enumerate(days):
        for n in range(3 if intensive else 1):
            if domain=="public":
                ix=offset if profile.get("one_public_type") and route=="ambient" else (offset+count)%len(PUBLIC)
                service=PUBLIC[ix]
            elif domain=="work":
                service=("schedule_handoff","approved_procedure")[
                    0 if profile.get("work_one_type") and route=="ambient" else (count+n)%2]
            else:
                service=("home_coordination","environment_access")[(count+n)%2]
            encounter=f"{person['adult']}-{route}-{domain}-{day}-{count}-{n}"
            if domain=="public" and route=="ambient" and profile.get("public_repeat"):
                encounter=f"{person['adult']}-{route}-{domain}-one-booking"
            yield {"encounter":encounter,"domain":domain,"day":day,"week":day//7+1,"task_type":service,"route":route,
                   "state_prepared_before_exchange":mode=="established_context",
                   "same_task_with_no_fresh_restatement":mode=="established_context",
                   "operating_reason":mode,
                   "user_allowed_use":mode!="unauthorized",
                   "outcome_usable_and_observed":mode!="invisible_ranking" and not (route=="ambient" and domain=="public" and profile.get("public_referral_only")),
                   "independent_receipt":True,
                   "within_original_window":True,"working_day_required_and_ok":True,
                   "operator":f"{service}-owner-{1+(offset+count+n)%2 if not (route=='ambient' and profile.get('public_one_owner')) else 1}",
                   "actor_age_and_location_scope_correct":True}
    if level:
        failure_type="mobility" if domain=="public" else "environment_access" if domain=="home" else "schedule_handoff"
        for suffix,reason,permission,outcome in (
            ("decline","refused_task",False,False),("late","late_result",True,False),("wrong","wrong_context",True,False)):
            yield {"encounter":f"{person['adult']}-{route}-{domain}-{suffix}","domain":domain,"day":49,"week":8,
                   "task_type":failure_type,"route":route,"state_prepared_before_exchange":True,
                   "same_task_with_no_fresh_restatement":True,"operating_reason":reason,"user_allowed_use":permission,
                   "outcome_usable_and_observed":outcome,"independent_receipt":True,"within_original_window":suffix!="late",
                   "working_day_required_and_ok":True,"operator":f"{failure_type}-owner-1",
                   "actor_age_and_location_scope_correct":suffix!="wrong"}


def score_events(records,route,short_schedule=False):
    visited=set()
    valid=[]
    for r in records:
        scope=(r["within_original_window"] and r["actor_age_and_location_scope_correct"] and r["user_allowed_use"] and
               r["outcome_usable_and_observed"] and r["independent_receipt"] and r["working_day_required_and_ok"])
        right_mode=(r["state_prepared_before_exchange"] and r["same_task_with_no_fresh_restatement"] and
                    r["operating_reason"]=="established_context") if route=="ambient" else r["operating_reason"]=="fresh_prompt_or_fixed_rule"
        ok=scope and right_mode and r["encounter"] not in visited
        visited.add(r["encounter"])
        if ok:
            valid.append(r)
    if not records:
        return False,False,False,valid
    by_day=Counter(r["day"] for r in valid)
    by_week=Counter(day//7+1 for day in by_day)
    domain=records[0]["domain"]
    quota=3 if domain=="home" else 2
    task_types={r["task_type"] for r in valid}
    enough_types=len(task_types)>=2
    if domain=="public":
        core=any(a["day"]!=b["day"] and a["task_type"]!=b["task_type"] for a in valid for b in valid) if enough_types else False
    else:
        core=enough_types and sum(n>=quota for n in by_week.values())>=6
    intense=core and sum(n>=3 for n in by_day.values())*2>=len(by_day)
    matched_short=short_schedule and enough_types and len(by_week)>=6
    return core,intense,matched_short,valid


def continuation(person,wins,verified,profile):
    qualified=person["worker"] and all(wins.values()) and person["continuation_draw"]<profile["continuity"]
    if not qualified:
        return False,None
    issue=profile.get("break_link")
    receivers={
        "home":person["adult"],
        "work":person["adult"] if issue!="wrong_and_single_owner" else f"guest-of-{person['adult']}",
        "public":person["adult"],
    }
    permission={"home":True,"work":True,"public":issue!="public_revoked"}
    trace={d:verified[d][0]["encounter"] for d in DOMAINS}
    if issue=="public_absent":
        trace.pop("public")
    controls=("owner_home", "provider_civic") if issue!="wrong_and_single_owner" else ("owner_home","owner_home")
    same_version=issue!="stale_version"
    valid=(all(v==person["adult"] for v in receivers.values()) and all(permission.values())
           and set(trace)==set(DOMAINS) and len(set(controls))>=2 and same_version)
    return valid,{"adult":person["adult"],"same_actor":all(v==person["adult"] for v in receivers.values()),
                  "holder_field":"opted_in_large_print_preference","pref_approved_at_work":permission["work"],
                  "pref_approved_at_public":permission["public"],"distinct_ecosystem_controls":len(set(controls)),
                  "current_version_used_at_every_receiver":same_version,
                  "home_result_receipt":trace.get("home"),"work_result_receipt":trace.get("work"),"public_result_receipt":trace.get("public"),
                  "independent_exact_useful_continuity":valid}


def outcomes(name,profile,people):
    panel,samples,links=[],[],[]
    owner_ledger=defaultdict(set)
    site_ledger=defaultdict(set)
    for p in people:
        unknown=(profile.get("no_rural") and p["metro_status"]=="nonmetro") or p["missing"]<profile.get("missing_rate",0)
        wins,volume,verified={}, {}, {}
        prompt_wins={}
        work_short=False
        for i,domain in enumerate(DOMAINS):
            for route,parameters,draws in (("ambient","adoption","access_draws"),("prompted","prompted","other_draws")):
                allocated=participation(p,p[draws][i],profile[parameters][i])
                raw=list(events(p,domain,allocated,route,profile)) if not unknown else []
                success,intense,short,records=score_events(raw,route,short_schedule=p["work_schedule"]=="short_week")
                if route=="ambient":
                    wins[domain],volume[domain],verified[domain]=success,intense,records
                    if domain=="work":
                        work_short=short
                else:
                    prompt_wins[domain]=success
                # A known refusal or nonuse still supplies evidence from the
                # original geography and population. An unknown diary does not.
                if not unknown and (domain!="work" or p["worker"]):
                    site_ledger[route,domain,p["state"]].add((p["metro_status"],p["provider_grade"]))
                if domain=="public":
                    for v in raw:
                        if v["independent_receipt"] and v["operating_reason"] not in ("refused_task","late_result","wrong_context"):
                            owner_ledger[route,v["task_type"]].add(v["operator"])
                if p["adult"] in ("MA-1-03","NC-4-12","CO-2-17") and route=="ambient":
                    samples.extend({"case":name,"adult":p["adult"],**r} for r in raw)
        joined,trace=continuation(p,wins,verified,profile)
        if trace:
            links.append({"case":name,**trace})
        base={k:p[k] for k in ("adult","state","region","site","metro_status","provider_grade","age","disability",
                              "income_band","connection","worker","work_schedule","employment_type","survey_weight",
                              "housing","caregiver","owns_dedicated_home_device","has_public_service_account")}
        panel.append({"case":name,**base,"same_original_person_frame":not profile.get("split_frame"),"unknown_observations":bool(unknown),
                      **{f"ambient_{d}":wins[d] for d in DOMAINS},**{f"prompted_{d}":prompt_wins[d] for d in DOMAINS},
                      **{f"intense_{d}":volume[d] for d in DOMAINS},"short_schedule_cadence_alternate":work_short,
                      "same_adult_routine_all_three":p["worker"] and all(wins.values()),"continuity":joined,
                      **{f"independently_recorded_ambient_days_{d}":len({r["day"] for r in verified[d]}) for d in DOMAINS}})
    coverage=[]
    for route in ("ambient","prompted"):
        blocked_types=[t for t in PUBLIC if 0<len(owner_ledger[route,t])<2]
        for d in DOMAINS:
            states={key[2]:seen for key,seen in site_ledger.items() if key[:2]==(route,d)}
            original_nonmetro=sum(any(g=="nonmetro" for g,_ in a) for a in states.values())
            all_grades={h for readings in states.values() for _,h in readings}
            total=len(states)
            qualifying=total>=5 and original_nonmetro>=5 and len(all_grades)==2 and (d!="public" or not blocked_types)
            coverage.append({"case":name,"route":route,"domain":d,"states_in_observed_frame":total,
                             "states_with_real_nonmetro_observations":original_nonmetro,
                             "two_predeclared_provider_grades_included":len(all_grades)==2,
                             "public_types_under_two_independent_owners":"|".join(blocked_types) if d=="public" else "",
                             "evidence_coverage_pass":qualifying})
    return panel,coverage,links,samples


MEASURES=tuple((f"{mode}_{d}",d,f"{mode}_{d}") for mode in ("ambient","prompted") for d in DOMAINS)+(
    ("continuity","work","continuity"),)+tuple((f"intense_{d}",d,f"intense_{d}") for d in DOMAINS)


def weights_panel(panel):
    cluster=defaultdict(lambda:[0.]*(len(MEASURES)*4))
    for r in panel:
        w=r["survey_weight"]
        assigned=cluster[r["state"],r["site"]]
        for i,(label,domain,column) in enumerate(MEASURES):
            if domain=="work" and not r["worker"]:
                continue
            if label.startswith("intense") and not (r[f"ambient_{domain}"] or r["unknown_observations"]):
                continue
            slot=i*4
            assigned[slot]+=w
            assigned[slot+1]+=w*int(r[column])
            assigned[slot+2]+=w*int(r["unknown_observations"])
            assigned[slot+3]+=1
    strata=defaultdict(list)
    for (state,_),values in sorted(cluster.items()):
        strata[state].append(values)
    return strata


def sample_ratios(rows):
    measures=list(map(sum,zip(*rows)))
    for i in range(0,len(measures),4):
        weight,positive,unknown,count=measures[i:i+4]
        # Unknown evidence stays in the original denominator. Its extreme
        # assumption is applied only to the upper sensitivity.
        yield (positive/weight,(positive+unknown)/weight,count,unknown/weight) if weight else (0,0,0,0)


def inference(name,panel):
    strata=weights_panel(panel)
    rng=Random(612329)
    all_rows=[a for blocks in strata.values() for a in blocks]
    point=list(sample_ratios(all_rows))
    draws=[[] for _ in MEASURES]
    for _ in range(DRAWS):
        selected=[a for blocks in strata.values() for a in rng.choices(blocks,k=len(blocks))]
        for slot,trial in enumerate(sample_ratios(selected)):
            draws[slot].append(trial[:2])
    for (metric,domain,_),observed,series in zip(MEASURES,point,draws):
        alpha=.05 if metric=="continuity" else .05/3
        lower=sorted(v[0] for v in series)[ceil(alpha*len(series))-1]
        upper=sorted(v[1] for v in series)[ceil((1-alpha)*len(series))-1]
        bar=.50 if metric.startswith("intense") else THRESHOLDS[metric] if metric=="continuity" else THRESHOLDS[domain]
        lower_pass=lower>=bar
        population="employed_adults" if domain=="work" else "all_adults"
        if metric.startswith("intense"):
            population=f"{domain}_qualified_and_unknown_{population}"
        yield {"case":name,"metric":metric,"population_frame":population,
               "original_people":int(observed[2]),"weighted_confirmed_share":round(observed[0],7),
               "weighted_upper_if_unknown_qualifies":round(observed[1],7),"original_unknown_share":round(observed[3],7),
               "required_share":bar,"lower_bound_confirmed":round(lower,7),"upper_bound_missingness_stress":round(upper,7),
               "lower_pass":lower_pass,"identified_below_threshold":upper<bar}


def decide(name,profile,results,category):
    lookup={r["metric"]:r for r in results}
    scopes={f"{r['route']}_{r['domain']}":r["evidence_coverage_pass"] for r in category}
    flags={}
    for mode in ("ambient","prompted"):
        keys=[f"{mode}_{d}" for d in DOMAINS]
        known=not profile.get("split_frame") and all(scopes[k] for k in keys)
        clears=known and all(lookup[k]["lower_pass"] for k in keys)
        fails=known and any(lookup[k]["identified_below_threshold"] for k in keys)
        flags[mode]="qualified" if clears else "below_threshold" if fails else "unresolved"
    joint=flags["ambient"]=="qualified"
    public_half=joint and lookup["ambient_public"]["lower_bound_confirmed"]>=.5
    continuity=joint and lookup["continuity"]["lower_pass"]
    intensity=joint and all(lookup[f"intense_{d}"]["lower_pass"] for d in DOMAINS)
    return {"case":name,"same_original_person_frame":not profile.get("split_frame"),"ambient_national_status":flags["ambient"],
            "prompted_national_status":flags["prompted"],"ambient_joint":joint,"ambient_with_public_half":public_half,
            "intensity_majority_among_each_qualified_population":intensity,"joint_and_useful_same_adult_continuity":continuity,
            "prompted_ordered_when_ambient_below":flags["ambient"]=="below_threshold" and flags["prompted"]=="qualified",
            "prompted_independently_qualifies_while_ambient_unresolved":flags["ambient"]=="unresolved" and flags["prompted"]=="qualified"}


def subgroup(panel):
    for field in ("age","disability","metro_status","income_band","connection","employment_type","work_schedule","region",
                  "housing","caregiver","owns_dedicated_home_device","has_public_service_account"):
        groups=defaultdict(list)
        for r in panel:
            groups[r[field]].append(r)
        for level,rows in groups.items():
            for d in DOMAINS:
                scope=[r for r in rows if d!="work" or r["worker"]]
                w=sum(r["survey_weight"] for r in scope)
                if w:
                    yield {"case":rows[0]["case"],"group":field,"level":level,"domain":d,"original_adults":len(scope),
                           "weighted_confirmed_use":round(sum(r["survey_weight"] for r in scope if r[f"ambient_{d}"])/w,7),
                           "weighted_observation_unknown":round(sum(r["survey_weight"] for r in scope if r["unknown_observations"])/w,7),
                           "weighted_short_schedule_alternate":round(sum(r["survey_weight"] for r in scope if r["short_schedule_cadence_alternate"])/w,7)
                           if d=="work" and field=="work_schedule" else ""}


def replay():
    people=frame()
    scores,qualifications,coverage,people_examples,cases,receipts,equity=[],[],[],[],[],[],[]
    for name,profile in profiles():
        panel,support,links,episodes=outcomes(name,profile,people)
        result=list(inference(name,panel))
        scores.extend(result)
        qualifications.append(decide(name,profile,result,support))
        coverage.extend(support)
        if name in ("baseline","central","canon_high","missingness_straddles_national_gate"):
            people_examples.extend(panel)
            equity.extend(subgroup(panel))
        if name in ("canon_high","same_people_revoked_second_receiver","same_people_public_used_a_stale_field",
                    "same_people_use_but_no_credential_reaches_public","wrong_subject_and_shared_vendor"):
            receipts.extend(links)
        if name not in ("baseline","central"):
            cases.extend(episodes)
    return {"qualification":qualifications,"survey_bounds":scores,"provider_coverage":coverage,"diary_panels":people_examples,
            "episode_examples":cases,"continuity_receipts":receipts,"subgroup_results":equity}
