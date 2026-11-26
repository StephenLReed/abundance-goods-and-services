"""Original preventive-visit counts, chart evidence and scaled coverage checks."""


def inherit(settings):
    cases={}
    for name,details in settings.items():
        cases[name]={**cases.get(details.get("inherit"),{}),**details}
    return cases


def visits(plan, config, activation):
    denominator=config["observed_preventive_visit_denominator_45plus"]
    rows=[]
    for name,(weight,density) in config["regions"].items():
        n=round(denominator*weight)
        covered=round(n*min(1,activation*density))
        eligible=round(covered*plan["eligible"])
        given=round(eligible*plan["both_ages"])
        taken=round(given*plan["decision_application"])
        confirmed=round(taken*plan["signed_capture"])
        duplicates=round(confirmed*plan.get("duplicate_code_fraction",.13))
        dual=round(confirmed*plan.get("second_tool_overlap",.08))
        unknown=min(n-confirmed,taken-confirmed+round(n*plan["unknown_extra"]))
        changed=round(confirmed*.28)
        rows.append({
            "division":name,"all_age_45_plus_preventive_visits":n,"system_installed_visits":covered,
            "clinically_eligible_visits_in_installed_system":eligible,"both_fields_in_chart":given,
            "applied_before_trace_verification":taken,"confirmable_unique_visits":confirmed,
            "duplicate_billing_rows":duplicates,"second_tool_on_same_visit_rows":dual,
            "raw_decision_reporting_rows":confirmed+duplicates+dual,"known_changed_action":changed,
            "known_retained_plan_after_rule":confirmed-changed,"unverified_possible_additional_visits":unknown,
            "confirmed_unique_people_proxy":round(confirmed*.83),"incumbent_validated_risk_use":round(n*plan["incumbent_use"]),
        })
    return rows


def solve_activation(plan,config):
    target=plan["target_confirmed"]*config["observed_preventive_visit_denominator_45plus"]
    lo,hi=0,1000
    while hi-lo>1:
        mid=(lo+hi)//2
        found=sum(r["confirmable_unique_visits"] for r in visits(plan,config,mid/1000))
        if found>=target:
            hi=mid
        else:
            lo=mid
    return hi/1000


def threshold(quality, scope, lower, upper, target):
    if quality=="below" or not scope or upper<target:
        return "below"
    if lower>=target and quality=="passes":
        return "passes"
    return "unresolved"


def score(plan, config, activation, quality):
    rows=visits(plan,config,activation)
    national=sum(r["all_age_45_plus_preventive_visits"] for r in rows)
    joined=sum(r["confirmable_unique_visits"] for r in rows)
    unknown=sum(r["unverified_possible_additional_visits"] for r in rows)
    observed_divisions=sum(r["confirmable_unique_visits"]>0 for r in rows)
    independent=plan["owners"]
    scope=independent>=3 and observed_divisions>=2
    result={
        "national_visit_denominator":national,"activation_factor":activation,"clinical_validation":quality,
        "workflow_confirmed_fraction_if_validated":round(joined/national,8),
        "workflow_possible_fraction_if_validated":round((joined+unknown)/national,8),
        "confirmed_clinically_qualified_visits":joined if quality=="passes" else 0,
        "unaudited_raw_claim_rows":sum(r["raw_decision_reporting_rows"] for r in rows),
        "provider_ownership_groups":independent,"divisions_with_use":observed_divisions,
        "all_paired_age_charts":sum(r["both_fields_in_chart"] for r in rows),
        "system_installed_visits":sum(r["system_installed_visits"] for r in rows),
        "clinical_decisions_confirmed_if_qualified":joined,
        "people_served_if_qualified_proxy":sum(r["confirmed_unique_people_proxy"] for r in rows),
        "incumbent_validated_risk_use":sum(r["incumbent_validated_risk_use"] for r in rows),
    }
    for minimum,key in ((.05,"five_percent_gate"),(.15,"main_fifteen_percent_gate"),(.30,"thirty_percent_gate")):
        result[key]=threshold(quality,scope,joined/national,(joined+unknown)/national,minimum)
    return result,rows
