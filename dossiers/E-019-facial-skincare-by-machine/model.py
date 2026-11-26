#!/usr/bin/env python3
"""Replay E-019 qualification, repeated paid household use and financial cases."""

import json
from math import ceil, comb, floor, log2, sqrt
from pathlib import Path
import sys

from qualification import reach_controls, score

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def cost_cases(config):
    regular = config["cases"]
    yield from regular.items()
    c,h = regular["central"],regular["high"]
    yield "central_staffed",{**c,"robot_year":2043}
    yield "central_downside",{**c,"volume_factor":.68,"price_factor":.89,"output_cost":1.15,"add_returns":.04}
    yield "high_staffed",{**h,"robot_year":2043}
    yield "high_fit_and_hygiene_loss",{**h,"repeat_factor":.69,"add_returns":.06,"fixed_extra":2700000}
    yield "high_reduced_capacity",{**h,"capacity_factor":.27}
    yield "high_price_competition",{**h,"price_factor":.81,"output_cost":1.12}


def ramp(start, year, horizon):
    # At the normal launch there are fewer actual cohorts before 2036 for later tech.
    # Use the shared calendar as a product-category scale path.
    assert 2028 <= start <= year
    return horizon[year-2028]


def appliance_case(terms,label,offer,case):
    index = case["index"]
    domestic = abroad = blocks = total_created = wc = 0
    initial = offer["initial"][index]
    running = npv = -initial
    peak = initial
    start = offer["launch"]
    baseline_target = offer["ready_target"][index]*case.get("volume_factor",1)
    rate_ret = offer["returns_fraction"][index]+case.get("add_returns",0)
    retention = offer["eligible_repeat_fraction"][index]*case.get("repeat_factor",1)
    net_price = offer["price"][index]*case["price_factor"]
    sets = offer["paid_sets_per_active_home"][index]*case.get("repeat_factor",1)
    ceiling = floor(offer["annual_sales_ceiling"][index]*case.get("capacity_factor",1))
    early_new = terms["installed_before_final_90_share"]
    early_exits = terms["exit_before_final_90_share"]
    localization = terms["export_price_factor"]
    for age in range(1,terms["years"]+1):
        year = start+age-1
        departed = round(domestic*offer["retirement"])
        departed_abroad = round(abroad*offer["retirement"])
        existing = domestic-departed
        existing_export = abroad-departed_abroad
        final_90_existing = domestic-departed*early_exits
        target = min(offer["us_sam"],round(baseline_target*ramp(start,year,terms["forecast_multipliers"])))
        gross_plan = max(0,ceil((target-final_90_existing)/(early_new*(1-rate_ret))))
        gross_us = min(ceiling,gross_plan,ceil((offer["us_sam"]-existing)/(1-rate_ret)))
        gross_export = 0
        if age>=3:
            gross_export = min(ceiling-gross_us,round(gross_us*case["export_sales_share"]),
                               ceil((offer["export_sam"]-existing_export)/(1-rate_ret)))
        returns_us = round(gross_us*rate_ret)
        returns_export = round(gross_export*rate_ret)
        kept = gross_us-returns_us
        kept_export = gross_export-returns_export
        ready = floor(final_90_existing+kept*early_new)
        active_end = existing+kept
        active_export = existing_export+kept_export
        production = gross_us+gross_export

        used_blocks = max(blocks,ceil(production/offer["block"]))
        expansion = (used_blocks-blocks)*offer["block_capex"]
        blocks = used_blocks
        midpoint = max(offer["reference_units"],total_created+production/2)
        doublings = log2(midpoint/offer["reference_units"])
        automated = year>=case["robot_year"]
        hardware_saving = offer["robot_assembly_savings"] if automated else 0
        refill_saving = offer["robot_refill_savings"] if automated else 0
        assembly_unit = offer["hardware_floor"]+offer["hardware_learnable"]*offer["learning_rate"]**doublings
        landed = (assembly_unit+offer["field_delivery_and_warranty"]-hardware_saving)*case["output_cost"]
        refill_cost = (offer["unit_refill_cost"]-refill_saving)*case["output_cost"]
        total_created += production

        # Service rates are average net paid sets per active unit. Operating hardware also
        # allows compatible alternatives; repeats in the evidence plan need no billed refills.
        sets_us = round((domestic+active_end)/2*sets)
        sets_export = round((abroad+active_export)/2*sets)
        device_receipts = net_price*(kept+kept_export*localization)
        recurring = offer["unit_refill_receipts"]*(sets_us+sets_export*localization)
        revenue = device_receipts+recurring
        variable = production*landed+(sets_us+sets_export)*refill_cost
        overhead = (offer["fixed"][index]*1.04**(age-1)+blocks*offer["per_block_fixed"]+case.get("fixed_extra",0)) if baseline_target else 0
        wc_next = revenue*terms["working_capital"]
        delta_wc = wc_next-wc
        cash = revenue-variable-overhead-expansion-delta_wc
        running += cash
        npv += cash/(1+terms["discount"])**age
        peak = max(peak,-running)
        yield {"embodiment":label,"year":year,"operating_year":age,"planned_us_units_ready":target,
               "us_gross_shipments":gross_us,"us_returns":returns_us,"us_stock_exits":departed,
               "us_active_at_start_of_final_90":ready,"us_active_end":active_end,
               "expected_repeat_homes_final_90":floor(ready*retention),"non_us_gross_shipments":gross_export,
               "non_us_returns":returns_export,"non_us_stock_exits":departed_abroad,"non_us_active_end":active_export,
               "commissioned_factory_capacity":blocks*offer["block"],"world_cumulative_gross_output":total_created,
               "us_paid_refill_sets":sets_us,"non_us_paid_refill_sets":sets_export,"qualified_physical_automation":automated,
               "net_device_receipt_us":round(net_price,2),"landed_unit_cost_before_returns":round(landed,2),"refill_unit_cost":round(refill_cost,2),
               "hardware_receipts":round(device_receipts),"refill_receipts":round(recurring),"cash_revenue":round(revenue),
               "variable_cash_cost":round(variable),"fixed_cash_cost":round(overhead),"growth_capital":expansion,
               "ending_working_capital":round(wc_next),"change_working_capital":round(delta_wc),"annual_cash":round(cash),
               "initial_capital":initial,"cumulative_cash":round(running),"discounted_cumulative_cash":round(npv),"peak_need":round(peak)}
        domestic,abroad,wc = active_end,active_export,wc_next


