"""Regenerate E-029 task trials, reach and separately modeled venture economics."""

import csv
import json
from collections import defaultdict
from math import ceil, floor, log, prod
from pathlib import Path
from statistics import NormalDist
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE/"projections"
PARENT=HERE.parent/"E-028-ambient-ai-routine-across-life"/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

from benchmark import replay

INPUT=json.loads((HERE/"assumptions.json").read_text())
NARROW="narrow_proactive_service"
TARGET=INPUT["target_year"]


def source(name):
    with (PARENT/(name+".csv")).open(newline="") as stream:
        yield from csv.DictReader(stream)


def volume():
    for case,data in INPUT["national_scenarios"].items():
        reach=prod(data[k] for k in ("covered","repeat_opted_in","verified_two_context_and_cadence"))
        strict=reach*data["privacy_scope_fulfills"]
        yield {"case":case,"all_us_adults":data["adult_population"],"covered_channel_share":data["covered"],
               "repeated_standing_opt_in_given_covered":data["repeat_opted_in"],
               "useful_six_week_two_context_given_repeated":data["verified_two_context_and_cadence"],
               "private_scope_given_independently_useful":data["privacy_scope_fulfills"],"verified_active_share":round(reach,7),
               "active_and_independently_private_share":round(strict,7),"independently_verified_private_people":round(strict*data["adult_population"])}


def net_plan(name,offer,label,case,term,launch,sales,owned_narrow,work):
    accepted=[[],[]]
    active=[0,0]
    support=[]
    for t,wanted in enumerate(zip(*sales)):
        year=term["first_year"]+t
        open_=year>=launch
        robotic=year>=case["verified_physical"]
        new_limit=(offer["annual_automated_cap"] if robotic else offer["annual_manual_cap"]) if open_ else 0
        caps=(offer["us_sam"],offer["export_sam"]) if open_ else (0,0)
        own_year=work_year=None
        own=(0,0)
        work_active=(0,0)
        if "narrow_parent_fit" in offer:
            curve=owned_narrow[label]
            own_year=min(max(curve),year)
            own=curve.get(own_year,(0,0))
            fraction=offer["narrow_parent_fit"][label]
            caps=tuple(min(x,floor(s*fraction)) for x,s in zip(caps,own))
        if "work_channel_fit" in offer:
            curve=work["rights_and_conversion_downside" if label=="fatigue_and_rights_downside" else label]
            work_year=min(max(curve),year)
            work_active=curve.get(work_year,(0,0))
            factor=offer["work_channel_fit"][label]
            caps=tuple(min(x,floor(s*factor)) for x,s in zip(caps,work_active))
        left=new_limit
        for i,want in enumerate(wanted):
            retained=round(active[i]*(1-case["churn"]))
            if retained>caps[i]:
                raise ValueError(f"Contract cancellations or narrower rights need explicit attrition for {name}.")
            count=min(want,caps[i]-retained,left)
            accepted[i].append(count)
            active[i]=retained+count
            left-=count
        support.append({"year":year,"eligible_for_paid_release":open_,"physical_automation_qualified":robotic,
                        "eligible_us_accounts":caps[0],"eligible_non_us_accounts":caps[1],"new_install_capacity":new_limit,
                        "upstream_narrow_shadow_year":own_year,"upstream_narrow_us_active":own[0],"upstream_narrow_non_us_active":own[1],
                        "e028_work_projection_year":work_year,"e028_work_us_active":work_active[0],"e028_work_non_us_active":work_active[1],
                        "us_requested_new":wanted[0],"export_requested_new":wanted[1],"us_allowed_new":accepted[0][-1],"export_allowed_new":accepted[1][-1]})
    return accepted,support


