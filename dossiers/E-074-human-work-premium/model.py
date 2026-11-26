#!/usr/bin/env python3
"""Replay period-specific audit outcomes and AI-native business economics."""

import json
from math import ceil
from pathlib import Path
import sys

from market_test import audit_case, resolve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


def addressable(config):
    for name, spec in config["classes"].items():
        orders = round(spec["tam_buyers"] * spec["tam_annual_orders"])
        sam = round(orders * spec["sam_fraction"])
        yield {
            "class":name, "reachable_us_household_equivalents":spec["tam_buyers"],
            "orders_tam":orders,"us_gmv_tam":orders*spec["ticket"],
            "take_fee_tam":round(orders*spec["ticket"]*config["marketplace_take"]),
            "orders_sam":sam,"us_gmv_sam":sam*spec["ticket"],
            "take_fee_sam":round(sam*spec["ticket"]*config["marketplace_take"]),
        }


def active_plan(config, details):
    weights = config["annual_new_buyers_org_weight"]
    keep = 1 - config["annual_org_churn"]
    target_year_index = config["scored_year"]-config["first_year"]
    base = sum(w * keep ** (target_year_index-i) for i,w in enumerate(weights[:target_year_index+1]))
    new_plan = [ceil(w * details["partner_org_target"] / base) for w in weights]
    active = 0
    for new in new_plan:
        opening = active
        active = round(opening*keep) + new
        yield new, active, (opening+active)/2


def financials(name, d, config):
    prior_wc = 0
    fixed_start = config["fixed_opex_start"]
    risk = d["risk_cost_scale"]
    cumulative = npv = -config["startup_capital"] * risk
    deficit = -cumulative
    classes = list(config["classes"].items())
    schedules = zip(config["annual_order_scale"],active_plan(config,d),strict=True)
    for i, (volume_scale,(org_new,org_active,billable)) in enumerate(schedules,1):
        year = config["first_year"]+i-1
        orders = [round(a*volume_scale) for a in d["paid_orders_2036"]]
        physical_cost = config["field_inspection_per_order_robot"] if year>=d["robot_year"] else config["field_inspection_per_order_human"]
        segments = []
        for q, (offer, spec), eligible in zip(orders, classes, config["field_eligible_fraction_by_class"], strict=True):
            gross = q * spec["ticket"] * d["price_multiplier"]
            direct_cost = risk * (gross * config["payment_fraction_of_gmv"]
                                  + q * (config["support_per_order"] + eligible * physical_cost))
            segments.append((offer, q, gross, gross * config["marketplace_take"], direct_cost))
        gmv = sum(s[2] for s in segments)
        fee = sum(s[3] for s in segments)
        subscriptions = billable*config["base_org_fee"]*d["price_multiplier"]
        revenue = fee+subscriptions
        org_cost = risk * (billable * config["org_servicing_per_year"] + org_new * config["org_setup_cost"])
        segments.append(("independent_org_licenses", billable, 0, subscriptions, org_cost))
        variable = sum(s[4] for s in segments)
        fixed = fixed_start*(1+config["fixed_opex_growth"])**(i-1)*risk
        capex = revenue*config["annual_capex_fraction_of_revenue"]
        wc = revenue*config["working_capital_fraction"]
        cash = revenue-variable-fixed-capex-wc+prior_wc
        prior_wc=wc
        cumulative+=cash
        npv += cash/(1+config["discount_rate"])**i
        deficit=max(deficit,-cumulative)
        yield {
            "case":name,"year":year,"handwork_orders":orders[0],"live_orders":orders[1],"attentive_orders":orders[2],
            "total_orders":sum(orders),"gross_marketplace_value":round(gmv),"active_paying_organizations":org_active,
            "new_paying_organizations":org_new,"billable_account_years":billable,"take_fee_revenue":round(fee),
            "subscription_revenue":round(subscriptions),"total_revenue":round(revenue),"cash_variable_cost":round(variable),
            "cash_fixed_cost":round(fixed),"cash_capex":round(capex),"working_capital":round(wc),
            "cash_flow_before_tax_and_debt":round(cash),"closing_cumulative_cash":round(cumulative),
            "peak_cash_deficit_to_date":round(deficit),"npv_to_date":round(npv),
        }, [{"case": name, "year": year, "embodiment": offer,
             "orders_or_billable_org_years": units, "gross_marketplace_value": round(gross),
             "revenue": round(rev), "direct_cost": round(cost),
             "cash_contribution_before_fixed_cost": round(rev-cost)}
            for offer, units, gross, rev, cost in segments]


def main():
    params=json.loads((HERE/"assumptions.json").read_text())
    scenarios, gates, estimates, panel, status, annual, summary, segments = {}, [], [], [], [], [], [], []
    for name, spec in params["cases"].items():
        d=scenarios[name]={**scenarios.get(spec.get("inherit"),{}),**spec}
        measure, pairs, prestige = audit_case(name,d,params["classes"])
        gates.append(resolve(name,measure))
        estimates.extend(measure)
        panel.extend(pairs)
        status.extend(prestige)
        if name in {"high_price_only","high_provenance_loss","high_comparator_free"}:
            continue
        rows=[]
        for row, channels in financials(name,d,params):
            rows.append(row)
            segments.extend(channels)
        annual.extend(rows)
        point=next(r for r in rows if r["year"]==params["scored_year"])
        summary.append({**point,"ten_year_npv":rows[-1]["npv_to_date"],
                        "ten_year_peak_cash_deficit":rows[-1]["peak_cash_deficit_to_date"]})
    for name,rows in {
        "market_outcomes":gates,"class_results":estimates,"comparable_offer_pairs":panel,"prestige_experiments":status,
        "market_size":list(addressable(params)),"business_annual":annual,"business_summary":summary,
        "embodiment_economics":segments,
    }.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for row in gates:
        print(row["case"], row["result"])


if __name__=="__main__":
    main()
