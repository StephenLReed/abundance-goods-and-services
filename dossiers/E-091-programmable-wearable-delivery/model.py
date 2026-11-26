#!/usr/bin/env python3
"""Replay E-091 independently observed delivery, repeat use and cash."""

import json
from math import ceil
from pathlib import Path
import sys

from clinical import evaluate_clinical
from cohort import high_size, pair_stats, receipts

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def score_worlds(config, devices, pairs):
    worlds = [
        ("base","base_intact",None,False,False,True),
        ("central","central_intact",None,False,True,True),
        ("shallow_only","shallow","shallow",False,True,True),
        ("depicted_high","intact_high","depicted_high",False,True,True),
        ("seven_day_capacity","seven_days","seven_days",True,True,True),
        ("one_agent_alternative","one_agent","one_agent",False,True,True),
        ("rate_uncertainty","rate_uncertain","depicted_high",False,True,True),
        ("controller_log_only","activation_only","depicted_high",False,True,True),
        ("wrong_site","route_mismatch","depicted_high",False,True,True),
        ("concealed_skin_breach","hidden_skin_breach","depicted_high",False,True,True),
        ("two_separate_controllers","distinct_controller","depicted_high",False,True,True),
        ("poststop_systemic_tail","poststop_tail","depicted_high",False,True,True),
        ("unsafe_restart","unsafe_restart","depicted_high",False,True,True),
        ("only_one_authorization","scope_unapproved","depicted_high",False,True,True),
        ("unusable_profile_window","bad_exposure_window","depicted_high",False,True,True),
        ("clinical_harm","harm_signal","depicted_high",False,True,True),
        ("rare_second_agent","intact_high","rare_second_agent",False,True,True),
        ("mix_lost_in_second_quarter","intact_high","mix_lost_in_second_quarter",False,True,True),
        ("one_quarter_only","intact_high","one_quarter_only",False,True,True),
        ("different_cohorts","intact_high","different_cohorts",False,True,True),
        ("claims_without_wear","intact_high","claims_only",False,True,True),
        ("limited_geography","intact_high","two_divisions",False,True,True),
        ("short_wear","intact_high","short_wear",False,True,True),
        ("reimbursement_pressure","intact_high","reimbursement_pressure",False,True,True),
        ("delayed_supply","intact_high","delayed_supply",False,True,True),
        ("remaining","base_intact",None,False,False,False),
    ]
    for world, clinical, cohort, long_case, cannula, passive in worlds:
        device = devices[clinical]
        pair_rows = pairs.get(cohort,[])
        best = max(
            pair_rows,
            key=lambda row: (row["complete_repeat_and_mix_gate"], row["common_distinct"],
                             min(row["first_quarter_distinct"], row["second_quarter_distinct"])),
            default={},
        )
        repeat = best.get("complete_repeat_and_mix_gate",False)
        limits = config["criteria"]
        single_program = any(row["same_A_both_quarters"]>=limits["repeat_patients"]
                             and row["same_A_divisions"]>=limits["divisions"] for row in pair_rows)
        qualifying_pair = device["matched_pair_including_poor_passive_agent"] and device["approved_configurations"]>=2 and repeat
        clinical_gate = device["sustained_adjustable"]
        full = clinical_gate if qualifying_pair and device["intact_skin"] else "below"
        shallow = clinical_gate if qualifying_pair and not device["intact_skin"] else "below"
        can = (cannula and devices["cannula"]["sustained_adjustable"]=="passes"
               and devices["cannula"]["approved_configurations"]>=2
               and any(r["complete_repeat_and_mix_gate"] for r in pairs["cannula"]))
        fixed = (passive and devices["passive"]["independent_clinical_base"]=="passes"
                 and devices["passive"]["approved_configurations"]>=2
                 and any(r["complete_repeat_and_mix_gate"] for r in pairs["passive"]))
        priority = (("strict",full=="passes"),("shallow",shallow=="passes"),("cannula_portfolio",can),("passive_or_intermittent",fixed))
        highest = next((name for name, passed in priority if passed),"remaining")
        if full=="unresolved" or shallow=="unresolved":
            highest = "higher_route_unresolved_with_"+highest
        single = device["matched_platform"] and device["intact_skin"] and clinical_gate=="passes" and single_program and device["approved_configurations"]>=1
        long_gate = full == "passes" and long_case and device["measured_supported_hours"]>=config["criteria"]["long_hours"]
        yield {"world":world,"primary_form":clinical,"selected_quarter_pair":f'{best["earlier_quarter"]}-{best["later_quarter"]}' if best else "",
               "best_common_cohort_patients":best.get("common_distinct",0),"smallest_application_share":best.get("minimum_quarter_config_share",0),
               "calendar_and_mix":repeat,"strict":full,"shallow":shallow,"cannula_portfolio":can,"passive_or_intermittent":fixed,
               "one_agent_sensitivity":single,"seven_day_sensitivity":long_gate,"highest_demonstrated":highest}


