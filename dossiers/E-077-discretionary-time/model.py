#!/usr/bin/env python3
"""Run primary activity, fiscal procurement and licensed operations replays."""

import json
from pathlib import Path
import sys

from diaries import base_population, classify, high_work_hours, inherited

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def deployment(config, results):
    adults = config["planning_adults"]
    for row in results:
        work = adults * row["work_reduction_primary_daily"] * 365/60
        home = adults * row["net_released_home_daily"] * 365/60
        yield {
            "case":row["case"],"covered_workers":round(adults*row["covered_work_share_all_adults"]),
            "adults_with_home_support":round(adults*row["home_support_access_share_all_adults"]),
            "adult_equivalents_accessing_organized_interests":round(adults*row["elective_activity_access_share_all_adults"]),
            "national_removed_work_hours":round(work),"annual_net_released_home_hours":round(home),
            "illustrative_value_of_paid_work_hours":round(work*config["shadow_labor_value_per_hour"]),
        }


def public(config, service):
    setup = config["public"]
    people = config["planning_adults"]
    ramps = (.07,.22,.53,1,1,1.01,1.025,1.04,1.05,1.065)
    annual, summary = [], []
    for name, plan in inherited(setup["plans"]).items():
        allocation = service.get(plan["scenario"],{})
        rows = []
        for i, scale in enumerate(ramps):
            year = setup["first_year"]+i
            work = round(people*allocation.get("covered_work_share_all_adults",0)*plan["public_work_share"]*scale)
            home = round(people*allocation.get("home_support_access_share_all_adults",0)*plan["public_home_share"]*scale)
            seats = round(people*allocation.get("elective_activity_access_share_all_adults",0)*plan["interest_share"]*scale)
            work_cost = work*setup["annual_employer_credit"]
            home_unit = setup["robot_home_support_annual"] if year>=plan["robot_year"] else setup["staff_home_support_annual"]
            home_cost = home*home_unit
            interest_cost = seats*setup["annual_interest_seat_support"]
            governance = plan["monitoring"]*(1.025**i)+33*work+39*home+18*seats
            capital = plan["startup"]*(.42,.36,.22)[i] if i<3 else 0
            total = round(governance*(1+setup["reserve"])+capital+work_cost+home_cost+interest_cost)
            envelope = round(plan["funding_2036"]*(.20+.80*scale))
            rows.append({"plan":name,"year":year,"pay_protection_subsidized_adult_slots":work,"home_support_adult_slots":home,
                         "interest_or_care_access_adult_slots":seats,"schedule_subsidies":work_cost,
                         "home_contact_support_cost":home_cost,"interest_seat_cost":interest_cost,
                         "monitoring_and_administration":round(governance),"capital":round(capital),"public_cost":total,
                         "indicative_funding":envelope,"gap":total-envelope})
        annual.extend(rows)
        point=next(r for r in rows if r["year"]==2036)
        summary.append({**point,"ten_year_cost":sum(r["public_cost"] for r in rows),"ten_year_gap":sum(r["gap"] for r in rows),
                        "ten_year_present_cost":round(sum(r["public_cost"]/(1+setup["discount"])**i for i,r in enumerate(rows,1)))})
    return annual,summary


def vendor(config):
    term, offer = config["term"],config["offer"]
    at=2036-term["first_year"]+1
    annual,summary=[],[]
    for name,case in config["cases"].items():
        us,other=plan_account_sales(offer,case,at,active_target=config["high_target"] if name=="depicted_high" else None,
                                    robotics_delay=name=="robotics_delay")
        rows=list(simulate(term,offer,case,us,other))
        annual.extend({"case":name,**r} for r in rows)
        report,end=rows[at-1],rows[-1]
        summary.append({"case":name,**report,"ten_year_npv":end["npv_including_year_zero"],
                        "ten_year_peak_deficit":end["peak_cash_deficit"]})
    return annual,summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    people,standard=base_population(config)
    scenarios=inherited(config["scenarios"])
    high=high_work_hours(people,standard,scenarios["depicted_high"])
    results,categories,groups=[],[],[]
    for name,scope in scenarios.items():
        case,cats,strata=classify(name,people,standard,config,scope,scope.get("protected_work_hours",high))
        results.append(case)
        categories.extend(cats)
        groups.extend(strata)
    public_annual,public_summary=public(config,{r["case"]:r for r in results})
    vendor_annual,vendor_summary=vendor(config["vendor"])
    for name, rows in {"time_gates":results,"activity_accounts":categories,"subgroups":groups,
                       "national_deployment":list(deployment(config,results)),
                       "public_annual":public_annual,"public_summary":public_summary,
                       "vendor_annual":vendor_annual,"vendor_summary":vendor_summary}.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for r in results:
        print(r["case"],r["exclusive_result"],r["wanted_protected_variant"])


if __name__=="__main__":
    main()
