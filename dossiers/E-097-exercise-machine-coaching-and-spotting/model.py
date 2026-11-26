#!/usr/bin/env python3
"""Reproduce behavioral, capacity, buyer and manufacturer cases for E-097."""

import json
from math import ceil, floor, log2, sqrt
from pathlib import Path
import sys

from qualification import mechanics_rows, weekly_rows, zero_failure_rows

ROOT = Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def throughput(case):
    attended_minutes = case["shared_hours"]*60*case["shared_use"]*case["shared_peak"]
    return {
        "home":case["home_adults"]*case["home_repeat"],
        "shared":attended_minutes/case["set_minutes"],
        "rack":attended_minutes/case["rack_minutes"],
    }


def required_us_assets(case, capacity):
    adults = sum(case["spot"])
    return {
        "home":adults*case["home_share"]/capacity["home"],
        "shared":adults*(1-case["home_share"])/capacity["shared"],
        "rack":sum(case["free"])/capacity["rack"],
    }


def hardware_cash(term, name, channel, pricing_index, case, offer, required):
    initial = offer["startup"]*case["startup_multiplier"]
    total_cash = npv = -initial
    peak = initial
    stock = foreign_stock = commissioned = worldwide_produced = prior_wc = 0
    type_price = offer["price"][pricing_index]*case.get("price_factor",1)
    max_ship = floor(offer["annual_sales_limit"][pricing_index]*case.get("capacity_factor",1))

    for year, ramp in enumerate(case["deployment"],term["first_year"]):
        retire = round(stock*offer["retirement"])
        retire_foreign = round(foreign_stock*offer["retirement"])
        us_mid_existing = stock-retire*term["midyear_retirement_fraction"]
        target = min(offer["us_sam"],ceil(required*ramp))
        starts_needed = max(0,ceil((target-us_mid_existing)/term["midyear_install_fraction"]))
        ship_us = min(starts_needed,max_ship,max(0,offer["us_sam"]-(stock-retire)))
        export_demand = round(ship_us*case["exports"]) if year>=2031 else 0
        ship_foreign = min(export_demand,max_ship-ship_us,offer["foreign_sam"]-foreign_stock+retire_foreign)
        midyear_ready = us_mid_existing+ship_us*term["midyear_install_fraction"]
        us_end = stock-retire+ship_us
        foreign_end = foreign_stock-retire_foreign+ship_foreign
        shipped = ship_us+ship_foreign

        next_blocks = max(commissioned,ceil(shipped/offer["line_block"]))
        line_capex = (next_blocks-commissioned)*offer["new_block_capex"]
        commissioned = next_blocks
        production_midpoint = worldwide_produced+shipped/2
        doublings = max(0,log2(max(1,production_midpoint)/offer["reference_cumulative"]))
        labor_saving = offer["max_robots_saving"] if year>=case["robot_year"] else 0
        learned = offer["learnable_cost"]*offer["learning_ratio"]**doublings
        landed = (offer["integrated_cost_floor"]+learned+offer["install_fulfill_warranty"]-labor_saving)*case["unit_cost_multiplier"]
        worldwide_produced += shipped

        contract_years = (stock+us_end+foreign_stock+foreign_end)*offer["paid_fraction"]/2
        hardware_sales = type_price*(ship_us+term["international_price_fraction"]*ship_foreign)
        recurring = contract_years*offer["annual_service"]
        revenue = hardware_sales+recurring
        variable = landed*shipped+contract_years*offer["service_cost"]
        fixed = offer["annual_fixed"]*case["startup_multiplier"]*1.04**(year-term["first_year"])+commissioned*offer["line_ops"]
        wc = revenue*term["working_capital"]
        cash = revenue-variable-fixed-line_capex-(wc-prior_wc)
        total_cash += cash
        npv += cash/(1+term["discount"])**(year-term["first_year"]+1)
        peak = max(peak,-total_cash)
        yield {"case":name,"embodiment":channel,"year":year,"target_midyear_installations":target,"us_new":ship_us,
               "us_retired":retire,"us_midyear_ready":floor(midyear_ready),"us_active_end":us_end,"non_us_new":ship_foreign,
               "non_us_active_end":foreign_end,"worldwide_cumulative_produced":worldwide_produced,
               "manufacturing_annual_capacity":commissioned*offer["line_block"],"robots_qualified":labor_saving>0,
               "landed_new_unit_cost":round(landed,2),"costed_paid_contract_years":round(contract_years,2),
               "hardware_revenue":round(hardware_sales),"service_revenue":round(recurring),"total_revenue":round(revenue),
               "variable_cash_cost":round(variable),"fixed_cash_cost":round(fixed),"line_capex":line_capex,
               "startup_at_year_zero":round(initial),"working_capital":round(wc),"change_working_capital":round(wc-prior_wc),
               "net_cash":round(cash),"cumulative_cash":round(total_cash),"discounted_cumulative_cash":round(npv),"peak_cash_need":round(peak)}
        stock, foreign_stock, prior_wc = us_end, foreign_end, wc