def cash(term,offer,case,accepted,support,launch):
    base=simulate(term,offer,case,*accepted)
    running=npv=-case["cost_multiplier"]*offer["initial_investment"]
    peak=-running
    for index,(r,cap) in enumerate(zip(base,support),1):
        physical_saving=0
        if cap["physical_automation_qualified"]:
            new=r["new_us_accounts"]+r["new_non_us_accounts"]
            physical_saving=case["cost_multiplier"]*(r["account_years"]*offer["annual_account_cost"]*offer["service_robot_share"]+
                            new*offer["acquisition_and_onboarding_cost"]*offer["setup_robot_share"])
        pre_open_saving=(1-term["prelaunch_fixed_fraction"])*r["fixed_cash_opex"] if not cap["eligible_for_paid_release"] else 0
        cashflow=r["cash_flow_before_tax_debt"]+physical_saving+pre_open_saving
        running+=cashflow
        npv+=cashflow/(1+term["discount_rate"])**index
        peak=max(peak,-running)
        yield {**r,"year_of_qualified_deployment":r["calendar_year"]-launch+1 if r["calendar_year"]>=launch else "",
               "savings_from_actual_physical_automation":round(physical_saving),
               "variable_cash_cost":round(r["variable_cash_cost"]-physical_saving),"fixed_cash_opex":round(r["fixed_cash_opex"]-pre_open_saving),
               "cash_flow_before_tax_debt":round(cashflow),"cumulative_cash_including_year_zero":round(running),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def finance():
    work=defaultdict(dict)
    for r in source("annual"):
        if r["offer"]=="authorized_work_assistant":
            work[r["case"]][int(r["calendar_year"])]=(int(r["us_active_end"]),int(r["non_us_active_end"]))
    owned_narrow={}
    models,admission,summary,markets=[],[],[],[]
    for name,offer in INPUT["offers"].items():
        markets.append({"offer":name,"paid_unit":offer["unit"],"us_tam_estimate":offer["us_tam"],"us_sam_estimate":offer["us_sam"],
                        "foreign_sam_estimate":offer["export_sam"],"central_annual_us_price":offer["annual_us_fee"],
                        "mechanical_american_sam_receipt":offer["us_sam"]*offer["annual_us_fee"],
                        "direct_central_service_cost":offer["annual_account_cost"],"one_time_central_commissioning":offer["acquisition_and_onboarding_cost"]})
        for label,case in INPUT["cases"].items():
            start=offer["start"]
            launch=offer["launch"][label]
            years=INPUT["term"]["operating_years"]+launch-start
            term={**INPUT["term"],"first_year":start,"operating_years":years}
            plan=offer["central_us_new"].copy()
            while len(plan)<years:
                plan.append(round(plan[-1]*(1+term["ramp_growth"])))
            if label=="high":
                plan=[n if start+i>=launch else 0 for i,n in enumerate(plan)]
            sale=plan_account_sales({**offer,"central_us_new":plan},case,TARGET-start+1,
                                    active_target=offer["high_target"] if label=="high" else None,robotics_delay=label=="robotics_delay")
            accepted,support=net_plan(name,offer,label,case,term,launch,sale,owned_narrow,work)
            annual=list(cash(term,offer,case,accepted,support,launch))
            if name==NARROW:
                owned_narrow[label]={r["calendar_year"]:(r["us_active_end"],r["non_us_active_end"]) for r in annual}
            models.extend({"offer":name,"case":label,**r} for r in annual)
            admission.extend({"offer":name,"case":label,**r} for r in support)
            now=annual[TARGET-start]
            final=annual[-1]
            summary.append({"offer":name,"case":label,"qualified_launch":launch,"active_us_2036":now["us_active_end"],
                            "active_non_us_2036":now["non_us_active_end"],"new_us_2036":now["new_us_accounts"],
                            "global_2036_receipts":now["revenue_us"]+now["revenue_non_us"],
                            "global_2036_cost_before_working_capital":sum(now[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex")),
                            "global_2036_cash_before_debt_tax":now["cash_flow_before_tax_debt"],
                            "initial_investment_cash":round(offer["initial_investment"]*case["cost_multiplier"]),
                            "peak_required_cash":final["peak_cash_deficit"],"ten_year_npv_including_preparation":final["npv_including_year_zero"],
                            "year_first_positive_cumulative":next((r["calendar_year"] for r in annual if r["cumulative_cash_including_year_zero"]>0),""),
                            "high_volume_target":offer["high_target"] if label=="high" else ""})
    return {"annual":models,"admissions":admission,"summary":summary,"markets":markets}


def cue_sizing():
    for base in (.01,.03,.10):
        for false in (.0016,.003,.005,.01):
            valid=base*.90
            nuisance=(1-base)*false
            yield {"scenario":"per_thousand_natural_windows","base_opportunity_share":base,"recall":.90,
                   "negative_false_rate":false,"useful_cues_per_1000":round(1000*valid,4),"false_cues_per_1000":round(1000*nuisance,4),
                   "natural_precision":round(valid/(valid+nuisance),7),
                   "max_false_rate_at_85_percent_precision":round(valid*(1-.85)/(.85*(1-base)),7)}
    for cap in (.005,.0016):
        yield {"scenario":"independent_zero_error_negative_size","false_rate_upper_target":cap,
               "negative_windows_required_for_one_sided_95":ceil(log(.05)/log(1-cap))}


def funding():
    for stage,item,units,price in (
        ("field","adult-context enrollments with independent diaries",192,720),
        ("field","direct corroboration transactions and raw classification spot audits",10500,12.50),
        ("field","two independent paid offering installations and field agreements",2,30000),
        ("field","protocol registration, independent statistics and outcome adjudication",1,70000),
        ("field","data and permission audits, offline controls and blind release",1,45000),
        ("field","accessibility, recruitment and follow-up support",1,36000),
        ("national_increment","additional proactive-purpose audit for previously recruited adult frame",24000,64),
        ("national_increment","independent verification of selected cross-context recipients",5400,160),
        ("national_increment","provider coverage recruitment, independent reporting and data custody",1,475000),
    ):
        yield {"program":stage,"billable_work":item,"number":units,"real_2026_unit_cost":price,"cost":round(units*price)}


def effect_planning():
    norm=NormalDist()
    for delta in (.03,.05,.10):
        for alpha in (.05,.05/20):
            score=norm.inv_cdf(1-alpha)+norm.inv_cdf(.80)
            yield {"presumed_effect_pp":round(delta*100),"one_sided_alpha":alpha,"assumed_equal_variance_upper":.25,
                   "effective_independent_opportunities_per_arm":ceil(.5*score**2/delta**2),
                   "purpose":"80 percent illustrative power to exclude zero under independent arms"}


def worlds():
    for name,central,low,high in (
        ("narrow_logic",93.58,74.20,98.51),("paid_narrow",80.14,49.03,93.86),("paid_three_context",54.18,20.82,82.32),
        ("three_context_and_private_quarter_of_adults",30.04,6.04,68.22),("private_and_offline_narrow",55.61,22.06,82.47),
        ("national_overlap_e028",33.82,4.52,75.03),("national_overlap_fixed_within_state_margins",33.82,14.02,44.82),
        ("ordered_prompted_or_rule",40.47,16.61,59.41),("proactive_share_ordered_pair",57.24,25.95,83.21),
    ):
        yield {"source_event":name,"central_percent":central,"low_percent":low,"high_percent":high}


def main():
    adults=[r for r in source("diary_panels") if r["case"]=="canon_high"]
    ambient={r["case"]:r for r in source("qualification")}
    bundle=replay(adults,ambient)
    sizing=list(cue_sizing())
    bundle.update(finance(),national_reach_plan=list(volume()),cue_sizing=[r for r in sizing if r["scenario"]=="per_thousand_natural_windows"],
                  negative_window_sizing=[r for r in sizing if r["scenario"]=="independent_zero_error_negative_size"],
                  efficacy_sizing=list(effect_planning()),independent_audit_budget=list(funding()),worlds=list(worlds()))
    for name,rows in bundle.items():
        write_rows(OUT/(name+".csv"),rows)


if __name__=="__main__":
    main()
