#!/usr/bin/env python3
"""Replay removal and skin care, parent mode evidence and standalone or attached cash."""

import csv
import json
from math import ceil, floor, log2
from pathlib import Path
import sys

from qualification import classify

HERE=Path(__file__).resolve().parent
APPLICATION=HERE.parent/"E-020-compact-whole-face-makeup"/"projections"
CHANGE=HERE.parent/"E-021-compact-one-pass-look-change"/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def csv_rows(file):
    with file.open(newline="") as stream:
        return list(csv.DictReader(stream))


def trials(config):
    yield from config["cases"].items()
    c,h = (config["cases"][name] for name in ("central","high"))
    yield "central_staffed",{**c,"qualified_robots":2046}
    yield "central_downside",{**c,"demand":.61,"unit_cost":1.15,"price_multiplier":.88,"returns_delta":.049}
    yield "high_staffed",{**h,"qualified_robots":2046}
    yield "high_missed_repeat_and_refill",{**h,"repeat_factor":.73,"paid_factor":.62,"unit_cost":1.07,"returns_delta":.057}
    yield "high_price_pressure",{**h,"price_multiplier":.82,"unit_cost":1.14}
    yield "high_manufacturing_delay",{**h,"cap_factor":.31}
    yield "joint_identity_shortfall",{**h,"restrict_to":"joint_mode_upgrade","matched_fraction":.43}
    yield "joint_parent_delay",{**h,"restrict_to":"joint_mode_upgrade","parent_delay":4}
    yield "central_guided_license",{**c,"restrict_to":"guided_fixture","startup_factor":.73,"fixed_factor":.75,"tooling_factor":.83}


def respective_row(book,year):
    return book.get(year,book[max(book)]) if year>=min(book) else {}


def capacities(p,case,parents,year):
    ceilings = (p["us_sam"],p["us_sam"],p["foreign_sam"])
    if not p.get("uses_same_platform"):
        return ceilings
    level = ("base","central","high")[case["level"]]
    app = "high_primary_launch_after_2036" if case.get("parent_delay") else level
    change = "high_upstream_delay" if case.get("parent_delay") else level
    app_current = respective_row(parents["application"][app],year)
    change_current = respective_row(parents["change"][change],year)
    app_keys = ("us_ready_at_season_start","us_installed_end","foreign_installed_end")
    change_keys = ("us_ready","us_installed_end","non_us_installed_end")
    factor = p["joint_compatible_fraction"]*case.get("matched_fraction",1)
    return tuple(min(cap, floor(factor*min(int(app_current.get(a,0)),int(change_current.get(c,0)))))
                 for cap,a,c in zip(ceilings,app_keys,change_keys,strict=True))