def national_year(groups, case, capacity, assets, *, close_share=0):
    count_groups = []
    slots = {asset:floor(value*assets[asset]["us_midyear_ready"]) for asset,value in capacity.items()}
    split = case["home_share"]
    total = sum(case["spot"])
    wanted_home = round(total*split)
    served_home = min(wanted_home,slots["home"])
    served_shared = min(total-wanted_home,floor(slots["shared"]*(1-close_share)))
    assisted = served_home+served_shared
    rack_users = min(sum(case["free"]),floor(slots["rack"]*(1-close_share)),served_shared)
    # Explicit scenario assumptions allocate a binding capacity shortage across the
    # eligible populations in proportion to their target successful-user counts.
    cumulative = free_cumulative = 0
    prior = free_prior = 0
    for i, (name, denom) in enumerate(groups.items()):
        schedule = case["schedule"][i]
        adaptive = case["adaptive"][i]
        cumulative += case["spot"][i]
        free_cumulative += case["free"][i]
        ending = round(assisted*cumulative/total)
        free_ending = round(rack_users*free_cumulative/sum(case["free"]))
        strict = ending-prior
        free = min(strict,free_ending-free_prior)
        passive_both = min(strict,round(case["passive_both"][i]*strict/case["spot"][i]))
        passive_only = case["passive_only"][i]
        assert 0 <= free <= strict <= adaptive <= schedule <= denom and passive_only+strict<=adaptive
        count_groups.append({"group":name,"population":denom,"scheduled":schedule,"adaptive":adaptive,
                            "joint_active_spotting":strict,"four_sessions_schedule":round(schedule*case["four_share"]),
                            "four_joint_active_spotting":round(strict*case["four_share"]),"independent_free_load":free,
                            "passive_or_human_only_with_coaching":passive_only,"both_spotting_methods":passive_both})
        prior,free_prior = ending,free_ending
    total_counts = {field:sum(x[field] for x in count_groups) for field in count_groups[0] if field!="group"}
    n = total_counts["population"]
    joint = total_counts["joint_active_spotting"]
    conventional = total_counts["passive_or_human_only_with_coaching"]+total_counts["both_spotting_methods"]
    return count_groups, {
        **total_counts,"home_users":served_home,"shared_users":served_shared,"national_joint_share":round(joint/n,7),
        "national_conventional_share":round(conventional/n,7),"schedule_majority":2*total_counts["scheduled"]>n,
        "adaptive_quarter":4*total_counts["adaptive"]>=n,"joint_ten_percent":10*joint>=n,"joint_quarter":4*joint>=n,
        "joint_majority":2*joint>n,"free_ten_percent":10*total_counts["independent_free_load"]>=n,
        "conventional_majority":2*conventional>n,
    }


