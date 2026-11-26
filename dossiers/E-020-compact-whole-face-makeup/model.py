#!/usr/bin/env python3
"""Reproduce Compact alternatives, qualification gates and operating projections."""

import json
from math import atan, ceil, degrees, expm1, floor, log, log2, sqrt
from pathlib import Path
import sys

from qualification import score

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def finance_cases(config):
    yield from config["cases"].items()
    central,high = (config["cases"][k] for k in ("central","high"))
    yield "central_downside",{**central,"volume_factor":.59,"price_factor":.88,"cost_multiplier":1.14,"return_add":.045}
    yield "central_staffed",{**central,"robot_year":2044}
    yield "high_staffed",{**high,"robot_year":2044}
    yield "high_return_and_refill_stress",{**high,"return_add":.074,"refill_factor":.63,"repeat_factor":.71,"cost_multiplier":1.06}
    yield "high_capacity_stress",{**high,"capacity_factor":.28}
    yield "high_price_stress",{**high,"price_factor":.80,"cost_multiplier":1.15}
    yield "high_primary_launch_after_2036",{**high,"increment_delay":4}


def hardware(term,case,p,channel):
    index = case["index"]
    target_at_2036 = p["ready_home_targets"][index]*case["volume_factor"]
    limit = floor(p["annual_ship_limit"][index]*case.get("capacity_factor",1))
    returns = p["returns"][index]+case.get("return_add",0)
    retained_share = p["repeat_fraction"][index]*case.get("repeat_factor",1)
    retail = p["price"][index]*case["price_factor"]
    per_house = p["applications"][index]*case.get("refill_factor",1)
    initial = p["initial"][index]
    cumulative_cash = cumulative_pv = -initial
    peak = cash_before_receipts_peak = initial
    credit_wc = domestic = non_us = blocks = gross_cumulative = 0
    delay = case.get("increment_delay",0) if channel=="five_second_compact" else 0
    first_launch = p["first_year"]+delay
    for year in range(p["first_year"],first_launch+term["years"]):
        operating_age = max(0,year-first_launch+1)
        calendar_age = year-p["first_year"]+1
        if operating_age:
            # Keep the duration of each ramp when the launch is delayed.
            ramp_index = year-delay-term["reference_year"]
            target = min(p["us_sam"],round(target_at_2036*term["calendar_ramp"][ramp_index]))
        else:
            target = 0
        loss = round(domestic*p["retirement"])
        loss_non_us = round(non_us*p["retirement"])
        retire_frac = term["midseason_retirement_fraction"]
        fill_frac = term["midseason_install_fraction"]
        ready_existing = domestic-loss*retire_frac
        requested = max(0,ceil((target-ready_existing)/(fill_frac*(1-returns))))
        us_new_gross = min(limit,requested,ceil((p["us_sam"]-domestic+loss)/(1-returns)))
        foreign_gross = 0
        if operating_age>=3:
            foreign_gross = min(limit-us_new_gross,round(us_new_gross*case["export_ratio"]),
                                ceil((p["foreign_sam"]-non_us+loss_non_us)/(1-returns)))
        returned_us,returned_non_us = (round(returns*n) for n in (us_new_gross,foreign_gross))
        us_new = us_new_gross-returned_us
        exports = foreign_gross-returned_non_us
        ready = floor(ready_existing+us_new*fill_frac)
        end_us = domestic-loss+us_new
        end_non_us = non_us-loss_non_us+exports

        production = us_new_gross+foreign_gross
        commissioned = max(blocks,ceil(production/p["capacity_block"]))
        new_cap = (commissioned-blocks)*p["block_capital"]
        blocks = commissioned
        midpoint_lot = max(p["learning_reference"],gross_cumulative+production/2)
        doublings = log2(midpoint_lot/p["learning_reference"])
        learned_unit = p["factory_floor"]+p["learning_base"]*p["learning_ratio"]**doublings
        robot = operating_age>0 and year>=case["robot_year"]
        cost_unit = (learned_unit+p["fulfill_warranty"]-(p["robot_hardware_savings"] if robot else 0))*case["cost_multiplier"]
        cost_refill = (p["direct_refill_cost"]-(p["refill_robot_savings"] if robot else 0))*case["cost_multiplier"]
        gross_cumulative += production

        uses_us = round((end_us+domestic)/2*per_house)
        uses_export = round((end_non_us+non_us)/2*per_house)
        priced_foreign = term["foreign_receipts_factor"]
        device_sales = retail*(us_new+exports*priced_foreign)
        refill_sales = p["refill_receipts"]*(uses_us+uses_export*priced_foreign)
        revenue = device_sales+refill_sales
        cash_costs = production*cost_unit+(uses_us+uses_export)*cost_refill
        fixed = (p["fixed"][index]*1.045**(operating_age-1)+blocks*p["block_staff"]) if target_at_2036 and operating_age else 0
        capital_balance = revenue*term["working_capital"]
        delta_wc = capital_balance-credit_wc
        annual_cash = revenue-cash_costs-fixed-new_cap-delta_wc
        cash_before_receipts_peak = max(cash_before_receipts_peak, -cumulative_cash+new_cap+(cash_costs+fixed)*term["early_opex_cash_share"])
        cumulative_cash += annual_cash
        cumulative_pv += annual_cash/(1+term["discount_rate"])**calendar_age
        peak = max(peak,-cumulative_cash)

        measures = {"year":year,"operating_year":operating_age,"us_ready_target":target,"us_ready_at_season_start":ready,
                    "us_expected_repeat_users":floor(ready*retained_share),"us_installed_end":end_us,
                    "us_new_gross":us_new_gross,"us_returned":returned_us,"us_retired":loss,
                    "foreign_installed_end":end_non_us,"foreign_new_gross":foreign_gross,"foreign_returned":returned_non_us,
                    "foreign_retired":loss_non_us,"commissioned_annual_factory_capacity":blocks*p["capacity_block"],
                    "worldwide_cumulative_units_produced":gross_cumulative,"us_paid_uses":uses_us,"foreign_paid_uses":uses_export,
                    "qualified_assembly_robotics":robot}
        raw_cash = {"initial_capital":initial,"receipt_kept_us_unit":retail,"cost_per_gross_hardware_unit":cost_unit,"cost_paid_use":cost_refill,
                    "hardware_receipts":device_sales,"refill_receipts":refill_sales,"revenue":revenue,"variable_cash_cost":cash_costs,
                    "fixed_cash_cost":fixed,"growth_capital":new_cap,"working_capital":capital_balance,"change_wc":delta_wc,
                    "annual_cash":annual_cash,"cumulative_cash":cumulative_cash,"discounted_cumulative_cash":cumulative_pv,
                    "peak_cash_need":peak,"peak_pre_receipt_financing_sensitivity":cash_before_receipts_peak}
        precisions = {"receipt_kept_us_unit","cost_per_gross_hardware_unit","cost_paid_use"}
        yield {**measures,**{key:round(val,2) if key in precisions else round(val) for key,val in raw_cash.items()}}
        credit_wc,domestic,non_us = capital_balance,end_us,end_non_us