def hardware(term,case,p,product,parents):
    k = case["level"]
    planned = p["ready_2036"][k]*case["demand"]
    start = p["first_year"]+case.get("parent_delay",0)
    startup = p["initial"][k]*case.get("startup_factor",1)
    running = npv = -startup
    peak = exposure = startup
    domestic = abroad = blocks = wc = gross_all = 0
    returned = p["return_rate"][k]+case.get("returns_delta",0)
    target_repeat = p["repeat"][k]*case.get("repeat_factor",1)
    price = p["prices"][k]*case["price_multiplier"]
    uses_per_home = p["refill_uses"][k]*case.get("paid_factor",1)
    capacity = floor(p["maximum_annual_ship"][k]*case.get("cap_factor",1))
    fraction = term["placed_fraction"]
    foreign_price = term["international_receipts"]
    for year in range(p["first_year"],start+term["years"]):
        life = max(0,year-start+1)
        scale_year = p["first_year"]+life-1
        goal = round(planned*term["scale"][scale_year-term["base_year"]]) if life else 0
        eligible_ready,eligible_end,eligible_abroad = capacities(p,case,parents,year)
        exits = max(round(domestic*p["exit_rate"]),domestic-eligible_end)
        exits_abroad = max(round(abroad*p["exit_rate"]),abroad-eligible_abroad)
        now_dom,now_intl = domestic-exits,abroad-exits_abroad
        seasonal_start = domestic-exits*term["early_exit_share"]
        fills = max(0,ceil((min(goal,eligible_ready)-seasonal_start)/(fraction*(1-returned))))
        gross_in = min(capacity,fills,ceil((eligible_end-now_dom)/(1-returned)))
        foreign_orders = round(gross_in*case["export_fraction"]) if life>=3 else 0
        gross_out = min(capacity-gross_in,foreign_orders,ceil((eligible_abroad-now_intl)/(1-returned)))
        credit_in = max(round(gross_in*returned),gross_in+now_dom-eligible_end)
        credit_out = max(round(gross_out*returned),gross_out+now_intl-eligible_abroad)
        net_in,net_out = gross_in-credit_in,gross_out-credit_out
        end_dom,end_intl = now_dom+net_in,now_intl+net_out
        ready = min(eligible_ready,floor(seasonal_start+net_in*fraction))

        out = gross_in+gross_out
        next_blocks = max(blocks,ceil(out/p["block_output"]))
        plant = (next_blocks-blocks)*p["block_cost"]*case.get("tooling_factor",1)
        blocks = next_blocks
        doublings = log2(max(p["learning_at"],gross_all+out/2)/p["learning_at"])
        component = p["learning_base"]*p["learning_ratio"]**doublings
        auto = life>0 and year>=case["qualified_robots"]
        unit_cost = (p["factory_floor"]+component+p["shipping_warranty"]-(p["robot_saving"] if auto else 0))*case["unit_cost"]
        refill_cost = (p["refill_cost"]-(p["robot_refill_saving"] if auto else 0))*case["unit_cost"]
        gross_all += out
        domestic_uses = round((domestic+end_dom)/2*uses_per_home)
        export_uses = round((abroad+end_intl)/2*uses_per_home)
        sales = price*(net_in+net_out*foreign_price)
        refills = p["refill_price"]*(domestic_uses+export_uses*foreign_price)
        revenue = sales+refills
        variable = out*unit_cost+(domestic_uses+export_uses)*refill_cost
        fixed = ((p["fixed"][k]*1.042**(life-1)+blocks*p["block_ops"])*case.get("fixed_factor",1)) if life and planned else 0
        nwc = revenue*term["working_capital"]
        delta = nwc-wc
        net = revenue-variable-fixed-plant-delta
        exposure = max(exposure,-running+plant+term["pre_collection_share"]*(variable+fixed))
        running += net
        peak = max(peak,-running)
        npv += net/(1+term["discount"])**(year-p["first_year"]+1)

        yield {"product":product,"year":year,"operating_year":life,"us_ready_target":goal,"us_eligible_ready_ceiling":eligible_ready,
               "us_eligible_end_ceiling":eligible_end,"foreign_eligible_end_ceiling":eligible_abroad,"us_ready":ready,
               "us_repeat_households":floor(ready*target_repeat),"us_gross_shipped":gross_in,"us_returned":credit_in,"us_stock_exits":exits,
               "us_active_end":end_dom,"foreign_gross_shipped":gross_out,"foreign_returned":credit_out,"foreign_stock_exits":exits_abroad,
               "foreign_active_end":end_intl,"gross_world_cumulative":gross_all,"factory_capacity":blocks*p["block_output"],
               "us_paid_consumable_uses":domestic_uses,"foreign_paid_consumable_uses":export_uses,"qualified_factory_robots":auto,
               "price_per_kept_us_unit":round(price,2),"delivered_cost_per_gross_unit":round(unit_cost,2),"cost_per_paid_use":round(refill_cost,2),
               "hardware_receipts":round(sales),"refill_receipts":round(refills),"total_receipts":round(revenue),
               "variable_cash":round(variable),"fixed_cash":round(fixed),"plant_capex":round(plant),"cash_working_capital":round(nwc),
               "change_wc":round(delta),"annual_cash":round(net),"startup_cost":round(startup),"cumulative_cash":round(running),
               "discounted_total":round(npv),"peak_cash":round(peak),"peak_before_collections":round(exposure)}
        domestic,abroad,wc = end_dom,end_intl,nwc


def worlds(data):
    r = {x["case"]:x for x in data}
    for name,paths in (
        ("base",("paid_manual",)),("central",("paid_fitted","paid_manual","noncontact_partial")),
        ("depicted_high",("noncontact_full","paid_fitted","paid_manual")),
        ("five_seconds",("noncontact_five_seconds","paid_fitted","paid_manual")),
        ("resistant_and_lashes",("resistant_and_mascara","paid_fitted")),
        ("physical_without_care",("noncontact_removal_only","paid_fitted")),
        ("same_apply_remove_only",("matched_apply_remove_only","paid_fitted")),
        ("same_all_modes",("all_three_same_profile_window","paid_fitted")),
        ("national_only",("modes_national_only","paid_fitted")),
        ("capture_failure_no_comparator",("capture_bound_below_95_balance_passes",)),
        ("fast_time_without_active_care",("five_seconds_misses_when_care_included",)),
    ):
        scope = {key:any(r[p][key] for p in paths) for key in r[paths[0]] if key not in {"case","form"}}
        strict,fit,manual = (scope[k] for k in ("compact_cared_60","matched_paid_fitted","matched_paid_manual"))
        yield {"world":name,"route_fixtures":"|".join(paths),**scope,"ordered_fitted":fit and not strict,
               "ordered_manual":manual and not strict and not fit,"highest_ordinary_outcome":"compact" if strict else "fitted" if fit else "manual" if manual else "none"}


