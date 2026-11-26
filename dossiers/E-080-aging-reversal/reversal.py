"""Verify distinct restored function, mechanism evidence and routine course delivery."""

from math import sqrt, floor
from statistics import NormalDist


def clinical(plan, config, time, timing_input):
    domains=config["outcomes"]
    observations=plan["observed_years"]
    reps=2 if plan["independent"] else 1
    decision_margin=config["functional_margin"]
    all_data, trial_data=[],[]
    normal=NormalDist()
    z=normal.inv_cdf(1-.05/(len(domains)*2*observations))
    one=normal.inv_cdf(.95)
    function_gates={2:[],3:[],5:[]}
    scope_gates={2:[],3:[],5:[]}
    normative=[]
    for replica in range(reps):
        n=plan["n"]-180*replica
        sd=plan["sd"]*(1+.07*replica)
        last=[]
        for j,(label,series) in enumerate(zip(domains,(plan["physical"],plan["cognition"],plan["organ"]),strict=True)):
            for y in range(observations):
                control=plan["control"][y]+.006*replica
                gain=series[y]-.008*replica
                base_low=gain-z*sd/sqrt(n)
                matched_low=gain-control-z*sd*sqrt(2/n)
                pass_y=base_low>=decision_margin and matched_low>=decision_margin
                row={"replication":replica+1,"n_per_arm":n,"system":label,"year":y+1,
                     "gain_above_pretreatment":round(gain,6),"matched_control_gain":round(control,6),
                     "lower_gain_vs_pretreatment":round(base_low,6),"lower_gain_vs_best_care":round(matched_low,6),"functional_gate":pass_y}
                all_data.append(row)
                if y==2:
                    last.append(row)
                    if plan.get("normative_gradient"):
                        normative.append(min(base_low,matched_low)/plan["normative_gradient"][j])
        first_arm=all_data[-observations*len(domains):]
        pc,pt=plan["harm"]
        dc,dt=plan["morbidity"]
        safety_upper=pt-pc+one*sqrt((pt*(1-pt)+pc*(1-pc))/n)
        morbidity_upper=dt-dc+one*sqrt((dt*(1-dt)+dc*(1-dc))/n)
        status=safety_upper<=config["serious_harm_margin"] and morbidity_upper<=config["morbidity_noninferiority_margin"]
        for horizon in function_gates:
            usable=observations>=horizon and status
            passed=[r for r in first_arm if r["year"]<=horizon and r["functional_gate"]]
            function_gates[horizon].append(usable and len(passed)==len(domains)*horizon)
            scope_gates[horizon].append({domain for domain in domains
                                         if usable and sum(r["system"]==domain for r in passed)==horizon})
        trial_data.append({"trial":replica+1,"n_per_arm":n,"observed_years":observations,
                           "serious_excess_upper":round(safety_upper,7),"morbidity_excess_upper":round(morbidity_upper,7),
                           "clinical_safety_gate":status,
                           "last_3yr_domains_meeting_margins":sum(r["functional_gate"] for r in last)})
    prefit=plan["ordinary_aging_scope"] and plan["baseline_decline_verified"]
    valid=plan["retention_validated"] and plan["matched_care"]
    year_gates={}
    for horizon, scores in function_gates.items():
        horizon_date=time({**timing_input,"observe":12*horizon},config["as_of"])
        if not prefit or reps<2 or observations<horizon or not horizon_date["clinical_calendar_met"]:
            gate="below"
        elif not valid:
            gate="unresolved"
        else:
            gate="passes" if all(scores) else "below"
        year_gates[horizon]=gate
    restoration=year_gates[3]
    timely=time({**timing_input,"observe":36},config["as_of"])["clinical_calendar_met"]
    local=plan.get("new_local_indication",False) and valid and reps>=2 and timely and all(
        "independent_organ_function" in s for s in scope_gates[3])
    incumbent=plan["conventional_path"] and valid and reps>=2 and timely and all("physical_function" in s for s in scope_gates[3])
    d246="passes" if restoration=="passes" and plan["mechanism"] and plan.get("causal_tissues",0)>=3 else "unresolved" if restoration=="passes" else "below"
    age_equiv="passes" if restoration=="passes" and normative and min(normative)>=5 else "unresolved" if restoration=="passes" and not normative else "below"
    return {
        "systemic_three_year":restoration,"systemic_two_year_sensitivity":year_gates[2],"systemic_five_year_sensitivity":year_gates[5],
        "local_clinical_criterion":local,"conventional_clinical_criterion":incumbent,
        "gene_regulation_causal_variant":d246,"five_year_age_equivalent_variant":age_equiv,
        "minimum_conservative_years_equivalent":round(min(normative),6) if normative else "",
    },all_data,trial_data