def values(config):
    for route,p in config["products"].items():
        price = p["price"][1]
        fx = config["term"]["foreign_receipts_factor"]
        yield {"offer":route,"market_denominator":"potential installed hardware at central offer price",
               "us_tam_units":p["us_tam"],"us_sam_units":p["us_sam"],"non_us_sam_units":p["foreign_sam"],
               "central_us_price":price,"us_tam_value":p["us_tam"]*price,"us_sam_value":p["us_sam"]*price,
               "non_us_sam_value":round(p["foreign_sam"]*price*fx)}
    p = config["adjacent"]["offer"]
    price = p["annual_us_fee"]
    yield {"offer":"component_quality_and_color","market_denominator":"annual institutional contracts",
           "us_tam_units":p["us_tam"],"us_sam_units":p["us_sam"],"non_us_sam_units":p["export_sam"],"central_us_price":price,
           "us_tam_value":p["us_tam"]*price,"us_sam_value":p["us_sam"]*price,
           "non_us_sam_value":round(p["export_sam"]*price*p["export_price_fraction"])}


def qualification_worlds(technical):
    for case, routes in (
        ("base",("single_region",)),
        ("central",("single_region","staged")),
        ("conditional_sixty_seconds",("single_region","staged","relaxed_compact")),
        ("contact_alternative",("single_region","staged","closed_fixture")),
        ("depicted_high",("single_region","staged","closed_fixture","five_second_compact")),
        ("literal_three_seconds",("three_second_compact","closed_fixture","staged")),
        ("timing_slip_with_all_qualifying_alternatives",("look_scan_before_pass","closed_fixture","staged")),
        ("transfer_safety_evidence_unresolved",("detection_limit_unverified","staged")),
        ("no_qualified_route",("requires_manual_primer","render_without_physical_deposit")),
    ):
        rows = [technical[r] for r in routes]
        ok = {k:any(r[k] for r in rows) for k in rows[0] if k.startswith("paid_")}
        strict = ok["paid_compact_five_seconds"]
        fixture = ok["paid_fitted_five_second_treatment"]
        staged = ok["paid_staged_two_minute"]
        yield {"world":case,"fixtures":"|".join(routes),**ok,"ordered_contact_five_second":fixture and not strict,
               "ordered_staged_alternative":staged and not strict and not fixture,
               "exclusive_precedence":"strict" if strict else "fixture" if fixture else "staged" if staged else "remaining"}