def finance_case(config, name, plan, target_active):
    settings = config["finance"]
    market_launch = plan["launch"]
    past_wc, patient_stock, export_stock = 0,0,0
    cumulative, npv, peak = 0,0,0
    for year in range(settings["first_year"],market_launch+10):
        age = year-market_launch
        reachable = min(plan["tam"], round(plan["sam"] * (1+settings["initial_reachable_growth"])**max(0,year-2036)))
        retained = min(reachable,round(patient_stock*plan["retention"]))
        export_retained = min(plan["export_sam"],round(export_stock*plan["retention"]))
        requested = (target_active-retained if year==2036 else
                     round(plan["rates"][age]*plan.get("demand",1)) if age>=0 else 0)
        new = min(max(requested,0),reachable-retained)
        export_new = min(round(new*plan["export_share"]),plan["export_sam"]-export_retained) if year>=plan["export_start"] else 0
        patient_stock = retained+new
        export_stock = export_retained+export_new
        intervals = plan.get("launch_partial_cycles",plan["nominal_cycles"]) if age==0 else plan["nominal_cycles"]
        home_units, export_units = patient_stock*intervals, export_stock*intervals
        paid = home_units+export_units
        reserve = ceil(paid*settings["replacement_share"])
        accepted = paid+reserve
        automated = year>=plan["robot_year"]
        manuf_yield = plan["yield_auto"] if automated else plan["yield_staffed"]
        starts = ceil(accepted/manuf_yield)
        unit_cost = plan["module_input"] * (settings["automated_unit_factor"] if automated else 1)
        landed = round(starts*unit_cost + accepted*plan["landed"])
        billed_kit = (new+export_new) if plan["new_kit_cost"] else 0
        added_kit_warranty = ceil((retained+export_retained)*.075) if plan["new_kit_cost"] else 0
        kit = (billed_kit+added_kit_warranty)*plan["new_kit_cost"]
        price_multiplier = plan.get("price_multiplier",1)
        domestic_revenue = (home_units*plan["module_price"]+new*plan["new_kit_price"])*price_multiplier*(1-plan["fee_holdback"])
        foreign_revenue = (export_units*plan["module_price"]+export_new*plan["new_kit_price"])*price_multiplier*(1-plan["fee_holdback"])*settings["export_price_ratio"]
        revenue = round(domestic_revenue+foreign_revenue)
        acquisition = (new+export_new)*plan["acquisition"]
        support = (patient_stock+export_stock)*plan["support"]
        fixed = round(plan["fixed"]*1.045**age) if age>=0 else 0
        development_index = year-settings["first_year"]
        rd = plan["rnd"][development_index] if development_index<len(plan["rnd"]) else 0
        capex = round(plan["entry_tooling"]*(1 if age==0 else 1.18 if age==3 else .26 if age>0 else 0))
        wc = round(revenue*settings["working_capital"])
        cash = revenue-landed-kit-acquisition-support-fixed-rd-capex-(wc-past_wc)
        past_wc = wc
        cumulative += cash
        peak = max(peak,-cumulative)
        npv += cash/(1+settings["discount"])**(development_index+1)
        yield {"case":name,"year":year,"operating_year":max(0,age+1),"route":plan["route"],"us_reachable":reachable,
               "us_active_supported":patient_stock,"us_new_program_patients":new,"foreign_active_supported":export_stock,
               "domestic_billed_module_equivalents":home_units,"foreign_billed_module_equivalents":export_units,"replacement_reserve_equivalents":reserve,
               "accepted_modules":accepted,"factory_starts":starts,"effective_yield":manuf_yield,"qualified_automation":automated,
               "reusable_controllers_billed":billed_kit,"reusable_controller_warranty_replacements":added_kit_warranty,
               "net_us_receipts":round(domestic_revenue),"net_export_receipts":round(foreign_revenue),"net_revenue":revenue,
               "module_cost_and_logistics":landed,"controller_cost":kit,"new_acquisition":acquisition,"clinical_and_device_support":support,
               "fixed_operating_cost":fixed,"rd_and_validation":rd,"capacity_investment":capex,"ending_working_capital":wc,
               "annual_cash":cash,"cash_since_start":cumulative,"cash_npv_since_start":round(npv),"peak_funding":peak}