def wilson_lower(share,effective_n):
    z = 1.6448536269514722
    c = share + z*z/(2*effective_n)
    radius = z*sqrt(share*(1-share)/effective_n+z*z/(4*effective_n**2))
    return max(0,(c-radius)/(1+z*z/effective_n))


def household_reach(reach,summary,qa):
    gate_context = {
        "guided":"guided","automatic_cleansing":"cleanse_only",
        "open_contact":"open_contact","air_gap":"air_gap","fitted_mask":"fitted_mask",
    }
    intended = reach["occupied_us_homes_2036"]
    sample = reach["probability_sample_completed"]
    eff = sample/reach["planning_design_effect"]
    for p in summary:
        case,product = p["case"],p["embodiment"]
        fixture = gate_context[product]
        if product=="fitted_mask" and case.startswith("central"):
            fixture = "central_mask_one_offer"
        pass_technical = qa[fixture]["automatic_cleansing_and_placement"] and case!="base"
        homes = p["expected_repeat_homes_final_90"]
        rate = homes/intended
        sample_positive = round(rate*sample)
        lower = wilson_lower(sample_positive/sample,eff)
        yield {"case":case,"embodiment":product,"technology_fixture":fixture,"qualifying_two_step_scope":pass_technical,
               "population_homes":intended,"modeled_repeat_homes_final_90":homes,"implied_national_reach":round(rate,7),
               "synthetic_sample_homes":sample,"synthetic_same_type_positive":sample_positive,"effective_sample_approx":round(eff),
               "illustrative_95_lower":round(lower,7),"passes_one_percent_lower_bound":pass_technical and lower>=.01}


def engineering():
    for region_reliability in (.95,.97,.98,.99,.995):
        all6 = region_reliability**6
        yield {"metric":"six_region_reliability","unit":"fraction","condition":f"{region_reliability:g} each",
               "independent_reference":round(all6,6),"lower_frechet":round(max(0,6*region_reliability-5),6),
               "upper_frechet":region_reliability,"illustrative_measure":""}
    for cycle in (.90,.95,.97,.98,.99):
        home = sum(comb(20,n)*cycle**n*(1-cycle)**(20-n) for n in range(18,21))
        for homes, probability in ((1,home),(20,home**20)):
            yield {"metric":"independent_field_pass_reference","unit":"fraction","condition":f"{cycle:g} cycle, {homes} homes",
                   "independent_reference":round(probability,7),"lower_frechet":"","upper_frechet":"","illustrative_measure":""}
    for efficiency in (.55,.70,.80,.9):
        yield {"metric":"phantom_supply","unit":"g","condition":f"{efficiency:g} transfer",
               "independent_reference":"","lower_frechet":"","upper_frechet":"","illustrative_measure":round(.35/efficiency,6)}
    for velocity,ms in ((30,35),(50,80),(85,130)):
        yield {"metric":"pre_stop_relative_motion","unit":"mm","condition":f"{velocity} mm/s × {ms} ms",
               "independent_reference":"","lower_frechet":"","upper_frechet":"","illustrative_measure":velocity*ms/1000}
    for minutes_saved,weekly in ((1,7),(.8,4),(-1.4,5)):
        yield {"metric":"net_time_saved","unit":"hours per year","condition":f"{minutes_saved:g} min × {weekly}/week",
               "independent_reference":"","lower_frechet":"","upper_frechet":"","illustrative_measure":round(minutes_saved*weekly*52/60,4)}


