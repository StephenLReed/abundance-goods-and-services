"""Synthetic clinical evidence, calendars and real-capacity readiness."""

from math import ceil, exp, log, sqrt
from statistics import NormalDist


def inherit(spec):
    expanded = {}
    for name, plan in spec.items():
        expanded[name] = {**expanded.get(plan.get("inherit"), {}), **plan}
    return expanded


def serial(month):
    year, part = map(int, month.split("-"))
    return year*12+part-1


def dated(number):
    year, month = divmod(number,12)
    return f"{year:04d}-{month+1:02d}"


def calendar(config, cutoff):
    ready = serial(config["ready"])
    enrollment_complete = ready+config["bridge"]+config["enroll"]
    evidence = enrollment_complete+config["observe"]
    clearance = evidence+config["analysis_review"]
    operating = clearance+config["rollout"]
    return {
        "candidate_ready_fixture":dated(ready),"last_required_participant":dated(enrollment_complete),
        "clinical_observation_complete":dated(evidence),"modeled_authorization_date":dated(clearance),
        "readiness_complete":dated(operating),"latest_ready_for_serial_plan":dated(serial(cutoff)-(operating-ready)),
        "months_for_completed_access_until_cutoff":max(0,serial(cutoff)-clearance),
        "clinical_calendar_met":evidence<=serial(cutoff),"rollout_calendar_met":operating<=serial(cutoff),
    }


def study(name, cohort, config, timing):
    """Illustrate score and sampling arithmetic from fictitious sufficient statistics."""
    trial_rows, domain_rows, event_rows = [], [], []
    normal = NormalDist()
    critical_domain = normal.inv_cdf(1-.05/len(config["domains"]))
    critical_event = normal.inv_cdf(.95)
    framework = config["trial_framework"]
    nstudies = 2 if cohort["replicated"] else 1
    for replication in range(nstudies):
        n = cohort["n"] - 300*replication
        year1_ok = True
        detectable = True
        slope_passes = {fraction:0 for fraction in (.10,.25,.50,.75)}
        for i,(name_domain, c, t) in enumerate(zip(config["domains"],cohort["control"],cohort["treated"],strict=True)):
            c -= .008*replication
            t += .0015*replication
            sd = cohort["sd"]*(1+.08*replication)
            control_lower = c-critical_domain*sd/sqrt(n)
            detectable &= control_lower>0
            early_excess = cohort["early_excess"] + .003*replication + i*.001
            early_upper = early_excess+critical_domain*.31*sqrt(2/n)
            year1_ok &= early_upper<framework["first_year_margin_sd"]
            uppers={}
            for frac in slope_passes:
                bound = t-frac*c+critical_domain*sd*sqrt((1+frac**2)/n)
                uppers[frac]=bound
                slope_passes[frac]+=bound<=0 and control_lower>0
            domain_rows.append({
                "case":name,"trial":replication+1,"domain":name_domain,"n_per_arm":n,
                "control_decline":round(c,6),"treated_decline":round(t,6),"control_decline_lower95":round(control_lower,6),
                "year_one_excess_decline_upper95":round(early_upper,6),"upper_excess_above_ten_percent":round(uppers[.10],6),
                "upper_excess_above_25_percent":round(uppers[.25],6),"upper_excess_above_50_percent":round(uppers[.50],6),
                "upper_excess_above_75_percent":round(uppers[.75],6),
            })
        ctrl = round(cohort["risk"][0]*n)
        trt = round((cohort["risk"][1]+.003*replication)*n)
        absolute_risk_difference = (trt-ctrl)/n
        rr = trt/ctrl
        rr_upper = exp(log(rr)+critical_event*sqrt(1/trt+1/ctrl-2/n))
        hc = round(cohort["harm"][0]*n)/n
        ht = round((cohort["harm"][1]+.00015*replication)*n)/n
        harm_upper = ht-hc+critical_event*sqrt((ht*(1-ht)+hc*(1-hc))/n)
        harms_ok = harm_upper<=framework["serious_absolute_harm_margin"]
        no_consistent_excess = True
        for endpoint, pc, pt in zip(config["event_classes"],cohort["event_risk_control"],cohort["event_risk_treated"],strict=True):
            pc,pt = round(pc*n)/n,round((pt+.001*replication)*n)/n
            event_diff=pt-pc
            lower_excess=event_diff-critical_event*sqrt((pt*(1-pt)+pc*(1-pc))/n)
            no_consistent_excess &= lower_excess<=0
            event_rows.append({"case":name,"trial":replication+1,"event_class":endpoint,"control_risk":round(pc,7),
                               "treated_risk":round(pt,7),"excess_risk_lower95":round(lower_excess,7)})
        protective = rr<=.80 and rr_upper<1 and no_consistent_excess
        trial_rows.append({
            "case":name,"trial":replication+1,"n_per_arm":n,"observed_years":cohort["years"],
            "control_decline_detectable_all_domains":detectable,"four_domain_pass_10pct":slope_passes[framework["scaled_decline_limit"]]==4,
            "four_domain_pass_25pct":slope_passes[.25]==4,"four_domain_pass_50pct":slope_passes[.50]==4,
            "two_domain_pass_75pct":slope_passes[.75]>=2,"first_year_pass":year1_ok,
            "multi_system_composite_rr":round(rr,7),"multi_system_rr_upper95":round(rr_upper,7),
            "multi_system_absolute_risk_difference":round(absolute_risk_difference,7),
            "protective_effect_pass":protective,"serious_excess_harm_upper95":round(harm_upper,7),
            "serious_harm_pass":harms_ok,"ascertainment_validated":cohort["attrition"],"age_scope_supported":cohort["age_coverage"],
        })
    partial=timing["clinical_calendar_met"] and cohort["years"]>=3 and cohort["attrition"] and any(
        row["two_domain_pass_75pct"] and row["first_year_pass"] and row["multi_system_rr_upper95"]<1 and row["serious_harm_pass"]
        for row in trial_rows)
    if not timing["clinical_calendar_met"] or cohort["years"]<5 or nstudies<2 or not cohort["age_coverage"]:
        gate="below"
    elif not cohort["attrition"] or not all(row["control_decline_detectable_all_domains"] for row in trial_rows):
        gate="unresolved"
    elif all(row["four_domain_pass_10pct"] and row["first_year_pass"] and row["protective_effect_pass"]
             and row["serious_harm_pass"] for row in trial_rows):
        gate="passes"
    else:
        gate="below"
    return gate,partial,trial_rows,domain_rows,event_rows


