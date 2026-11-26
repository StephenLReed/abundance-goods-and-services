#!/usr/bin/env python3
"""Run the distribution tests and independent fiscal and subscription plans."""

import json
from pathlib import Path
from statistics import mean
import sys

from distributions import base_income, incomes, inherited, service_fixture, services, solve_income, wealth

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def combined(gates):
    income, wealth, service = (gates[label] for label in ("income_gate","wealth_gate","service_gate"))
    if income==wealth==service=="passes":
        return "income_wealth_and_provision"
    if "unresolved" in (income,wealth,service) and "below" not in (income,wealth,service):
        return "conjunction_unresolved"
    if income==wealth=="passes" and service=="below":
        return "income_and_wealth_without_qualifying_provision"
    if service=="passes" and income=="passes":
        return "provision_and_income_without_wealth_pass"
    if service=="passes":
        return "provision_without_income_pass"
    return "remaining"


def public(config, service_costs, grants):
    params = config["public"]
    categories_by_case = {}
    for r in service_costs:
        categories_by_case.setdefault(r["case"],[]).append(r)
    ramps = (.07,.21,.56,1,1,1.015,1.03,1.04,1.05,1.06)
    annual,summary,categories=[],[],[]
    for name,plan in inherited(params["plans"]).items():
        source = grants.get(plan["scenario"],{})
        rows=[]
        for i in range(params["years"]):
            year = params["first_year"]+i
            ramp = ramps[i]
            served = round(source.get("households_with_expansion_service",0)*ramp)
            field = round(served*params["field_fraction"])
            cash_households = round(config["us_households"]*params["household_cash_delivery"]*ramp) if plan["pay_cash"] else 0
            payments = cash_households*source.get("annual_cash_per_delivered_household",0)
            asset_households = round(plan.get("asset_pilot_households",0)*ramp)
            asset_grants = asset_households*plan.get("asset_grant_per_household",0)
            cost_fraction = plan.get("service_provider_cost_to_relief",params["service_provider_cost_to_relief"])
            service_cost = 0
            for service in categories_by_case.get(plan["scenario"],[]):
                supplier_budget = round(service["annual_cost_reduction_at_verified_use"]*ramp*cost_fraction)
                service_cost += supplier_budget
                categories.append({"plan":name,"year":year,"essential_service":service["essential_service"],
                                   "subsidized_households":round(service["households_receiving_new_support"]*ramp),
                                   "supplier_expense":supplier_budget})
            field_cost = field*(126 if year>=plan["robot_year"] else 158)
            admin = plan["fixed_admin"]*(1.02**i)+field_cost+served*26+cash_households*12+asset_households*22
            capital = plan["startup"]*(.35,.40,.25)[i] if i<3 else 0
            needed = round(payments+asset_grants+service_cost+admin*(1+params["reserve"])+capital)
            envelope = round(plan["funding_2036"]*(.22+.78*ramp))
            row = {"plan":name,"year":year,"households_using_incremental_services":served,
                   "cash_households":cash_households,"net_cash_grants":payments,"essential_services_cost":service_cost,
                   "asset_access_households":asset_households,"restricted_asset_deposits":asset_grants,
                   "field_cases":field,"field_spend":field_cost,"administration":round(admin),"commissioning":round(capital),
                   "budget_needed":needed,"indicative_funding":envelope,"gap":needed-envelope}
            rows.append(row)
        annual.extend(rows)
        current=next(r for r in rows if r["year"]==2036)
        summary.append({**current,"ten_year_cost":sum(r["budget_needed"] for r in rows),"ten_year_gap":sum(r["gap"] for r in rows),
                        "ten_year_present_cost":round(sum(r["budget_needed"]/(1+params["discount"])**i
                                                          for i,r in enumerate(rows,1)))})
    return annual,summary,categories


def vendor(settings):
    term,offer=settings["term"],settings["offer"]
    score_at=2036-term["first_year"]+1
    annual,summary=[],[]
    for name,case in settings["cases"].items():
        us,export=plan_account_sales(offer,case,score_at,
                                     active_target=settings["high_target"] if name=="depicted_high" else None,
                                     robotics_delay=name=="robotics_delay")
        rows=list(simulate(term,offer,case,us,export))
        annual.extend({"case":name,**r} for r in rows)
        point,end=rows[score_at-1],rows[-1]
        summary.append({"case":name,**point,"ten_year_npv":end["npv_including_year_zero"],
                        "ten_year_peak_deficit":end["peak_cash_deficit"]})
    return annual,summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    reference=config["reference"]
    baseline=base_income(mean(reference["income_gini"]),mean(reference["income_p10_2025_dollars"])*reference["source_to_2026"],8000)
    sample=list(service_fixture(config["fixture_households"],config["services"]))
    suite=inherited(config["scenarios"])
    high_cash=solve_income(config,suite["depicted_high"],baseline)
    components,income_data,wealth_data,service_data,wealth_scale=[],[],[],[],[]
    for name,details in suite.items():
        cash=high_cash if details.get("solve_cash") else details["cash"]
        income,income_rows=incomes(name,details,config,cash)
        assets,asset_rows=wealth(name,details,reference)
        provision,category=services(name,details,config,sample)
        row={"case":name,**income,**assets,**provision}
        components.append({**row,"joint_result":combined(row)})
        income_data.extend(income_rows)
        wealth_data.extend(asset_rows)
        service_data.extend(category)
        total = config["illustrative_final_net_wealth_2026"]
        wealth_scale.append({"case":name,"illustrative_final_total_net_wealth":total,
                             "top_ownership_change_vs_unchanged_share":round(-total*assets["wealth_top_share_reduction"]),
                             "bottom_ownership_change_vs_unchanged_share":round(total*(assets["wealth_bottom_final"]-assets["wealth_bottom_initial"]))
                             if assets["wealth_bottom_final"]!="" else ""})
    public_annual,public_summary,public_services=public(config,service_data,{r["case"]:r for r in components})
    vendor_annual,vendor_summary=vendor(config["vendor"])
    for name, rows in {
        "distribution_gates":components,"income_endpoints":income_data,"wealth_quarters":wealth_data,
        "service_results":service_data,"public_annual":public_annual,"public_summary":public_summary,"wealth_scale":wealth_scale,
        "public_provider_budgets":public_services,"vendor_annual":vendor_annual,"vendor_summary":vendor_summary
    }.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for row in components:
        print(row["case"],row["joint_result"])


if __name__=="__main__":
    main()