def market_values(config):
    factor = config["finance"]["export_price_factor"]
    for channel,p in config["products"].items():
        price = p["price"][1]
        yield {"embodiment":channel,"market_unit":"installable home positions","us_tam":p["us_tam"],"us_sam":p["us_sam"],
               "non_us_sam":p["export_sam"],"price_per_unit_us":price,"us_tam_value":price*p["us_tam"],
               "us_sam_value":price*p["us_sam"],"non_us_sam_value":round(price*p["export_sam"]*factor)}
    p = config["adjacent"]["offer"]
    price = p["annual_us_fee"]
    yield {"embodiment":"adjacent_qualification_services","market_unit":"annual account contracts","us_tam":p["us_tam"],
           "us_sam":p["us_sam"],"non_us_sam":p["export_sam"],"price_per_unit_us":price,"us_tam_value":price*p["us_tam"],
           "us_sam_value":price*p["us_sam"],"non_us_sam_value":round(price*p["export_sam"]*p["export_price_fraction"])}


def worlds(report,counts):
    for name,physical,related,reach in (
        ("base",("cleanse_only",),True,("base","fitted_mask")),
        ("central",("open_contact","central_mask_one_offer"),True,("central","open_contact")),
        ("depicted_high",("fitted_mask",),True,("high","fitted_mask")),
        ("alternative_air_gap",("air_gap",),True,("high","air_gap")),
        ("both_distinct_variants",("fitted_mask","air_gap"),True,("high","fitted_mask")),
        ("shared_parent_blocks_high",("same_controlling_parent",),True,("high","fitted_mask")),
        ("one_percent_missed_after_hygiene_loss",("fitted_mask",),True,("high_fit_and_hygiene_loss","fitted_mask")),
        ("without_resolved_or_qualified_outcome",("likely_serious_event_pending",),False,("high","fitted_mask")),
    ):
        selected = [report[route] for route in physical]
        clean = any(x["repeat_paid_automatic_cleansing"] for x in selected)
        two = any(x["automatic_cleansing_and_placement"] for x in selected)
        mask = any(x["fitted_active_mask"] for x in selected)
        gap = any(x["no_equipment_contact"] for x in selected)
        profile = any(x["private_user_settings"] for x in selected)
        guided = related and report["guided"]["matched_guided_routine"]
        yield {"world":name,"selected_fixtures":"|".join(physical),"automatic_cleansing":clean,"automatic_two_step":two,
               "fitted_active_mask":mask,"air_gap_route":gap,"private_user_settings":profile,
               "one_percent_same_type":two and counts[reach]["passes_one_percent_lower_bound"],
               "matched_guided":guided,"ordered_guided_without_integrated_auto":guided and not two,
               "both_integrated_and_guided":two and guided}


def adjunct(config):
    p = config["adjacent"]
    term,offer = p["term"],p["offer"]
    target = 2036-term["first_year"]+1
    annual,results = [],[]
    for name,case in p["cases"].items():
        us,ex = plan_account_sales(offer,case,target,robotics_delay=name=="robotics_delay")
        book = list(simulate(term,offer,case,us,ex))
        annual.extend({"case":name,**r} for r in book)
        results.append({"case":name,**book[target-1],"ten_year_npv":book[-1]["npv_including_year_zero"],
                        "ten_year_peak_need":book[-1]["peak_cash_deficit"]})
    return annual,results


def main():
    config = json.loads((HERE/"assumptions.json").read_text())
    evidence = score()
    eligible = {r["case"]:r for r in evidence["qualification"]}
    forecasts,summaries = [],[]
    for name,case in cost_cases(config):
        for product,offer in config["products"].items():
            book = list(appliance_case(config["finance"],product,offer,case))
            forecasts.extend({"case":name,**r} for r in book)
            status = next(r for r in book if r["year"]==2036)
            summaries.append({"case":name,**status,"ten_year_npv":book[-1]["discounted_cumulative_cash"],
                              "ten_year_peak_cash":book[-1]["peak_need"]})
    reach = list(household_reach(config["reach"],summaries,eligible))
    uptake = {(r["case"],r["embodiment"]):r for r in reach}
    adjacent_annual,adjacent_summary = adjunct(config)
    outputs = {**evidence,"reach_controls":list(reach_controls()),"engineering":list(engineering()),
               "hardware_annual":forecasts,"hardware_summary":summaries,"household_reach":reach,
               "worlds":list(worlds(eligible,uptake)),"adjacent_annual":adjacent_annual,"adjacent_summary":adjacent_summary,
               "markets":list(market_values(config))}
    for name,rows in outputs.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for r in outputs["worlds"]:
        print(r["world"],r["automatic_two_step"],r["fitted_active_mask"],r["one_percent_same_type"])


if __name__=="__main__":
    main()