def bounds():
    for d in (70,80,100,120,130):
        yield {"kind":"flat_field_of_view","condition":f"180 mm full width at {d} mm",
               "unit":"degrees","value":round(2*degrees(atan(90/d)),5)}
    for v in (10,30,60):
        for ms in (20,35,50,100):
            raw = v*ms/1000
            yield {"kind":"uncompensated_capture_to_output_motion","condition":f"{v} mm/s × {ms} ms","unit":"mm","value":raw}
            # At illustrative 25% prediction residual, fixed RSS is for sizing only.
            error = sqrt(.55**2+.45**2+.45**2+(raw*.25)**2)
            yield {"kind":"illustrative_combined_error_rss","condition":f"{v} mm/s × {ms} ms","unit":"mm","value":round(error,5)}
    for trans in (.5,.8):
        for ms in (1.86,2.84,3,5,31.50,60):
            yield {"kind":"phantom_flow_during_actual_deposition","condition":f"0.24 g captured with {trans:g} transfer over {ms:g} s",
                   "unit":"mg/s","value":round(240/trans/ms,5)}
    for n in (100,500,1000,5000,30000):
        yield {"kind":"one_sided_95_zero_observed_rate","condition":f"{n:,} independent opportunities","unit":"fraction",
               "value":round(-expm1(log(.05)/n),8)}
    reference_energy = .75*4.1+2.0*.76+14.5*2.84+3.2*.49
    yield {"kind":"illustrative_cycle_electrical_energy","condition":"sum of four illustrative phase power budgets",
           "unit":"joules","value":round(reference_energy,5)}
    yield {"kind":"illustrative_cycle_electrical_energy","condition":"sum of four illustrative phase power budgets",
           "unit":"watt-hours","value":round(reference_energy/3600,6)}


def package_budget():
    pieces = (("housing_and_user_interface",49),("registration_optics_and_sensor_assembly",38),("electronics_and_local_interlocks",35),
              ("separate_placement_modules",73),("initial_qualified_consumables_and_captures",41),("battery_and_regulation",44),
              ("sealed_supports_protection_and_containment",41))
    for name,weight in pieces:
        yield {"assembly":name,"allocated_g":weight}
    yield {"assembly":"unallocated_headroom_within_350_g","allocated_g":350-sum(w for _,w in pieces)}


def adjacent(config):
    plan = config["adjacent"]
    offer, term = plan["offer"],plan["term"]
    full, summary = [],[]
    year = 2036-term["first_year"]+1
    for case,scenario in plan["cases"].items():
        us,exports = plan_account_sales(offer,scenario,year,robotics_delay=case=="robotics_delay")
        rows = list(simulate(term,offer,scenario,us,exports))
        full.extend({"case":case,**r} for r in rows)
        summary.append({"case":case,**rows[year-1],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                        "ten_year_peak_cash":rows[-1]["peak_cash_deficit"]})
    return full,summary


def compare_e098(config,summary):
    scenario = config["e098_comparison"]
    world_output = summary["us_new_gross"]+summary["foreign_new_gross"]
    for label,plant,e098 in (
        ("2036_ready_domestic_hardware",summary["us_ready_at_season_start"],scenario["ready_domestic_hw"]),
        ("repeat_users",summary["us_expected_repeat_users"],scenario["repeat_users"]),
        ("2036_us_output",summary["us_new_gross"],scenario["2036_domestic_installations"]),
        ("2036_world_output",world_output,scenario["2036_domestic_installations"]+scenario["2036_export_installations"]),
        ("2036_consumable_uses_domestic",summary["us_paid_uses"],scenario["national_2036_uses"]),
    ):
        yield {"measure":label,"standalone_high":plant,"e098_industry_high":e098,"industry_scale_multiple":round(e098/plant,4)}


def main():
    config = json.loads((ROOT/"assumptions.json").read_text())
    full,summary = [],[]
    for name,case in finance_cases(config):
        for route,offer in config["products"].items():
            entries = list(hardware(config["term"],case,offer,route))
            full.extend({"case":name,"offer":route,**r} for r in entries)
            current = next(r for r in entries if r["year"]==2036)
            summary.append({"case":name,"offer":route,**current,"final_year":entries[-1]["year"],
                            "ten_year_npv":entries[-1]["discounted_cumulative_cash"],"ten_year_peak_cash":entries[-1]["peak_cash_need"],
                            "ten_year_pre_receipt_peak":entries[-1]["peak_pre_receipt_financing_sensitivity"]})
    tech = score()
    gate = {r["case"]:r for r in tech["qualification"]}
    platform,platform_summary = adjacent(config)
    main_high = next(r for r in summary if (r["case"],r["offer"])==("high","five_second_compact"))
    outputs = {**tech,"worlds":list(qualification_worlds(gate)),"bounds":list(bounds()),"package_budget":list(package_budget()),
               "annual":full,"summary":summary,"markets":list(values(config)),"adjacent_annual":platform,
               "adjacent_summary":platform_summary,"comparison_e098":list(compare_e098(config,main_high))}
    for name,rows in outputs.items():
        write_rows(ROOT/"projections"/f"{name}.csv",rows)
    for row in outputs["worlds"]:
        print(row["world"],row["exclusive_precedence"])


if __name__=="__main__":
    main()
