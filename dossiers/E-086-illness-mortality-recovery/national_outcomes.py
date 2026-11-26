"""Like-for-like setting links, age-standardized mortality and recovery intervals."""

from math import ceil, exp, inf, sqrt
from random import Random
from statistics import median


def causes(plan, config):
    return sum(share*reduction*plan["cause_scale"] for name,(share,reduction) in config["cause_effect"].items()
               if "limited_causes" not in plan or name in plan["limited_causes"])


def high_coverage(plan,config):
    for i in range(1001):
        threshold=config["mortality_2023_2024"]*(1-i/1000*causes(plan,config))
        if threshold<=plan["mortality_target"]:
            return i/1000
    raise ValueError("Cause-specific magnitude does not reach the planning target")


def national(name, plan, config):
    base_m=config["mortality_2023_2024"]
    base_i=config["illness_proxy_2023_2024"]
    score_m=min(350,base_m*.50)
    score_i=min(3000,base_i*.50)
    multiplier=1-plan["effect_coverage"]*causes(plan,config)
    age_rates=[]
    normal_m=sum(f[0]*f[2] for f in config["age"].values())
    normal_i=sum(f[0]*f[3] for f in config["age"].values())
    actual_normal=sum(f[1] for f in config["age"].values())
    for ages,(standard,actual,mort,ill) in config["age"].items():
        first_m=mort*base_m/normal_m
        last_m=first_m*multiplier
        initial_acute=ill*base_i/normal_i
        expected=initial_acute*plan["illness_ratio"]
        home=expected*plan["home_fraction"]
        hospital=expected-home
        transfer=expected*.048
        observed_home=home*(1-plan.get("unlinked_home",0))
        linked=hospital+observed_home
        age_rates.append({"case":name,"age":ages,"year_2000_standard_share":standard,
                          "planning_population_share":round(actual/actual_normal,9),
                          "mortality_baseline_per_100k":round(first_m,7),"mortality_end_per_100k":round(last_m,7),
                          "illness_matched_baseline_per_100k":round(initial_acute,7),"hospital_end_episodes":round(hospital,7),
                          "home_end_episodes":round(observed_home,7),"extra_raw_transfer_records":round(transfer,7),
                          "unobserved_possible_home_episodes":round(home-observed_home,7),"raw_linkable_acute_record_rows_per_100k":round(linked+transfer,7),
                          "matched_acute_end_records_per_100k":round(linked,7)})
    weighted=lambda key,weight:sum(r[key]*r[weight] for r in age_rates)
    mortality=weighted("mortality_end_per_100k","year_2000_standard_share")
    acute=weighted("matched_acute_end_records_per_100k","year_2000_standard_share")
    missing=weighted("unobserved_possible_home_episodes","year_2000_standard_share")
    death_limit=plan.get("mortality_uncertainty",3.5)
    morbidity_limit=plan.get("morbidity_uncertainty",68)
    corroborates=plan["serious_fixed_case_ratio"]+.025<1 and plan["ed_ratio"]+.022<1
    accessible=plan.get("unmet_need_increase_pp",0)<=1.0
    if not plan.get("linked",True):
        illness_gate="unresolved"
    elif not corroborates or not accessible or acute-morbidity_limit>score_i:
        illness_gate="below"
    else:
        illness_gate="passes" if acute+missing+morbidity_limit<=score_i else "unresolved"
    if not plan.get("final_death_registration",True):
        mortality_gate="unresolved"
    elif mortality-death_limit>score_m:
        mortality_gate="below"
    else:
        mortality_gate="passes" if mortality+death_limit<=score_m else "unresolved"
    result={"case":name,"effective_cause_coverage":plan["effect_coverage"],
            "age_adjusted_mortality_per_100k":round(mortality,6),"mortality_lower":round(mortality-death_limit,6),
            "mortality_upper":round(mortality+death_limit,6),
            "projected_crude_deaths":round(config["target_residents"]*weighted("mortality_end_per_100k","planning_population_share")/100000),
            "mortality_gate":mortality_gate,"age_adjusted_confirmed_acute_illness":round(acute,6),
            "age_adjusted_possible_acute_illness":round(acute+missing,6),
            "age_adjusted_hospital_only_illness":round(weighted("hospital_end_episodes","year_2000_standard_share"),6),
            "fixed_severe_diagnosis_ratio":plan["serious_fixed_case_ratio"],"independently_observed_acuity_ed_ratio":plan["ed_ratio"],
            "diagnosis_and_ed_corroborate":corroborates,"no_material_unmet_need_offset":accessible,
            "illness_gate":illness_gate,"projected_actual_crude_acute_episodes":round(config["target_residents"]*
               (weighted("matched_acute_end_records_per_100k","planning_population_share")+
                weighted("unobserved_possible_home_episodes","planning_population_share"))/100000),
            "planned_home_fraction_of_acute":plan["home_fraction"]}
    return result,age_rates


