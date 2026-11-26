"""Indication-specific clinical evidence and mutually shared course capacity."""

from collections import defaultdict
from math import floor


def clinical_status(source, cutoff):
    n=source["initial"]
    explained=n-source["confirmed"]-source["deaths"]-source["missing"]
    if explained<0:
        raise ValueError("Initial eligible patients are not fully reconciled")
    lower=(source["confirmed"]-source["fragile"])/n
    upper=(source["confirmed"]+source["missing"])/n
    ready=int(source["last_treated"][:4])+5
    endpoint=f"{ready:04d}{source['last_treated'][4:]}"
    if not source["lawful"] or source["safety"]=="below" or endpoint>cutoff or upper<.60:
        gate="below"
    elif not source["independent"] or source["safety"]!="passes" or lower<.60:
        gate="unresolved"
    else:
        gate="passes"
    return {
        "initially_treated":n,"verified_joint_five_year_success":source["confirmed"],"observed_deaths":source["deaths"],
        "known_other_failures":explained,"missing_surveillance":source["missing"],"adverse_reclassification_allowance":source["fragile"],
        "durable_lower":round(lower,8),"durable_upper":round(upper,8),"last_full_five_year_visit":endpoint,
        "independent_evidence":source["independent"],"lawful_clinical_channel":source["lawful"],"harm_status":source["safety"],
        "clinical_gate":gate,
    }


def course_path(name, plan, config, scale):
    sites=config["indications"]
    historical={k:v["historical_stock"] for k,v in sites.items()}
    actual=dict(historical)
    ever=dict(historical)
    years=[]
    for i in range(config["finance"]["years"]):
        year=config["first_year"]+i
        ramp=(.43,.61,.82,.98,1.11,1.26,1.37,1.45,1.52,1.59)[i]
        demands={}
        cohorts={}
        for k,p in sites.items():
            d={**config["evidence_profiles"][k],**plan.get("overrides",{}).get(k,{})}
            cohorts[k]=d
            slots=floor(p["annual_slots"]*scale*ramp*plan["budget_factor"])
            untreated=max(0,round(p["eligible"]*plan.get("narrow_fraction",1))-ever[k])
            demands[k]=min(slots,floor(untreated*p["annual_seek"])) if d["lawful"] and year>=plan["arrival_year"] else 0
        totals=defaultdict(int)
        for k,n in demands.items():
            totals[sites[k]["group"]]+=n
        for k,p in sites.items():
            cluster=p["group"]
            cap=floor(config["capacity"][cluster]*scale*ramp*plan.get("group_factors",{}).get(cluster,1))
            allocated=demands[k] if demands[k]==0 or totals[cluster]<=cap else floor(cap*demands[k]/totals[cluster])
            prior=actual[k]
            retained=floor(prior*plan["annual_retention"])
            actual[k]=retained+allocated
            ever[k]+=allocated
            certified=floor(actual[k]*(1-plan["record_missing"]))
            clinical=clinical_status(cohorts[k],config["cutoff"])
            # Known losses already left the retained stock; uncertain alive records remain bounded.
            years.append({"case":name,"year":year,"indication":k,"clinical_group":cluster,"group_aggregate_course_cap":cap,
                          "frozen_comparable_eligible_denominator":p["eligible"],"wider_diagnosed_denominator":p["diagnosed"],
                          "narrow_route_sensitivity_denominator":round(p["eligible"]*plan.get("narrow_fraction",1)),
                          "funded_authorized_course_demand":demands[k],"unique_new_completions":allocated,
                          "stock_at_open":prior,"known_losses_or_exits":prior-retained,
                          "possible_retained_stock":actual[k],"documented_lower_stock":certified,
                          "gross_distinct_ever_completed":ever[k],
                          "stock_lower_share":round(certified/p["eligible"],8),"stock_upper_share":round(actual[k]/p["eligible"],8),
                          "stock_lower_share_diagnosed":round(certified/p["diagnosed"],8),
                          "clinical_gate":clinical["clinical_gate"]})
    return years


def gate_stock(situation, threshold):
    if situation["clinical_gate"]=="below" or situation["stock_upper_share"]<threshold:
        return "below"
    if situation["clinical_gate"]=="passes" and situation["stock_lower_share"]>=threshold:
        return "passes"
    return "unresolved"


def portfolio(plan, scenario_config, scale):
    rows=course_path("",plan,scenario_config,scale)
    goals=[r for r in rows if r["year"]==2036]
    return sum(r["clinical_gate"]=="passes" and r["stock_lower_share"]>=plan["target_penetration"] for r in goals)


def backsolve(plan,config):
    low,high=0,round(plan["scale"]*1000)
    if portfolio(plan,config,high/1000)<5:
        raise ValueError("The declared capacity range cannot reach five target indications")
    while high-low>1:
        mid=(low+high)//2
        if portfolio(plan,config,mid/1000)>=5:
            high=mid
        else:
            low=mid
    return high/1000


def summarize(name,plan,config,scale,cohorts):
    rows=[r for r in cohorts if r["year"]==2036]
    counts={}
    for cutoff,key in ((.10,"ten_percent"),(.20,"twenty_percent"),(.40,"forty_percent")):
        tested=[gate_stock(r,cutoff) for r in rows]
        confirmed=tested.count("passes")
        possible=confirmed+tested.count("unresolved")
        counts[f"confirmed_indications_{key}"]=confirmed
        counts[f"possible_indications_{key}"]=possible
    high=counts["confirmed_indications_twenty_percent"]
    possible=counts["possible_indications_twenty_percent"]
    qualified=sum(r["clinical_gate"]=="passes" for r in rows)
    return {"case":name,"capacity_multiplier":scale,"clinical_only_passes":qualified,**counts,
            "clinical_and_stock_four_indication_gate":"passes" if high>=4 else "unresolved" if possible>=4 else "below",
            "stock_twenty_percent_two_indication_gate":high>=2,"stock_twenty_percent_six_indication_gate":high>=6,
            "2036_total_unique_completions":sum(r["unique_new_completions"] for r in rows),
            "total_documented_stock_all_indications":sum(r["documented_lower_stock"] for r in rows)}
