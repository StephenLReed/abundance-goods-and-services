"""Independent clinical trial comparisons and elapsed follow-up checks."""

from math import sqrt
from statistics import NormalDist

Z=NormalDist().inv_cdf(.975)


def contrast(value, sd, size, arms=2):
    error=Z*sd*sqrt(arms/size)
    return value-error,value+error


def outcome_metrics(name,plan,settings,upstream,last_obs):
    domains=("lower_body_force","bone_density_at_original_site","appendicular_lean_mass")
    threshold=(settings["strength_minimum_pp"], settings["bmd_minimum_pp"], settings["lean_minimum_pp"])
    process_ok=all(plan[k] for k in ("registered","harmonized","matched_background","resolved_retention"))
    time_ok=last_obs<=settings["cutoff"]
    interval_rows,trial_rows=[],[]
    for rep in range(1,3 if plan["independent"] else 2):
        n=plan["n"]-(30 if rep==2 else 0)
        replicate_shrink=(0.0,0.0,0.0) if rep==1 else (.57,.22,.32)
        effect_certified=[]
        point_certified=[]
        bone_sensitivity={}
        synergy=False
        for j,(label,need,deviation,raw,without) in enumerate(zip(
            domains,threshold,plan["sd"],plan["gain_with_reset"],plan["gain_without_reset"],strict=True)):
            value=raw-replicate_shrink[j]
            lo,hi=contrast(value,deviation,n)
            lower=lo-plan["adverse_missingness_pp"][0 if j==0 else 1]-(plan["scanner_max_bias"] if j==1 else 0)
            upper=hi+plan["adverse_missingness_pp"][0 if j==0 else 1]+(plan["scanner_max_bias"] if j==1 else 0)
            point_certified.append(value>=need)
            effect_certified.append(lower>0)
            interaction=value-without
            interaction_low,interaction_high=contrast(interaction,deviation,n,arms=4)
            if label=="lower_body_force":
                synergy=interaction_low>0
            if label=="bone_density_at_original_site":
                for threshold_value in (.75,2.5):
                    bone_sensitivity[threshold_value]=value>=threshold_value and lower>0
            interval_rows.append({"case":name,"independent_trial":rep,"contrast":label,"n_per_arm_equivalent":n,
                                  "difference_in_baseline_change_pp":round(value,6),"lower_95_after_bias_allowance":round(lower,6),
                                  "upper_95_after_bias_allowance":round(upper,6),"min_primary_point_pp":need,
                                  "training_without_reset_pp":without,"training_by_reset_interaction_pp":round(interaction,6),
                                  "interaction_lower_95":round(interaction_low,6),"interaction_upper_95":round(interaction_high,6)})
        adverse=[]
        for c,t,limit in ((plan["serious"][0],plan["serious"][1],settings["safety_margin_serious"]),
                          (plan["falls"][0],plan["falls"][1],settings["safety_margin_falls"])):
            se=sqrt((c*(1-c)+t*(1-t))/n)
            lo,hi=t-c-Z*se,t-c+Z*se
            adverse.append((lo,hi,"fails" if lo>limit else "unresolved" if hi>limit else "passes"))
        endpoint_function=[]
        for i,original in enumerate(plan["daily"]):
            delta=original-.025*(rep-1)
            lower=delta-Z*.58/sqrt(n)
            endpoint_function.append(delta>=0 and lower>=-settings["daily_function_nonharm_margin_sd"])
        status_list=[z[2] for z in adverse]
        safety="fails" if "fails" in status_list else "unresolved" if "unresolved" in status_list else "passes"
        trial_rows.append({"case":name,"trial":rep,"n_per_arm_equivalent":n,"strength_point_and_precision":point_certified[0] and effect_certified[0],
                           "bone_point_and_precision":point_certified[1] and effect_certified[1],"lean_point_and_precision":point_certified[2] and effect_certified[2],
                           "bone_075":bone_sensitivity[.75],"bone_250":bone_sensitivity[2.5],
                           "functional_performance_preserved":endpoint_function[0],"daily_activity_preserved":endpoint_function[1],
                           "serious_harm_lower_95":round(adverse[0][0],7),"serious_harm_upper_95":round(adverse[0][1],7),
                           "fall_difference_lower_95":round(adverse[1][0],7),"fall_difference_upper_95":round(adverse[1][1],7),
                           "safety":safety,"strength_interaction_supported":synergy,"bmd_site":plan["bmd_site"]})
    safety_failed=any(r["safety"]=="fails" for r in trial_rows)
    safety_unknown=any(r["safety"]=="unresolved" for r in trial_rows)
    muscle=all(r["strength_point_and_precision"] for r in trial_rows)
    bone=all(r["bone_point_and_precision"] for r in trial_rows)
    lean=all(r["lean_point_and_precision"] for r in trial_rows)
    function=all(r["functional_performance_preserved"] and r["daily_activity_preserved"] for r in trial_rows)
    if upstream=="below" or not time_ok or len(trial_rows)<2 or safety_failed:
        gate="below"
    elif upstream!="passes" or not process_ok or safety_unknown:
        gate="unresolved"
    elif muscle and bone and function:
        gate="passes"
    else:
        gate="below"
    core=upstream=="passes" and time_ok and process_ok and muscle and function and len(trial_rows)==2 and not safety_failed and not safety_unknown
    return {"case":name,"upstream_systemic_proof":upstream,"last_completed_12_month_exam":last_obs,
            "independent_eligible_trials":len(trial_rows),"protocol_and_site_checks":process_ok,
            "strength_threshold":muscle,"bone_threshold":bone,"lean_threshold":lean,"function_threshold":function,
            "serious_or_falls_fail":safety_failed,"harm_margin_unresolved":safety_unknown,
            "main_adjudication":gate,"lower_bone_sensitivity":core and all(r["bone_075"] for r in trial_rows),
            "higher_bone_sensitivity":core and all(r["bone_250"] for r in trial_rows),
            "additional_lean_mass_variant":gate=="passes" and lean,
            "independent_strength_synergy":core and all(r["strength_interaction_supported"] for r in trial_rows)},trial_rows,interval_rows
