#!/usr/bin/env python3
"""Replay restorative evidence, verified clinical routes and financing."""

import json
from pathlib import Path
import sys

from reversal import clinical, service

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
sys.path.insert(0,str(HERE.parent/"E-079-aging-maintenance"))
from contract_model import write_rows
from evidence_model import calendar, inherit

PAYERS=("premium_completed","private_covered_completed","funded_queue_completed")


def assignment_outcome(medicine, delivery):
    biological=medicine["systemic_three_year"]
    sufficient=delivery["passes_1000_courses"]
    if biological=="passes":
        return "systemic_reversal_and_service" if sufficient else "systemic_reversal_without_qualified_service"
    if biological=="unresolved":
        return "systemic_evidence_unresolved"
    if medicine["local_clinical_criterion"] and sufficient:
        return "organ_specific_restoration_and_service"
    if medicine["conventional_clinical_criterion"] and sufficient:
        return "conventional_recovery_and_service"
    return "no_named_outcome"


def plan_financials(label, plan, setting, case):
    annual=[]
    accumulated=0
    discounted=0
    peak=0
    working=0
    later_scale=(1,1.25,1.55,1.85,2.13,2.47)
    initial_year=setting["first_year"]
    for i in range(setting["years"]):
        year=initial_year+i
        established=plan["begin_commercial"]==initial_year
        if established and year<2036:
            expansion=(.09,.25,.48,.73)[i]
        elif year>=plan["begin_commercial"]:
            expansion=later_scale[min(max(0,year-2036),5)]
        else:
            expansion=0
        domestic=[round(case[route]*expansion) for route in PAYERS]
        starts=round(case["ordinary_funded_starts"]*expansion)
        return_ratio=sum(domestic)/max(1,starts)
        new_export=round(sum(domestic)*plan["export_fraction"]) if year>=2038 else 0
        export_starts=round(new_export/return_ratio) if return_ratio else 0
        imported_eligible=starts+export_starts
        domestic_revenue=[count*price for count,price in zip(domestic,plan["list"],strict=True)]
        export_revenue=round(new_export*plan["list"][1]*.84)
        revenue=sum(domestic_revenue)+export_revenue
        care=(sum(domestic)+new_export)*(plan["monitoring_per_course"]+plan["late_reserve_per_course"])
        field=imported_eligible*(plan["robot_logistics"] if year>=plan["robot_year"] else plan["staff_logistics"])
        supplies=imported_eligible*plan["cost_per_start"]
        fixed=round(plan["fixed"]*(.51+.12*min(i,4))*1.03**i)
        commissioning=round(plan["capex"]*((.21,.29,.31,.19)[i] if i<4 else 0))
        refresh=round(revenue*.019)
        op=care+field+supplies+fixed
        new_wc=round(revenue*setting["working_capital_fraction"])
        cash=revenue-op-commissioning-refresh-(new_wc-working)
        working=new_wc
        accumulated+=cash
        discounted+=cash/(1+setting["discount"])**(i+1)
        peak=max(peak,-accumulated)
        annual.append({
            "plan":label,"year":year,"clinical_market":plan["clinical_market"],"domestic_starts":starts,
            "us_premium_completed":domestic[0],"us_private_covered_completed":domestic[1],"us_funded_queue_completed":domestic[2],
            "us_completed_total":sum(domestic),"international_completed":new_export,"private_premium_revenue":domestic_revenue[0],
            "private_covered_revenue":domestic_revenue[1],"appropriated_queue_revenue":domestic_revenue[2],"export_revenue":export_revenue,
            "clinical_service_revenue":revenue,"patient_supply_cost":supplies,"logistics_cost":field,"committed_monitoring_and_late_safety":care,
            "fixed_opex":fixed,"new_capital":commissioning,"capital_refresh":refresh,"ending_working_capital":working,"cashflow":cash,
            "running_npv":round(discounted),"peak_external_funding_need":peak,
        })
    score=next(row for row in annual if row["year"]==2036)
    return annual,{**score,"ten_year_npv":annual[-1]["running_npv"],"ten_year_peak_cash_deficit":annual[-1]["peak_external_funding_need"]}


