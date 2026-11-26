#!/usr/bin/env python3
"""Replay observed purchasing conditions and independent channel economics."""

import json
from math import ceil
from pathlib import Path
import sys

from substitution import backsolve, calculate, consumer_units, inherit

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


def addressable(spec, population):
    for name, offer in spec.items():
        eligible = population*offer["tam_eligible_cu_fraction"]
        orders = eligible*offer["tam_annual_paid_units"]
        gmv = orders*offer["business_ticket"]
        m = offer["sam_tam_fraction"]
        yield {"market":name,"us_tam_consumer_unit_equivalents":round(eligible),"us_tam_orders":round(orders),"us_tam_gmv":round(gmv),
               "us_sam_orders":round(orders*m),"us_sam_gmv":round(gmv*m),
               "us_tam_net_fee":round(gmv*offer["business_take"]),"us_sam_net_fee":round(gmv*m*offer["business_take"])}


def organizations(settings, plan):
    keep = 1-settings["org_churn"]
    year_2036 = 2036-settings["first_year"]
    start = settings["org_ramp"]
    benchmark = sum(weight * keep ** (year_2036-i) for i,weight in enumerate(start[:year_2036+1]))
    enrolled = 0
    for weight in start:
        former = enrolled
        joined = ceil(weight*plan["org_target"]/benchmark)
        enrolled = round(former*keep)+joined
        yield enrolled, joined, (former+enrolled)/2


def annual_cash(name, spec, settings, plan):
    multiplier=plan["cost_scale"]
    wealth = npv = -settings["initial_capital"]*multiplier
    funding = -wealth
    balance_working_capital = 0
    for i,(scale,contract) in enumerate(zip(settings["scale"],organizations(settings,plan),strict=True)):
        year = settings["first_year"]+i
        inspection = settings["robot_field_unit"] if year>=plan["robot_year"] else settings["manual_field_unit"]
        us_orders = [round(q*scale) for q in plan["business_orders"]]
        export_orders = [round(q*plan["export_fraction"]) if i>=3 else 0 for q in us_orders]
        active, joining, contracted = contract
        channels=[]
        for (market,offer), us, export in zip(spec.items(),us_orders,export_orders,strict=True):
            gmv = (us+export*.88)*offer["business_ticket"]
            income = gmv*offer["business_take"]
            expenses = (gmv*settings["payments_pct"]+(us+export)*(offer["direct_support"]+
                        offer["physical_fraction"]*inspection))*multiplier
            channels.append((market,us,export,gmv,income,expenses))
        org_revenue = contracted*settings["org_fee"]
        org_expenses=multiplier*(contracted*settings["org_service"]+joining*settings["org_onboard"])
        total_marketplace_gmv=sum(s[3] for s in channels)
        total_revenue=sum(s[4] for s in channels)+org_revenue
        total_variable=sum(s[5] for s in channels)+org_expenses
        fixed = settings["fixed_opex"]*(1+settings["fixed_growth"])**i*multiplier
        capex=total_revenue*settings["capital_pct"]
        wc=total_revenue*settings["working_capital_share"]
        cash=total_revenue-total_variable-fixed-capex-wc+balance_working_capital
        balance_working_capital=wc
        wealth+=cash
        funding=max(funding,-wealth)
        npv+=cash/(1+settings["discount"])**(i+1)
        basis={"case":name,"year":year}
        current={
            **basis,"us_orders":sum(us_orders),"export_orders":sum(export_orders),"active_organization_accounts":active,
            "new_organization_accounts":joining,"firm_gmv":round(total_marketplace_gmv),"org_revenue":round(org_revenue),
            "total_revenue":round(total_revenue),"direct_cost":round(total_variable),"fixed_opex":round(fixed),
            "capital_expense":round(capex),"ending_working_capital":round(wc),"cash_flow":round(cash),
            "cumulative_cash":round(wealth),"peak_cash_deficit":round(funding),"npv":round(npv),
        }
        segments=[{**basis,"channel":offer,"us_orders":us,"export_orders":export,
                   "billable_org_years":0,"gmv":round(gmv),"revenue":round(rev),"direct_cost":round(cost),
                   "direct_contribution":round(rev-cost)} for offer,us,export,gmv,rev,cost in channels]
        segments.append({**basis,"channel":"organization_audit_and_licensing","us_orders":0,"export_orders":0,
                         "billable_org_years":contracted,"gmv":0,"revenue":round(org_revenue),"direct_cost":round(org_expenses),
                         "direct_contribution":round(org_revenue-org_expenses)})
        yield current,segments


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    spec=config["sets"]
    sample=list(consumer_units(config))
    suite=inherit(config["scenarios"])
    high_factor=backsolve(spec,suite["depicted_high"],sample)
    results,sets,participation,annual,lines,summary=[],[],[],[],[],[]
    for name,design in suite.items():
        factor=high_factor if design.get("substitution_target_pp") is not None else 1
        plan={**design,"locked_switch_factor":factor}
        finding,market=calculate(spec,plan,sample)
        results.append({"case":name,"scenario_switch_multiplier":factor,**finding})
        sets.extend({"case":name,**row} for row in market)
        for band in ("lower","middle","upper"):
            subset=[r for r in sample if r[2]==band]
            group,_=calculate(spec,plan,subset)
            participation.append({"case":name,"income_band":band,"synthetic_consumer_units":len(subset),
                                  "initial_paid_access":group["initial_scarce_paid_participation"],
                                  "later_paid_access":group["final_scarce_paid_participation"],
                                  "reference_share_change_pp":group["reference_share_change_pp"]})
        if name not in ("base","central","depicted_high","high_robotics_delay","downside"):
            continue
        current=[]
        for row, segments in annual_cash(name,spec,config["business"],plan):
            current.append(row)
            lines.extend(segments)
        annual.extend(current)
        point=next(row for row in current if row["year"]==2036)
        summary.append({**point,"ten_year_npv":current[-1]["npv"],"ten_year_peak_deficit":current[-1]["peak_cash_deficit"]})
    for name, rows in {"spending_gates":results,"matched_set_outcomes":sets,"participation_by_income":participation,
                       "market_size":list(addressable(spec,config["planning_consumer_units"])),"annual_business":annual,
                       "channel_economics":lines,"business_summary":summary}.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for outcome in results:
        print(outcome["case"],outcome["strict_result"],outcome["reference_share_change_pp"])


if __name__=="__main__":
    main()