def injury_bound(spec, ratio, excess, missing, severe, seed):
    """Use matched timing strata and bracket sustained first documented recovery."""
    rng=Random(seed)
    earlier=[]
    later=[]
    harm=[0,0]
    region_by_index=[]
    summaries=[]
    for region,fraction in (("Northeast",.17),("Midwest",.21),("South",.39),("West",.23)):
        size=spec["n"]-len(region_by_index) if region=="West" else round(spec["n"]*fraction)
        region_by_index.extend([region]*size)
    for i in range(spec["n"]):
        latent=rng.gauss(0,spec["sigma"])
        for arm,(timing,target) in enumerate(((earlier,1),(later,ratio))):
            death=rng.random()<.003
            recovered=spec["median_days"]*target*exp(latent+rng.gauss(0,.12))
            loss=rng.random()<missing
            risk=spec["control_major_risk"]+(excess if arm else 0)
            harm[arm]+=rng.random()<risk
            step=2 if spec["median_days"]<25 else 3
            end=ceil(recovered/step)*step
            last=spec["follow_to_days"]-14
            if death:
                timing.append((inf,inf,inf))
            elif loss:
                timing.append((0,inf,inf))
            elif end>last:
                timing.append((last,inf,inf))
            else:
                timing.append((max(0,end-step),end,(max(0,end-step)+end)/2))
    a_low,a_high,a_point=(median(r[k] for r in earlier) for k in range(3))
    b_low,b_high,b_point=(median(r[k] for r in later) for k in range(3))
    # Conservative bracketing accounts for different dates of last eligible observations.
    lower_ratio=b_low/a_high
    upper_ratio=b_high/a_low
    pc,pt=(r/spec["n"] for r in harm)
    uncertainty=1.6448536269514722*sqrt((pc*(1-pc)+pt*(1-pt))/spec["n"])
    upper=pt-pc+uncertainty
    lower=pt-pc-uncertainty
    safety="below" if severe or lower>=.03 else "passes" if upper<.03 else "unresolved"
    def gate(t):
        if safety=="below" or lower_ratio>t:
            return "below"
        return "passes" if upper_ratio<=t and safety=="passes" else "unresolved"
    out={"fixture_participants_per_wave":spec["n"],"followup_complications_days":spec["follow_to_days"],
            "earlier_interval_low":a_low,"earlier_interval_high":a_high,"earlier_median_midpoints":a_point,
            "later_interval_low":b_low,"later_interval_high":b_high,"later_median_midpoints":b_point,
            "recovery_time_ratio_lower":round(lower_ratio,7),"recovery_time_ratio_upper":round(upper_ratio,7),
            "major_complication_difference_one_sided_upper95":round(upper,7),"major_complication_safety_gate":safety,
            "one_third_shorter":gate(2/3),"twenty_percent_shorter":gate(.80),"half_as_long":gate(.50)}
    for region in dict.fromkeys(region_by_index):
        points=[(a,b) for a,b,tag in zip(earlier,later,region_by_index,strict=True) if tag==region]
        summaries.append({"region":region,"people_in_each_wave":len(points),
                          "baseline_median_interval_lower":median(p[0][0] for p in points),
                          "followup_median_interval_upper":median(p[1][1] for p in points)})
    return out,summaries


def injuries(name,plan,config):
    results,regions=[],[]
    for i,(injury,spec) in enumerate(config["injuries"].items()):
        r,by_region=injury_bound(spec,plan["recovery_ratio"][i],plan["late_complication_excess"],
                       plan["unknown_recovery"],plan.get("credible_severe_harm",False),86155+i)
        results.append({"case":name,"injury":injury,**r})
        regions.extend({"case":name,"injury":injury,**row} for row in by_region)
    value={}
    for cutoff,outcome in (("one_third_shorter","recovery_gate"),("twenty_percent_shorter","recovery_20pct"),("half_as_long","recovery_50pct")):
        scored=[r[cutoff] for r in results]
        value[outcome]="passes" if scored.count("passes")>=2 else "unresolved" if scored.count("below")<=1 else "below"
    return value,results,regions