def research(program):
    annual,summary=[],[]
    for label,case in program["case_budget"].items():
        costs=[]
        for index in range(program["years"]):
            year=program["first_year"]+index
            population=case["new_participants"]
            recruited=population if year==case["enroll_year"] else 0
            observed=population if 0<year-case["enroll_year"]<=3 else 0
            site=round(case["nondirect"]*(.06,.10,.16,.18,.14,.12,.09,.06,.05,.04)[index])
            enrollment_cost=recruited*case["enroll_per_person"]
            followup=observed*program["followup_per_year"]
            costs.append({"case":label,"year":year,"scenario_enrolled":recruited,"representative_observation_years_funded":observed,
                          "preparation_quality_and_site":site,"enrollment_expense":enrollment_cost,"followup_expense":followup,
                          "total_cost":site+enrollment_cost+followup})
        annual.extend(costs)
        summary.append({"case":label,"ten_year_cost":sum(r["total_cost"] for r in costs),"ten_year_present_cost":
                        round(sum(r["total_cost"]/(1+program["discount"])**i for i,r in enumerate(costs,1)))})
    return annual,summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    profiles=inherit(config["clinical"])
    networks=inherit(config["networks"])
    metrics,calendar_rows,data,trials,sites=[],[],[],[],[]
    for name,(cl,tm,net) in config["scenarios"].items():
        date=config["timelines"][tm]
        if name=="high_five_year_clock":
            date={**date,"observe":60}
        time=calendar(date,config["as_of"])
        medicine,functions,statistics=clinical(profiles[cl],config,calendar,date)
        clinical_network,venue=service(networks[net],time,config)
        score={"case":name,**medicine,**clinical_network}
        full_d246=medicine["gene_regulation_causal_variant"] if clinical_network["passes_1000_courses"] else "below"
        metrics.append({**score,"full_d246_with_service":full_d246,"result":assignment_outcome(medicine,clinical_network)})
        trials.extend({"case":name,**row} for row in statistics)
        data.extend({"case":name,**row} for row in functions)
        sites.extend({"case":name,**row} for row in venue)
        calendar_rows.append({"case":name,**time})
    for years in (2,3,5):
        time=calendar({**config["base_timeline"],"observe":years*12},config["as_of"])
        calendar_rows.append({"case":f"illustrative_{years}_year_clock",**time})
    observed={row["case"]:row for row in metrics}
    annual,summary=[],[]
    for label,plan in inherit(config["business"]["plans"]).items():
        yearly,reported=plan_financials(label,plan,config["business"],observed[plan["scenario"]])
        annual.extend(yearly)
        summary.append(reported)
    doses,spent=research(config["research"])
    settings=config["business"]
    sizing=[{"population_55_79":config["comparison_scope_age_55_79"],
             "illustrative_indication_eligible":round(config["comparison_scope_age_55_79"]*settings["domestic_clinically_relevant_fraction"]),
             "eligible_annual_us_course_tam":round(config["comparison_scope_age_55_79"]*settings["domestic_clinically_relevant_fraction"]*
                                                  settings["domestic_annual_eligible_seek_fraction"]),
             "accessible_us_course_sam":settings["domestic_systemic_sam"],
             "conditional_global_sam_ex_us_courses":settings["global_commercial_sam_outside_us"]}]
    market=[]
    planning_cases={"rehabilitation":"base_conventional","organ_specific":"central_local","systemic":"depicted_high"}
    for label,plan in planning_cases.items():
        rate=settings["plans"][plan]["list"][1]
        tam,sam=settings["comparison_markets"].get(label,(sizing[0]["eligible_annual_us_course_tam"],settings["domestic_systemic_sam"]))
        market.append({"market":label,"annual_us_course_tam":tam,"annual_us_course_sam":sam,"covered_invoice_per_completion":rate,
                       "us_market_tam":tam*rate,"us_market_sam":sam*rate})
    public=[]
    plan_catalog=inherit(settings["plans"])
    for row in annual:
        unit=plan_catalog[row["plan"]]["list"][2]
        need=row["appropriated_queue_revenue"]
        authority=round(need*settings["queue_indicative_purchase_fraction"])
        slots=authority//unit
        public.append({"plan":row["plan"],"year":row["year"],"queue_fee_per_completion":unit,
                       "conditional_funded_queue_slots":row["us_funded_queue_completed"],"queue_budget_needed":need,
                       "indicative_financed_budget":authority,"budget_gap":need-authority,"slots_under_indicative_budget":slots,
                       "all_route_completions_if_queue_capped":row["us_completed_total"]-row["us_funded_queue_completed"]+slots})
    for file,rows in {"reversal_outcomes":metrics,"clinical_calendar":calendar_rows,"functional_contrasts":data,
                      "independent_trials":trials,"site_course_records":sites,"business_annual":annual,"business_summary":summary,
                      "sponsor_research_annual":doses,"sponsor_research_summary":spent,"systemic_market_scope":sizing,
                      "reachable_markets":market,"queue_budget_annual":public}.items():
        write_rows(HERE/"projections"/f"{file}.csv",rows)
    for case in metrics:
        print(case["case"],case["result"],case["deduplicated_completed"])


if __name__=="__main__":
    main()