def delivery(plan, time, cutoff, *, daily):
    months=min(plan["months"],time["months_for_completed_access_until_cutoff"])
    allowed=max(0,months-plan["lag"])
    nsites=plan["sites"]
    rows=[]
    remaining_stock=plan["clinical_stock"]
    for i in range(nsites):
        group=i%plan["groups"]
        state=i%plan["states"]
        share=round(plan["clinical_stock"]/nsites) if i<nsites-1 else remaining_stock
        remaining_stock-=share
        days_per_month=20
        start_total=min(share,floor(daily*days_per_month*months*plan["demand"]))
        qualified_early=min(start_total,floor(daily*days_per_month*allowed*plan["demand"]))
        in_trials=round(start_total*plan["trial_fraction"])
        ordinary=start_total-in_trials
        early_ordinary=min(ordinary,floor(qualified_early*(1-plan["trial_fraction"])))
        eligible=floor(early_ordinary*plan["yield"])
        national_unique=floor(eligible*(1-plan["duplicate_fraction"]))
        first=round(national_unique*plan["route_mix"][0])
        second=round(national_unique*plan["route_mix"][1])
        queued=national_unique-first-second
        queue_delivered=queued if plan.get("queue_funded",True) else 0
        ordinary_funded=ordinary if plan.get("queue_funded",True) else floor(ordinary*(1-plan["route_mix"][2]))
        rows.append({
            "site":f"site_{i+1:02}","provider_group":f"group_{group+1:02}","state_code":f"state_{state+1}",
            "start_window_months":months,"start_months_contributing_completed_courses":allowed,"offered_start_slots_per_day":daily,
            "candidate_stock":share,"all_total_starts":start_total,"trial_starts_excluded":in_trials,
            "ordinary_funded_starts":ordinary_funded,"duplicates_removed_before_funding":eligible-national_unique,
            "premium_completed":first,"private_covered_completed":second,"funded_queue_completed":queue_delivered,
            "unfunded_queue_candidates":queued-queue_delivered,"deduplicated_completed_courses":first+second+queue_delivered,
            "cutoff":cutoff,
        })
    return rows


def service(plan, time, config):
    n=plan["daily_patient_slots"]
    if plan.get("completion_target") and time["months_for_completed_access_until_cutoff"]>=plan["months"]:
        for option in range(1,n+1):
            tally=sum(r["deduplicated_completed_courses"] for r in delivery(plan,time,config["as_of"],daily=option))
            if tally>=plan["completion_target"]:
                n=option
                break
    sites=delivery(plan,time,config["as_of"],daily=n)
    total=sum(r["deduplicated_completed_courses"] for r in sites)
    states={r["state_code"] for r in sites if r["deduplicated_completed_courses"]}
    groups={r["provider_group"] for r in sites if r["deduplicated_completed_courses"]}
    independent_scope=len(states)>=2 and len(groups)>=3
    report={
        "within_window_months":sites[0]["start_window_months"],"sites_with_completed_service":sum(bool(r["deduplicated_completed_courses"]) for r in sites),
        "unaffiliated_provider_groups":len(groups),"distinct_states":len(states),"deduplicated_completed":total,"offered_daily_slots_per_site":n,
        "passes_100_courses_sensitivity":independent_scope and total>=100,"passes_1000_courses":independent_scope and total>=1000,
        "passes_10000_courses_sensitivity":independent_scope and total>=10000,
    }
    for key in ("premium_completed","private_covered_completed","funded_queue_completed","ordinary_funded_starts","trial_starts_excluded"):
        report[key]=sum(r[key] for r in sites)
    return report,sites
