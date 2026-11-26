#!/usr/bin/env python3
"""Run the affordability, program cash and adjacent analytics projections."""

import json
from pathlib import Path
import sys

from budgets import fixtures, inherited, score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def public(config, results):
    settings = config["public"]
    people = config["planning_households"]
    annual, summary = [], []
    by_name = {r["case"]: r for r in results}
    for name, plan in inherited(settings["plans"]).items():
        scope = by_name.get(plan["design"], {})
        rows, previous_service_users = [], 0
        for i in range(settings["years"]):
            year = settings["first_year"] + i
            ramp = (.08,.23,.58,1.0,1.0,1.01,1.02,1.03,1.04,1.05)[i]
            cash_recipients = round(people * scope.get("delivered_cash_share",0) * ramp)
            service_users = round(people * scope.get("service_access_share",0) * ramp)
            field_cases = round(cash_recipients*plan["field_fraction"])
            robots = year >= plan["robot_year"]
            field = field_cases * (settings["robot_field_unit"] if robots else settings["manual_field_unit"])
            gross_cash = cash_recipients * scope.get("net_annual_increment_per_paid_household_2026",0)
            service = (people * scope.get("equivalent_service_relief_across_all_households_2026",0)
                       * ramp * plan["service_delivery_cost_fraction_of_savings"])
            growth_units = max(0,service_users-previous_service_users)
            replacements = round(previous_service_users*plan["annual_capital_fraction"])
            capex = (growth_units+replacements)*plan["service_capital_per_case"]*(1 if robots else 1.06)
            capex += plan["startup"] * ((.42,.36,.22)[i] if i<3 else 0)
            previous_service_users = service_users
            admin = plan["fixed"]*(1.018**i) + cash_recipients*plan["variable_per_person"] + field
            total = round(gross_cash+service+capex+admin*(1+settings["reserve"]))
            funding = round(plan["public_finance_at_2036"]*(.20+.80*ramp))
            rows.append({
                "plan":name,"fy":year,"distinct_households_paid":cash_recipients,"service_households":service_users,
                "cash_to_households":round(gross_cash),"service_opex":round(service),"field_cases":field_cases,"staff_or_robot_field_cost":field,
                "program_admin":round(admin),"capital":round(capex),"total_needed":total,"modeled_public_funds":funding,"gap":total-funding,
            })
        annual.extend(rows)
        point=next(r for r in rows if r["fy"]==2036)
        summary.append({
            **point,"first_operating_decade_cost":sum(r["total_needed"] for r in rows),
            "first_operating_decade_gap":sum(r["gap"] for r in rows),
            "first_operating_decade_present_cost":round(sum(r["total_needed"]/(1+settings["discount"])**i for i,r in enumerate(rows,1))),
        })
    return annual,summary


def private(config):
    term,offer = config["term"],config["offer"]
    tick=2036-term["first_year"]+1
    annual,summary=[],[]
    for name,case in config["cases"].items():
        us,other = plan_account_sales(
            offer,case,tick,active_target=config["high_target"] if name=="depicted_high" else None,
            robotics_delay=name=="robotics_delay"
        )
        rows=list(simulate(term,offer,case,us,other))
        annual.extend({"case":name,**r} for r in rows)
        s,end=rows[tick-1],rows[-1]
        summary.append({
            "case":name,"us_active_2036":s["us_active_end"],"export_active_2036":s["non_us_active_end"],
            "revenue_2036":s["revenue_us"]+s["revenue_non_us"],"cash_2036":s["cash_flow_before_tax_debt"],
            "ten_year_npv":end["npv_including_year_zero"],"peak_cash_deficit":end["peak_cash_deficit"],
        })
    return annual,summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    results,strata=score(config)
    fiscal,summary=public(config,results)
    vendor,vendor_summary=private(config["vendor"])
    for name,rs in {
        "national_gates":results,"strata":strata,"monthly_budget_examples":list(fixtures()),"public_annual":fiscal,
        "public_summary":summary,"vendor_annual":vendor,"vendor_summary":vendor_summary
    }.items():
        write_rows(HERE/"projections"/f"{name}.csv",rs)
    print("Passing national threshold:",", ".join(r["case"] for r in results if r["outcome_at_twenty_percent"]=="passes"))


if __name__=="__main__":
    main()