def region_rows(name, plan, config, time, daily_starts):
    people = config["census_proxy_50_to_79"]
    months = min(plan["months"],time["months_for_completed_access_until_cutoff"])
    start_months = months if plan.get("steady_state") else max(0,months-plan["completion_lag_months"])
    for area, (weight, density) in config["regions"].items():
        group=round(people*weight)
        sites=round(plan["network_sites"]*weight)
        reachable=round(group*min(1,plan["sites_eligible_share"]*density))
        need=round(reachable*plan["approaching"])
        monthly_clinic=sites*22*daily_starts
        supply=round(plan["manufactured_courses"]*weight)
        monthly_supply=supply/max(1,months)
        joint_monthly=min(monthly_clinic,monthly_supply)
        concentration=plan.get("quarter_demand_fraction",min(3,months)/max(1,months))
        expected_first_90=ceil(need*concentration)
        wait_factor=min(1,3*joint_monthly/expected_first_90) if expected_first_90 and months else 0
        effective_access=round(reachable*wait_factor)
        starts=min(need,round(joint_monthly*months))
        within_window_starts=min(starts,round(joint_monthly*start_months))
        completions=round(within_window_starts*plan["completion"])
        open_course_visits = min(plan["encounters_per_course"], max(1, (months+1)/2)) if plan["completion_lag_months"]>=months else 1
        visits=round(completions*plan["encounters_per_course"]+(starts-completions)*open_course_visits)
        yield {
            "case":name,"division":area,"fixed_proxy_residents":group,"sites_active":sites,
            "reachable_people_under_route":reachable,"effective_access_within_90_days":effective_access,
            "forecast_course_demand":need,"available_supply":supply,"staffed_start_slots_per_month":monthly_clinic,
            "starts":starts,"qualifying_completed_courses":completions,
            "initiated_without_timely_completion":starts-completions,"encounters_workload":visits,
            "appointment_hours":round(visits*plan["visit_minutes"]/60,2),
        }


def delivery(name, plan, config, timing):
    daily=plan["per_site_day"]
    population=config["census_proxy_50_to_79"]
    target=plan.get("target_completed_share")
    if target is not None and timing["months_for_completed_access_until_cutoff"]>=plan["months"]:
        for candidate in range(1,daily+1):
            result=sum(r["qualifying_completed_courses"] for r in region_rows(name,plan,config,timing,candidate))
            if result>=population*target:
                daily=candidate
                break
    regional=list(region_rows(name,plan,config,timing,daily))
    access=sum(r["effective_access_within_90_days"] for r in regional)
    completions=sum(r["qualifying_completed_courses"] for r in regional)
    direct=plan["plan_legal"] and plan["zero_charges"] and plan["uninsured"]
    access_gate=direct and access/population>=.80
    receipt_gate=direct and completions/population>=.30
    sites=sum(r["sites_active"] for r in regional)
    months=min(plan["months"],timing["months_for_completed_access_until_cutoff"])
    hours=sum(r["appointment_hours"] for r in regional)
    return {"operating_network_sites":sites,"start_slots_per_site_day":daily,"months_open":months,
            "authorization_fixture":plan["plan_legal"],"zero_required_cost_sharing":plan["zero_charges"],
            "uninsured_eligible":plan["uninsured"],"effective_access_share":round(access/population,7),
            "course_receipt_share":round(completions/population,7),"effective_access_people":access,
            "course_starts":sum(r["starts"] for r in regional),"completed_courses":completions,
            "encounters":sum(r["encounters_workload"] for r in regional),
            "appointment_hours":round(hours,2),"mean_station_equivalents_per_site":round(hours/(sites*months*22*7.5),6) if months else 0,
            "availability_gate":access_gate,"completed_course_gate":receipt_gate,
            "joint_service_gate":access_gate and receipt_gate}, regional