def sites_cash(term, name, case, offer, shared_rows, shared_users):
    previous_sites = start_stock = cumulative = npv = peak = 0
    national_users_2036 = sum(case["spot"])*(1-case["home_share"])
    users_per_station = throughput(case)["shared"]
    for line in shared_rows:
        year = line["year"]
        operating_year = year-term["first_year"]+1
        us_stock = line["us_active_end"]
        sites = ceil(us_stock/case["shared_site_capacity"])
        us_ready = line["us_midyear_ready"]
        ready_sites = ceil(us_ready/case["shared_site_capacity"])
        active_users = min(floor(us_ready*users_per_station),round(national_users_2036*case["deployment"][operating_year-1]))
        if year==2036:
            active_users = shared_users
        funded_users = round(active_users*case["funded_share"])
        public_funding = funded_users*case["participant_funding"]
        station_purchase = line["us_new"]*offer["station_price"]
        subscription = round((us_stock+start_stock)/2*offer["paid_fraction"]*offer["annual_service"])
        fitout = max(0,sites-previous_sites)*case["buyer_site_cost"]
        overhead = ready_sites*32800+us_ready*410
        cash_spend = station_purchase+subscription+fitout+overhead
        residual = cash_spend-public_funding
        cumulative += residual
        npv += residual/(1+term["discount"])**operating_year
        peak = max(peak,cumulative)
        yield {"case":name,"year":year,"qualified_users_modeled":active_users,"funded_users":funded_users,
               "midyear_ready_sites":ready_sites,"sites_end":sites,"trainers_access_space_and_maintenance":overhead,
               "station_purchases":station_purchase,"site_fitout":fitout,"contracts":subscription,
               "gross_system_spend":cash_spend,"public_or_employer_access_funding":public_funding,
               "remaining_member_or_operator_funding":residual,"program_npv_cost_after_access_funding":round(npv),
               "program_peak_cumulative_funding":peak}
        previous_sites = sites
        start_stock = us_stock


def sensitivity_cases(config):
    for index, (name, case) in enumerate(config["adoption"].items()):
        yield name,index,case
    main = config["adoption"]["central"]
    high = config["adoption"]["high"]
    yield "central_downside",1,{**main,"price_factor":.88,"capacity_factor":.60,"unit_cost_multiplier":1.13}
    yield "central_robotics_delay",1,{**main,"robot_year":2040}
    yield "high_supply_and_site_delay",2,{**high,"capacity_factor":.46,"close_share":.18}
    yield "high_price_pressure",2,{**high,"price_factor":.81,"unit_cost_multiplier":1.10}
    yield "high_full_session_occupancy",2,{**high,"scored_set_minutes":60}
    yield "high_lower_repeat_use",2,{**high,"scored_home_repeat":.70,"scored_shared_use":.64}


def survey_rows():
    # Wilson interval with design-effect effective n as a planning approximation.
    # The production estimator uses the actual sample's replicate weights.
    for case, share, n, design in (
        ("central",.072,12500,2),("depicted_high",.53,12500,2),
        ("borderline_nominal_majority",.504,12500,2),("exactly_half",.50,12500,2),
    ):
        n_eff = n/design
        z = 1.96
        center = (share+z*z/(2*n_eff))/(1+z*z/n_eff)
        margin = z*sqrt(share*(1-share)/n_eff+z*z/(4*n_eff*n_eff))/(1+z*z/n_eff)
        yield {"case":case,"point_share":share,"drawn_completed_adults":n,"design_effect":design,
               "effective_n":round(n_eff),"lower_95":round(center-margin,6),"upper_95":round(center+margin,6),
               "point_strict_majority":share>.5,"confidence_interval_clears_half":center-margin>.5}


def market_rows(config):
    for asset, params in config["assets"].items():
        price = params["price"][1]
        local_price = price*config["term"]["international_price_fraction"]
        yield {"embodiment":asset,"measurement":"installed_slots_not_annual",
               "us_units_tam":params["us_tam"],"us_units_sam":params["us_sam"],"foreign_units_sam":params["foreign_sam"],
               "us_unit_price":price,"export_price":round(local_price,2),"us_tam_value":price*params["us_tam"],
               "us_sam_value":price*params["us_sam"],"foreign_sam_value":round(local_price*params["foreign_sam"])}
    partner = config["adjacent"]["offer"]
    price = partner["annual_us_fee"]
    local_price = price*partner["export_price_fraction"]
    yield {"embodiment":"adjacent_coach_and_access","measurement":"annual_site_contracts",
           "us_units_tam":partner["us_tam"],"us_units_sam":partner["us_sam"],"foreign_units_sam":partner["export_sam"],
           "us_unit_price":price,"export_price":round(local_price,2),"us_tam_value":price*partner["us_tam"],
           "us_sam_value":price*partner["us_sam"],"foreign_sam_value":round(local_price*partner["export_sam"])}