def vendor(settings):
    term, offer = settings["term"], settings["offer"]
    year = 2036-term["first_year"]+1
    annual, summary = [], []
    for name, case in settings["cases"].items():
        dom, ext = plan_account_sales(offer,case,year,robotics_delay=name=="robotics_delay")
        rows = list(simulate(term,offer,case,dom,ext))
        annual.extend({"case":name,**r} for r in rows)
        summary.append({"case":name,**rows[year-1],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                        "ten_year_required_capital":rows[-1]["peak_cash_deficit"]})
    return annual, summary


def main():
    config = json.loads((HERE/"assumptions.json").read_text())
    clinical, apps = {}, []
    for name, case in config["clinical"].items():
        per_app, combined = evaluate_clinical(config,name,{**config["clinical_premise"],**case})
        clinical[name] = combined
        apps.extend(per_app)
    population = config["cohort"]
    criteria = config["criteria"]
    size = high_size(population["base"],population["regions"],criteria,population["depicted_repeat_target"])
    pairs, cohort_plans = {}, {}
    population_cases = {**population["cases"],"delayed_supply":{"invited":round(size*.82)}}
    for name, changes in population_cases.items():
        plan = {**population["base"],"invited":size,**changes}
        cohort_plans[name] = plan
        record = receipts(plan,population["regions"],plan["invited"])
        required = criteria["long_hours"] if name=="seven_days" else criteria["hours"]
        pairs[name] = list(pair_stats(name,record,required,criteria))
    scenarios = list(score_worlds(config,clinical,pairs))
    offers = config["finance"]["plans"]
    high = offers["depicted_high"]
    offers = {**offers,"high_staffed":{**high,"robot_year":2046},
              "high_payer_stress":{**high,"count_case":"reimbursement_pressure","price_multiplier":.81},
              "high_delayed_supply":{**high,"robot_year":2038,"count_case":"delayed_supply","demand":.82}}
    cash, snapshot = [], []
    for name, plan in offers.items():
        cohort_plan = cohort_plans[plan["count_case"]]
        expected_2036_starts = round(cohort_plan["invited"]*cohort_plan["new_per_invited"])
        rows = list(finance_case(config,name,plan,expected_2036_starts))
        cash.extend(rows)
        reference = next(r for r in rows if r["year"]==2036)
        snapshot.append({**reference,"2036_invitation_target":cohort_plan["invited"],
                         "ten_year_operating_end":rows[-1]["year"],"ten_year_cash_npv":rows[-1]["cash_npv_since_start"],
                         "ten_year_peak_funding":rows[-1]["peak_funding"]})
    vendor_cash, vendor_summary = vendor(config["finance"]["vendor"])
    for name, rows in {"clinical_platforms":list(clinical.values()),"clinical_applications":apps,
                       "quarter_pairs":[r for rows in pairs.values() for r in rows],"world_gates":scenarios,
                       "cash_annual":cash,"cash_summary":snapshot,"service_annual":vendor_cash,"service_summary":vendor_summary}.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for row in scenarios:
        print(row["world"],row["best_common_cohort_patients"],row["strict"],row["highest_demonstrated"])
    print(f"Minimum invitations for modeled series scale: {size}")


if __name__=="__main__":
    main()