def engineering():
    for removal in (.95,.98):
        for collection in (.95,.97,.98,.99):
            original=240
            removed=original*removal
            primary=removed*collection
            residual=original-removed
            amount=removed-primary
            yield {"measure":"tracer_balance_phantom","scenario":f"{removal:g} removal × {collection:g} recovery",
                   "residual_mg":round(residual,4),"recovered_mg":round(primary,4),"unaccounted_mg":round(amount,4),
                   "percent_unaccounted":round(100*amount/original,4),"five_second_mg_s":round(primary/5,4),
                   "sixty_second_mg_s":round(primary/60,4),"illustrative_value":""}
    for label,v in (("dry_base_g",321),("net_fixture_and_paths_g",16),("packed_collectors_and_wet_retention_g",10),("loaded_net_headroom_g",3),
                    ("capture_only_flux_at_0.82s_mg_s",223.44/.82),("capture_only_flux_at_9s_mg_s",223.44/9)):
        yield {"measure":"package_or_phase","scenario":label,"residual_mg":"","recovered_mg":"","unaccounted_mg":"",
               "percent_unaccounted":"","five_second_mg_s":"","sixty_second_mg_s":"","illustrative_value":round(v,4)}


def markets(config):
    for key,p in config["products"].items():
        offer=p["prices"][1]
        yield {"product":key,"basis":"potential equipped positions","us_tam":p["us_tam"],"us_sam":p["us_sam"],"select_non_us_sam":p["foreign_sam"],
               "central_price":offer,"us_tam_value":p["us_tam"]*offer,"us_sam_value":p["us_sam"]*offer,
               "non_us_sam_value":round(p["foreign_sam"]*offer*config["finance"]["international_receipts"])}
    p=config["adjacent"]["offer"]
    offer=p["annual_us_fee"]
    yield {"product":"surface_capture_assurance","basis":"annual independently procuring accounts","us_tam":p["us_tam"],"us_sam":p["us_sam"],
           "select_non_us_sam":p["export_sam"],"central_price":offer,"us_tam_value":p["us_tam"]*offer,"us_sam_value":p["us_sam"]*offer,
           "non_us_sam_value":round(p["export_sam"]*offer*p["export_price_fraction"])}


def licensing(config):
    plan=config["adjacent"]
    term,offer=plan["term"],plan["offer"]
    y=2036-term["first_year"]+1
    annual,summary=[],[]
    for label,plan_case in plan["cases"].items():
        us,exp = plan_account_sales(offer,plan_case,y,robotics_delay=label=="robotics_delay")
        ledger=list(simulate(term,offer,plan_case,us,exp))
        annual.extend({"case":label,**r} for r in ledger)
        summary.append({"case":label,**ledger[y-1],"ten_year_npv":ledger[-1]["npv_including_year_zero"],
                        "ten_year_peak_cash":ledger[-1]["peak_cash_deficit"]})
    return annual,summary


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    apply={(r["case"],r["supplier"],r["home"]):r for r in csv_rows(APPLICATION/"home_gates.csv")}
    change={(r["case"],r["supplier"],r["home"]):r for r in csv_rows(CHANGE/"home_qualification.csv")}
    parent_finance={}
    for kind,path,field,identifier in (("application",APPLICATION,"offer","five_second_compact"),("change",CHANGE,"product","compatible_five")):
        by_case={}
        for r in csv_rows(path/"annual.csv"):
            if r[field]==identifier:
                by_case.setdefault(r["case"],{})[int(r["year"])]=r
        parent_finance[kind]=by_case
    evidence=classify(apply,change)
    annual,summary=[],[]
    for name,case in trials(config):
        for key,p in config["products"].items():
            if key!=case.get("restrict_to",key):
                continue
            rows=list(hardware(config["finance"],case,p,key,parent_finance))
            annual.extend({"case":name,**r} for r in rows)
            main_year=next(r for r in rows if r["year"]==2036)
            summary.append({"case":name,**main_year,"last_operating_year":rows[-1]["year"],"ten_year_npv":rows[-1]["discounted_total"],
                            "ten_year_peak_cash":rows[-1]["peak_cash"],"ten_year_pre_receipt_peak":rows[-1]["peak_before_collections"]})
    ext,ext_summary=licensing(config)
    files={**evidence,"worlds":list(worlds(evidence["qualification"])),"engineering":list(engineering()),
           "markets":list(markets(config)),"annual":annual,"summary":summary,"adjacent_annual":ext,"adjacent_summary":ext_summary}
    for key,rows in files.items():
        write_rows(HERE/"projections"/f"{key}.csv",rows)
    for r in files["worlds"]:
        print(r["world"],r["highest_ordinary_outcome"])


if __name__=="__main__":
    main()