def midpoint_row(rows, year=2036):
    return next(r for r in rows if r["year"]==year)


def main():
    config = json.loads((ROOT/"assumptions.json").read_text())
    term = config["term"]
    asset_data = config["assets"]
    groups, national, hardware, summary, capacity_rows, buyer, buyer_summary = [],[],[],[],[],[],[]
    for label, index, case in sensitivity_cases(config):
        capacity = throughput(case)
        realized_throughput = throughput({**case, "set_minutes":case.get("scored_set_minutes",case["set_minutes"]),
                                          "home_repeat":case.get("scored_home_repeat",case["home_repeat"]),
                                          "shared_use":case.get("scored_shared_use",case["shared_use"])})
        needs = required_us_assets(case,capacity)
        copies = {}
        for channel, required in needs.items():
            book = list(hardware_cash(term,label,channel,index,case,asset_data[channel],required))
            current = midpoint_row(book)
            hardware.extend(book)
            summary.append({**current,"ten_year_npv":book[-1]["discounted_cumulative_cash"],"ten_year_peak_cash":book[-1]["peak_cash_need"]})
            capacity_rows.append({"case":label,"embodiment":channel,"adults_per_asset_in_week":round(capacity[channel],6),
                                  "realized_adults_per_asset_in_week":round(realized_throughput[channel],6),
                                  "modeled_us_target_midyear_assets":ceil(required),"actual_us_midyear_assets":current["us_midyear_ready"],
                                  "full_year_installs":current["us_new"],"worldwide_full_year_output":current["us_new"]+current["non_us_new"]})
            copies[channel] = book
        slices, merged = national_year(config["population_groups"],case,realized_throughput,
                                       {k:midpoint_row(v) for k,v in copies.items()}, close_share=case.get("close_share",0))
        national.append({"case":label,**merged})
        groups.extend({"case":label,**s} for s in slices)
        shared = asset_data["shared"]
        offer = {**shared,"station_price":round(shared["price"][index]*case.get("price_factor",1))}
        program = list(sites_cash(term,label,case,offer,copies["shared"],merged["shared_users"]))
        buyer.extend(program)
        buyer_summary.append({**midpoint_row(program),
                              "ten_year_npv_residual_cost":program[-1]["program_npv_cost_after_access_funding"],
                              "ten_year_residual_cash":program[-1]["program_peak_cumulative_funding"]})

    adjacent = config["adjacent"]
    coop_rows, coop_summary = [],[]
    target_index = 2036-adjacent["term"]["first_year"]+1
    for name, case in adjacent["cases"].items():
        us,exports = plan_account_sales(adjacent["offer"],case,target_index,robotics_delay=name=="robotics_delay")
        sales = list(simulate(adjacent["term"],adjacent["offer"],case,us,exports))
        coop_rows.extend({"case":name,**row} for row in sales)
        coop_summary.append({"case":name,**sales[target_index-1],"ten_year_npv":sales[-1]["npv_including_year_zero"],
                             "ten_year_peak_cash":sales[-1]["peak_cash_deficit"]})

    for name, rows in {
        "weekly_qualification":list(weekly_rows()),"mechanical_bounds":list(mechanics_rows()),"zero_failure_bounds":list(zero_failure_rows()),
        "survey_precision":list(survey_rows()),"population":national,"population_groups":groups,"capacity":capacity_rows,
        "hardware_annual":hardware,"hardware_summary":summary,"access_annual":buyer,"access_summary":buyer_summary,
        "coordination_annual":coop_rows,"coordination_summary":coop_summary,"markets":list(market_rows(config)),
    }.items():
        write_rows(ROOT/"projections"/f"{name}.csv",rows)

    for case in national:
        print(case["case"],case["joint_active_spotting"],case["national_joint_share"],case["joint_majority"])


if __name__ == "__main__":
    main()
