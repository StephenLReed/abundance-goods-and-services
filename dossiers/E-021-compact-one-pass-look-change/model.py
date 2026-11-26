#!/usr/bin/env python3
"""Reproduce E-021 pairing, defined outputs and adoption limited by the parent fleet."""

import csv
import json
from math import ceil, floor, log2
from pathlib import Path
import sys

from qualification import qualify

ROOT = Path(__file__).resolve().parent
BARE = ROOT.parent/"E-020-compact-whole-face-makeup"/"projections"
sys.path.insert(0,str(ROOT.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def source_rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def cases(config):
    baseline = config["cases"]
    yield from baseline.items()
    c,h = baseline["central"],baseline["high"]
    yield "central_downside",{**c,"cost_factor":1.13,"markets_scale":.66,"price_factor":.88,"extra_returns":.046}
    yield "central_staffed",{**c,"robot_year":2046}
    yield "high_staffed",{**h,"robot_year":2046}
    yield "high_paid_repeat_shortfall",{**h,"extra_returns":.068,"paid_use_factor":.66,"repeat_factor":.71,"cost_factor":1.07}
    yield "high_price_pressure",{**h,"cost_factor":1.14,"price_factor":.80}
    yield "high_upstream_delay",{**h,"delay_parent":True}
    yield "high_upstream_limits",{**h,"capacity_basis_fraction":.46}
    yield "central_staged_partner",{**c,"only_product":"staged_kit","startup_factor":.68,"fixed_factor":.80,"capacity_capital_factor":.85}
    yield "high_recovery_shared_platform",{**h,"only_product":"recovery_five","startup_factor":.73,"fixed_factor":.78,
                                         "capacity_capital_factor":.78,"price_factor":1.075}


def parent_capacity(data,baseline,case,p,year):
    name = p["source_offer"]
    if name=="none":
        return p["us_sam"],p["us_sam"],p["non_us_sam"]
    upstream = "high_primary_launch_after_2036" if case.get("delay_parent") and name=="five_second_compact" else baseline
    annual = data[upstream,name]
    row = annual.get(year,annual[max(annual)]) if year>=min(annual) else {}
    fraction = p["eligible_attach"]*case.get("capacity_basis_fraction",1)
    return tuple(min(limit,floor(int(row.get(key,0))*fraction)) for limit,key in (
        (p["us_sam"],"us_ready_at_season_start"),(p["us_sam"],"us_installed_end"),(p["non_us_sam"],"foreign_installed_end")))


def product_finance(term,name,offer,case,baseline,parent):
    index = case["index"]
    start = offer["start"]
    if case.get("delay_parent") and offer["source_offer"]=="five_second_compact":
        start += 4
    startup = offer["initial"][index]*case.get("startup_factor",1)
    cash = npv = -startup
    peak = exposure = startup
    dom = foreign = total = blocks = wc = 0
    target = offer["targets"][index]*case["markets_scale"]
    returned = offer["returns"][index]+case.get("extra_returns",0)
    install_frac = term["lead_ship_fraction"]
    retire_frac = term["early_retirement_fraction"]
    fee = offer["prices"][index]*case["price_factor"]
    paid_attach = offer["billable_per_active"][index]*case.get("paid_use_factor",1)
    retained_fraction = offer["repeat"][index]*case.get("repeat_factor",1)
    for yr in range(offer["start"],start+term["years"]):
        op_age = max(0,yr-start+1)
        scale_year = offer["start"]+op_age-1
        desired = round(target*term["ramp"][scale_year-term["ramp_year_zero"]]) if op_age else 0
        ready_max,dom_max,foreign_max = parent_capacity(parent,baseline,case,offer,yr)
        attrited = max(round(dom*offer["retirement"]),dom-dom_max)
        attrited_ex = max(round(foreign*offer["retirement"]),foreign-foreign_max)
        incumbent = dom-attrited*retire_frac
        match = min(ready_max,desired)
        can_ship = offer["limit"][index]
        gross_max = max(0,ceil((dom_max-dom+attrited)/(1-returned)))
        new_gross = min(can_ship,gross_max,max(0,ceil((match-incumbent)/(install_frac*(1-returned)))))
        need_export = round(new_gross*case["export_ratio"]) if op_age>=3 else 0
        max_export = max(0,ceil((foreign_max-foreign+attrited_ex)/(1-returned)))
        gross_ex = min(can_ship-new_gross,need_export,max_export)
        buyer_return = max(round(new_gross*returned),dom-attrited+new_gross-dom_max)
        ex_return = max(round(gross_ex*returned),foreign-attrited_ex+gross_ex-foreign_max)
        new_net = new_gross-buyer_return
        ex_net = gross_ex-ex_return
        us_ready = min(ready_max,floor(incumbent+new_net*install_frac))
        us_end = dom-attrited+new_net
        ex_end = foreign-attrited_ex+ex_net
        manufactured = new_gross+gross_ex

        needed = max(blocks,ceil(manufactured/offer["block"]))
        capex = (needed-blocks)*offer["block_capital"]*case.get("capacity_capital_factor",1)
        blocks = needed
        double = log2(max(offer["reference"],total+manufactured/2)/offer["reference"])
        learned = offer["learnable_factory_cost"]*offer["learning_ratio"]**double
        auto = op_age>0 and yr>=case["robot_year"]
        unit_cost = (offer["minimum_factory_cost"]+learned+offer["shipping_service_warranty"]
                     -(offer["physical_saving"] if auto else 0))*case["cost_factor"]
        refill_cost = (offer["billed_use_cost"]-(offer["billed_use_saving"] if auto else 0))*case["cost_factor"]
        total += manufactured
        us_uses = round((us_end+dom)/2*paid_attach)
        export_uses = round((ex_end+foreign)/2*paid_attach)

        fx = term["foreign_price_ratio"]
        hardware = fee*(new_net+ex_net*fx)
        refills = offer["billed_use_price"]*(us_uses+export_uses*fx)
        receipts = hardware+refills
        variable = manufactured*unit_cost+(us_uses+export_uses)*refill_cost
        fixed = (offer["fixed"][index]*1.044**(op_age-1)+blocks*offer["block_ops"])*case.get("fixed_factor",1) if op_age and target else 0
        new_wc = receipts*term["wc_revenue_share"]
        change_wc = new_wc-wc
        annual_cash = receipts-variable-fixed-capex-change_wc
        exposure = max(exposure,-cash+capex+(variable+fixed)*term["pre_receipts_operating_share"])
        cash += annual_cash
        npv += annual_cash/(1+term["discount"])**(yr-offer["start"]+1)
        peak = max(peak,-cash)

        yield {"product":name,"year":yr,"operating_year":op_age,"us_target_ready":desired,"max_matched_us_parent_ready":ready_max,
               "eligible_parent_us_end":dom_max,"eligible_parent_non_us_end":foreign_max,"us_ready":us_ready,"us_installed_end":us_end,
               "us_repeat_homes":floor(us_ready*retained_fraction),"us_new_gross":new_gross,"us_refunded":buyer_return,"us_exits":attrited,
               "non_us_installed_end":ex_end,"non_us_new_gross":gross_ex,"non_us_refunded":ex_return,"non_us_exits":attrited_ex,
               "cumulative_gross_module_output":total,"annual_factory_capacity":blocks*offer["block"],"paid_us_uses":us_uses,
               "paid_non_us_uses":export_uses,"staffed_assembly":not auto,"net_unit_price":round(fee,2),"gross_unit_cost":round(unit_cost,2),
               "direct_cost_per_paid_use":round(refill_cost,2),"equipment_revenue":round(hardware),"consumable_revenue":round(refills),
               "total_revenue":round(receipts),"variable_cash_cost":round(variable),"fixed_cash_cost":round(fixed),"new_capacity_capital":round(capex),
               "working_capital":round(new_wc),"change_working_capital":round(change_wc),"cash_flow":round(annual_cash),
               "year_zero_investment":round(startup),"cumulative_cash":round(cash),"npv":round(npv),"peak_cash_need":round(peak),
               "peak_pre_receipt_need":round(exposure)}
        dom,foreign,wc = us_end,ex_end,new_wc


def markets(config):
    for k,p in config["products"].items():
        offer = p["prices"][1]
        localization = config["term"]["foreign_price_ratio"]
        yield {"offer":k,"unit":"eligible hardware installations or paid upgrades","us_tam":p["us_tam"],"us_sam":p["us_sam"],
               "selected_non_us_sam":p["non_us_sam"],"domestic_list":offer,"us_tam_value":p["us_tam"]*offer,
               "us_sam_value":p["us_sam"]*offer,"non_us_sam_value":round(p["non_us_sam"]*offer*localization)}
    p = config["adjacent"]["offer"]
    fee = p["annual_us_fee"]
    yield {"offer":"product_scope_assurance","unit":"annual independent accounts","us_tam":p["us_tam"],"us_sam":p["us_sam"],
           "selected_non_us_sam":p["export_sam"],"domestic_list":fee,"us_tam_value":p["us_tam"]*fee,"us_sam_value":p["us_sam"]*fee,
           "non_us_sam_value":round(p["export_sam"]*fee*p["export_price_fraction"])}


def worlds(raw):
    proofs = {x["case"]:x for x in raw}
    for name,paths in (
        ("base",["staged"]),("central",["staged"]),
        ("relaxed_compact_with_staged",["relaxed_compact","staged"]),
        ("depicted_high",["compatible_overlay","staged"]),
        ("depicted_high_plus_physical_replacement",["local_recovery","staged"]),
        ("depicted_high_with_verified_third_party",["independent_third_party","staged"]),
        ("strict_joint_extensions",["local_recovery_and_third_party","staged"]),
        ("whole_face_clear_first",["serial_clear_before_any_placement","staged"]),
        ("fast_literal",["three_second_overlay","staged"]),
        ("insufficient_clock_on_overcoat",["task_specific_scan_omitted_from_clock","staged"]),
        ("failed_geometry_no_alternate",["same_parent_but_outside_current_geometry"]),
    ):
        rows = [proofs[k] for k in paths]
        results = {k:any(r[k] for r in rows) for k in rows[0] if k.startswith(("paired_","matched_"))}
        strict = results["paired_paid_compatible_five"]
        alternative = results["matched_staged_180"]
        yield {"world":name,"evidence_fixtures":"|".join(paths),**results,"ordered_staged_only":alternative and not strict,
               "coexisting_strict_and_staged":strict and alternative,
               "highest_outcome":"strict" if strict else "staged" if alternative else "remaining"}


def optics():
    for contrast in (.15,.25,.50,.80):
        yield {"kind":"optical_sensitivity","condition":f"old/new contrast {contrast:g} under linear mixing", "unit":"effective old optical fraction",
               "value":round(.02/contrast,6)}
    for clock in (3,5,60,180):
        yield {"kind":"serial_clearance_budget","condition":f"{clock} s total, 2.5 s fresh placement, 0.8 s checks and settling",
               "unit":"seconds remaining","value":round(clock-3.3,5)}
    for relative in (.90,.97,.99):
        yield {"kind":"independent_seven_site_recovery_reference","condition":f"each region success probability {relative:g}",
               "unit":"fraction","value":round(relative**7,7)}
    for weight in (8,12,21,27):
        yield {"kind":"loaded_headroom","condition":f"net new module mass {weight:g} g on 321 g bare reference",
               "unit":"grams remaining of 350 g","value":29-weight}


def adjacent(config):
    package = config["adjacent"]
    term,offer = package["term"],package["offer"]
    year = 2036-term["first_year"]+1
    ledger,report = [],[]
    for name,case in package["cases"].items():
        us,outer = plan_account_sales(offer,case,year,robotics_delay=name=="robotics_delay")
        rows = list(simulate(term,offer,case,us,outer))
        ledger.extend({"case":name,**r} for r in rows)
        report.append({"case":name,**rows[year-1],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                       "ten_year_peak_need":rows[-1]["peak_cash_deficit"]})
    return ledger,report


def main():
    config = json.loads((ROOT/"assumptions.json").read_text())
    parents = {}
    home = {(x["case"],x["supplier"],x["home"]):x for x in source_rows(BARE/"home_gates.csv")}
    offer = {(x["case"],x["supplier"]):x for x in source_rows(BARE/"offer_gates.csv")}
    for r in source_rows(BARE/"annual.csv"):
        parents.setdefault((r["case"],r["offer"]),{})[int(r["year"])] = r
    evidence = qualify(home,offer)

    full, reports = [],[]
    for case,conditions in cases(config):
        baseline = ("base","central","high")[conditions["index"]]
        for key,offer in config["products"].items():
            if conditions.get("only_product",key)!=key:
                continue
            book = list(product_finance(config["term"],key,offer,conditions,baseline,parents))
            full.extend({"case":case,**r} for r in book)
            current = next(r for r in book if r["year"]==2036)
            reports.append({"case":case,**current,"last_year":book[-1]["year"],"ten_year_npv":book[-1]["npv"],
                            "ten_year_peak_need":book[-1]["peak_cash_need"],"ten_year_pre_receipt_peak":book[-1]["peak_pre_receipt_need"]})
    adj,adj_summary = adjacent(config)
    results = {**evidence,"worlds":list(worlds(evidence["qualification"])),"engineering":list(optics()),"markets":list(markets(config)),
               "annual":full,"summary":reports,"adjacent_annual":adj,"adjacent_summary":adj_summary}
    for name,rows in results.items():
        write_rows(ROOT/"projections"/f"{name}.csv",rows)
    for row in results["worlds"]:
        print(row["world"],row["highest_outcome"])


if __name__=="__main__":
    main()
