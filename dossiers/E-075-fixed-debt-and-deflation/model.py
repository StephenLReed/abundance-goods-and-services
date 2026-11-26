#!/usr/bin/env python3
"""Run fixed-debt measurement, public delivery and financing, and vendor plans."""

import json
from pathlib import Path
import sys

from debt import debt_gate, examples, inherited, sample

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def public(config, results):
    public = config["public"]
    scoped = {r["case"]:r for r in results}
    annual, summary = [], []
    ramp = (.10,.29,.47,.63,.82,1,1,1,1,1)
    bridge_ramp = {2035:.45, 2036:1, 2037:.53}
    for name, plan in inherited(public["plans"]).items():
        rows = []
        scenario = scoped[plan["scenario"]]
        for index in range(public["years"]):
            year = public["first_year"] + index
            households = round(config["original_households"] * plan["capacity"] * ramp[index])
            field_cases = round(households*plan["field_fraction"])
            field_cost = plan["robot_field"] if year>=plan["robot_year"] else plan["staff_field"]
            monitoring = plan["base_admin"] * (1.022**index) + households*plan["link_cost"] + field_cases*field_cost
            commissioning = plan["startup"]*(.52,.30,.18)[index] if index<3 else 0
            bridge_households = round(scenario["modeled_bridge_paid"]*bridge_ramp.get(year,0)) if plan.get("fund_bridge") else 0
            relief = bridge_households*config["bridge"]["per_month"]*config["bridge"]["months"]
            bridge_ops = bridge_households*97
            cost = round((monitoring+bridge_ops)*(1+public["reserve"])+commissioning+relief)
            share_bridge = .94 if plan.get("fund_bridge") else 0
            monitoring_funds = plan["annual_funds_2036"]*(1-share_bridge)*(.25+.75*ramp[index])
            bridge_funds = plan["annual_funds_2036"]*share_bridge*bridge_ramp.get(year,0)
            funds = round(monitoring_funds+bridge_funds)
            rows.append({
                "plan":name,"year":year,"frame_households_monitored":households,"field_cases":field_cases,
                "monitor_admin_link_and_field":round(monitoring),"site_and_startup":round(commissioning),
                "bridge_episodes":bridge_households,"net_household_bridge_payments":relief,
                "bridge_delivery_operations":bridge_ops,"budget_needed":cost,"indicative_available_funds":funds,"gap":cost-funds,
            })
        annual.extend(rows)
        report = next(row for row in rows if row["year"]==2036)
        summary.append({
            **report,"ten_year_budget":sum(r["budget_needed"] for r in rows),
            "ten_year_gap":sum(r["gap"] for r in rows),
            "ten_year_present_budget":round(sum(r["budget_needed"]/(1+public["discount"])**i
                                               for i,r in enumerate(rows,1))),
        })
    return annual,summary


def vendor(config):
    term, offer = config["term"], config["offer"]
    target = 2036-term["first_year"]+1
    annual, summary = [], []
    for name, case in config["cases"].items():
        us, foreign = plan_account_sales(offer,case,target,
                                       active_target=config["high_target"] if name=="depicted_high" else None,
                                       robotics_delay=name=="robotics_delay")
        series = list(simulate(term,offer,case,us,foreign))
        annual.extend({"case":name,**r} for r in series)
        at_date,end = series[target-1],series[-1]
        summary.append({"case":name,**at_date,"ten_year_npv":end["npv_including_year_zero"],
                        "ten_year_peak_deficit":end["peak_cash_deficit"]})
    return annual,summary


def main():
    settings = json.loads((HERE / "assumptions.json").read_text())
    people = list(sample(settings))
    gates, monthly, transitions = [], [], []
    for case, details in inherited(settings["scenarios"]).items():
        score, prices, movements = debt_gate(case,details,settings,people)
        gates.append(score)
        monthly.extend(prices)
        transitions.extend(movements)
    public_annual, public_summary = public(settings,gates)
    vendor_annual, vendor_summary = vendor(settings["vendor"])
    outputs = {
        "debt_gates":gates,"cpi_vintages":monthly,"contract_transitions":transitions,"amortization_examples":list(examples()),
        "public_annual":public_annual,"public_summary":public_summary,"vendor_annual":vendor_annual,"vendor_summary":vendor_summary
    }
    for name, rows in outputs.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)
    for score in gates:
        print(score["case"],score["result"])


if __name__=="__main__":
    main()
