#!/usr/bin/env python3
"""Project the belief test, actuarial countercheck, public effort and software economics."""

import json
from pathlib import Path
import sys

from belief import inherit,population_frame,score_case,target_visibility

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows
from mortality_check import reference,thresholds,medical_stress,planning_horizons


def public(config):
    plans=config["provider"]
    number=sum(s["n"] for s in config["surveys"]["frames"].values())
    annual,summary=[],[]
    ramp=(.24,.38,.55,.735,.90,1,1.015,1.02,1.025,1.03)
    for name,plan in inherit(plans["plans"]).items():
        records=[]
        for i in range(plans["years"]):
            year=plans["first_year"]+i
            respondents=round(number*plan["national_waves"]*ramp[i])
            public_reach=round(config["population_adults"]*plan["messages_per_1000_adults"]*ramp[i]/1000)
            physical=round(respondents*.28)
            unit=54 if year>=plan["robot_year"] else 78
            collection=respondents*108+physical*unit
            public_reports=round(public_reach*.89)
            fixed=round(plan["staff_cost"]*(1.019**i))
            startup=round(plan["startup"]*((.45,.35,.20)[i] if i<3 else 0))
            cost=round((collection+public_reports+fixed)*(1+plans["reserve"])+startup)
            appropriation=round(plan["funds2036"]*(.24+.76*ramp[i]))
            records.append({
                "plan":name,"year":year,"interviews_completed":respondents,"physical_support_events":physical,
                "report_and_support_contacts":public_reach,"collection_cost":collection,"public_access_cost":public_reports,
                "fixed_analysis_and_operations":fixed,"commissioning":startup,"cost":cost,
                "planned_funds":appropriation,"gap":cost-appropriation,
            })
        annual.extend(records)
        endpoint=next(r for r in records if r["year"]==2036)
        summary.append({**endpoint,"ten_year_cost":sum(r["cost"] for r in records),
                        "ten_year_present_cost":round(sum(r["cost"]/(1+plans["discount"])**i for i,r in enumerate(records,1)))})
    return annual,summary


def vendor(plan):
    term,offer=plan["term"],plan["offer"]
    at=2036-term["first_year"]+1
    annual,summary=[],[]
    for name,case in plan["cases"].items():
        us,export=plan_account_sales(offer,case,at,active_target=plan["high_target"] if name=="depicted_high" else None,
                                    robotics_delay=name=="robotics_delay")
        results=list(simulate(term,offer,case,us,export))
        annual.extend({"case":name,**r} for r in results)
        mid,end=results[at-1],results[-1]
        summary.append({"case":name,**mid,"ten_year_npv":end["npv_including_year_zero"],"ten_year_peak_deficit":end["peak_cash_deficit"]})
    return annual,summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    design=config["surveys"]
    frames={name:list(population_frame(design,name)) for name in design["frames"]}
    plans=inherit(config["scenarios"])
    high=target_visibility(design,plans["depicted_high"],frames)
    national,points,strata=[],[],[]
    for name,raw in plans.items():
        plan={**raw,"salient_exposure":high} if "high_lower_target" in raw else raw
        outcomes,individual,details=score_case(design,plan,frames)
        national.extend({"case":name,"reported_scenario_exposure":plan["salient_exposure"],**row} for row in outcomes)
        points.extend({"case":name,**r} for r in individual)
        strata.extend({"case":name,**r} for r in details)
    public_actual,public_summary=public(config)
    vendor_sales,vendor_summary=vendor(config["vendor"])
    for file,records in {
        "national_belief":national,"independent_survey_points":points,"survey_strata":strata,
        "actuarial_reference":list(reference()),"hazard_thresholds":list(thresholds()),
        "independent_survival_stress":list(medical_stress()),"retirement_horizons":list(planning_horizons()),
        "public_annual":public_actual,"public_summary":public_summary,"vendor_annual":vendor_sales,"vendor_summary":vendor_summary,
    }.items():
        write_rows(HERE/"projections"/f"{file}.csv",records)
    for row in national:
        if row["cutoff"]==130:
            print(row["case"],row["score"],row["combined_lower_design_90"],row["combined_upper_design_90"])


if __name__=="__main__":
    main()
