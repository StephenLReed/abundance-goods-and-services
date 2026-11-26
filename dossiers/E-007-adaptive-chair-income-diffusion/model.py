"""Reproduce scope, capacity, affordability and ten-year E-007 cash and funding."""

import json
from math import ceil, floor
from pathlib import Path
import sys

import access
import capacity
import diffusion


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE / "assumptions.json").read_text())
TARGET = P["reference_year"]


def allocation(offer, case, opening, demand, donor_schedule=None):
    active_us = active_other = added_slots = certified_spares_in_pool = 0
    for year,(want_us,want_other) in enumerate(zip(*demand,strict=True),opening):
        automation = year >= case["physical_ready"]
        prior = active_us + active_other
        active_us,active_other = (round(x * (1-case["churn"])) for x in (active_us,active_other))
        release = floor((prior-active_us-active_other) * offer["asset_return_recovery_fraction"])
        certified_spares_in_pool += release
        chargeable_reserves = ceil(prior * offer["reserve_fraction"])
        started = offer["automated_starts"] if automation else offer["conventional_starts"]
        suitable = floor(started * case["yield_rate"])
        maximum_new = max(0, suitable - chargeable_reserves) + certified_spares_in_pool
        donor_us, donor_other = (want_us, want_other)
        if donor_schedule is not None:
            donor_us = floor(.60 * donor_schedule.get(min(year,TARGET),0))
            donor_other = floor(.30 * donor_us)
        sold_us = min(want_us,offer["us_sam"]-active_us,maximum_new,donor_us)
        sold_other = min(want_other,offer["export_sam"]-active_other,maximum_new-sold_us,donor_other)
        reissues = min(certified_spares_in_pool,sold_us+sold_other)
        certified_spares_in_pool -= reissues
        factory_produced = sold_us + sold_other - reissues + chargeable_reserves
        expansions = 0
        if automation:
            expansions = max(0,factory_produced-offer["conventional_starts"]-added_slots)
            added_slots += expansions
        active_us += sold_us
        active_other += sold_other
        assert factory_produced <= suitable
        yield {"year":year,"qualified_physical_automation_ready":automation,"wanted_new_us":want_us,"wanted_new_export":want_other,
               "delivered_us":sold_us,"delivered_export":sold_other,"post_yield_qualified_units":suitable,
               "new_units_and_warranty_from_lots":factory_produced,"units_reserved_for_existing_households":chargeable_reserves,
               "certified_returned_fleet_assets_in_year":release,"certified_reissues_with_current_new_service":reissues,
               "certified_assets_in_pool_at_end":certified_spares_in_pool,"new_calibrated_tooling_slots":expansions,
               "independent_us_donor_availability_cap_if_reissued":donor_us if donor_schedule is not None else "",
               "independent_export_donor_availability_cap_if_reissued":donor_other if donor_schedule is not None else ""}


def cashflow(offer, case, launch, installation):
    us = [r["delivered_us"] for r in installation]
    ex = [r["delivered_export"] for r in installation]
    rows = simulate({**P,"first_year":launch},offer,case,us,ex)
    cash = npv = -offer["initial_investment"] * case["cost_multiplier"]
    peak = -cash
    old_wc = 0
    for r,d in zip(rows,installation,strict=True):
        us,ex = d["delivered_us"],d["delivered_export"]
        factor = case["cost_multiplier"]
        unit_cash = (us + offer["export_price_fraction"]*ex) * offer["unit_sale"] * case["price_multiplier"]
        labor = offer["robot_handling"] if d["qualified_physical_automation_ready"] else offer["conventional_handling"]
        parts_and_assembly = (offer["part_cost"]/case["yield_rate"] + labor + offer["logistics"]) * d["new_units_and_warranty_from_lots"] * factor
        reissues = d["certified_reissues_with_current_new_service"] * offer["clean_and_recertify_cash"] * factor
        installed_asset_cash = parts_and_assembly if offer["asset_return_recovery_fraction"] else 0
        exp = d["new_calibrated_tooling_slots"] * offer["tooling_per_slot"] * factor
        wc = unit_cash*P["working_capital_fraction_of_revenue"]
        flow = r["cash_flow_before_tax_debt"] + unit_cash - parts_and_assembly - reissues - exp - (wc-old_wc)
        old_wc = wc
        cash += flow
        peak = max(peak,-cash)
        npv += flow / (1+P["discount_rate"])**r["operating_year"]
        yield {**r,"equipment_or_installation_cash_receipts":round(unit_cash),"manufacture_and_reserved_production_cash":round(parts_and_assembly),
               "portion_building_vendor_owned_service_assets":round(installed_asset_cash),"refitting_returned_fleet_assets_cash":round(reissues),
               "incremental_factory_tooling_cash":round(exp),"ending_working_capital":r["ending_working_capital"]+round(wc),
               "cash_flow_before_tax_debt":round(flow),"cumulative_cash_including_year_zero":round(cash),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def finance(physical_flows):
    annual,summary,production,markets = [],[],[],[]
    national_donor = {(r["case"],r["year"]):r["legitimate_reissues_with_no_double_home_credit"] for r in physical_flows}
    for name,o in P["offers"].items():
        terms = ("unit","annual_us_tam","us_sam","export_sam","unit_sale","annual_us_fee","part_cost","conventional_handling","robot_handling","logistics")
        markets.append({"offer":name,**{k:o[k] for k in terms},
                        "annual_new_us_tam_inclusive_first_year_at_list":o["annual_us_tam"]*(o["unit_sale"]+o["annual_us_fee"])})
        for case,c in P["cases"].items():
            start = o["launch"]+c["delay"]
            donors = None
            if name=="certified_reissued_purchase":
                proxy = {"weak_demand_and_channel_execution":"base","physical_automation_delayed":"central"}.get(case,case)
                donors = {y:count for (scope,y),count in national_donor.items() if scope==proxy}
                start = max(start,min(y for y, count in donors.items() if count>0))
            through = TARGET-start+1
            goal = o["high_target"] if case=="series_high" else None
            planned = plan_account_sales(o,c,through,active_target=goal)
            deliveries = list(allocation(o,c,start,planned,donors))
            ar = list(cashflow(o,c,start,deliveries))
            key = {"offer":name,"case":case}
            annual.extend({**key,**r} for r in ar)
            production.extend({**key,**r} for r in deliveries)
            r = ar[through-1]
            revenue = sum(r[k] for k in ("revenue_us","revenue_non_us","equipment_or_installation_cash_receipts"))
            cost = sum(r[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","manufacture_and_reserved_production_cash",
                                       "refitting_returned_fleet_assets_cash","incremental_factory_tooling_cash"))
            summary.append({**key,"paid_launch_year":start,"us_active_units_end_2036":r["us_active_end"],"us_new_units_2036":r["new_us_accounts"],
                            "non_us_active_units_end_2036":r["non_us_active_end"],"global_2036_receipts":revenue,"global_2036_cash_cost_before_working_capital":cost,
                            "global_2036_net_cash":r["cash_flow_before_tax_debt"],"peak_financing_need":ar[-1]["peak_cash_deficit"],
                            "10y_npv":ar[-1]["npv_including_year_zero"],"high_paid_unit_target":goal or "",
                            "miss_to_high_paid_target":max(0,goal-r["us_active_end"]) if goal else ""})
    return {"annual_cash":annual,"cash_summary":summary,"production_and_service_asset_flow":production,"market_terms":markets}


def coverage(summary, adopted):
    use_rate = {"access_mass_oem":.83,"premium_purchase":.81,"certified_reissued_purchase":.75,
                "long_term_home_lease":.72,"furnished_home_contract":.77}
    requirement = sum(r["distinct_active_homes_at_year_end"] for r in adopted if r["case"]=="series_high" and r["year"]==TARGET)
    accounts = {r["offer"]:r["us_active_units_end_2036"] for r in summary if r["case"]=="series_high"}
    coverage = [floor(accounts[k] * v / (1.14 if "purchase" in k or k=="access_mass_oem" else 1.04)) for k,v in use_rate.items()]
    leader = max(coverage)
    for duplicate in (0,.20,.40):
        homes = leader+round((sum(coverage)-leader)*(1-duplicate))
        yield {"overlap_across_additional_qualifying_offer_counts":duplicate,"distinct_qualified_home_target":requirement,
               "modeled_paid_portfolio_verified_households":homes,"additional_eligible_households_other_providers_required":requirement-homes}


def study_cost():
    for name,units,price in (
        ("independent income-ranked probability survey",25_000,410),
        ("separate original active use and consent corroboration subpanel",4200,790),
        ("same-unit engineering and refurbished-channel evidence",48,57_500),
        ("comparison of home lease, voucher and outfitting uptake",18,140_000),
        ("auditable data processing, survey review and support",1,910_000),
    ):
        yield {"scope":name,"proposed_study_units":units,"unit_2026_cost":price,"full_cost":units*price}


def main():
    routes = {name:list(diffusion.source_route(name,terms)) for name,terms in diffusion.DEPLOYMENTS.items()}
    adopted = list(diffusion.portfolio_adoption(routes))
    supported = list(capacity.support_requirements(adopted))
    physical_flows = list(capacity.unit_reconciliation(adopted))
    financial = finance(physical_flows)
    rows = {"approved_source_forecast":list(diffusion.source_forecast(routes)),
            "approved_original_paths_over_time":[r for observations in routes.values() for r in observations],
            "approved_source_summary":list(diffusion.source_summary(routes)),
            "household_observation_fixtures":list(access.fixtures()),"simultaneous_survey_fixtures":list(access.survey_examples()),
            "portfolio_adoption_by_fifth_and_year":adopted,"national_unit_and_manufacturing_flow":physical_flows,
            "national_peak_factory_line_equivalents":list(capacity.line_equivalents(physical_flows)),
            "affordability_by_income_rank":list(capacity.affordability()),"experience_curve":list(capacity.learning_curve()),
            "program_required_home_outcomes":supported,"ten_year_sponsor_cash":list(capacity.support_cash(supported)),
            "independent_study_cost":list(study_cost()),"high_provider_gaps":list(coverage(financial["cash_summary"],adopted)),**financial}
    for filename, data in rows.items():
        write_rows(HERE/"projections"/f"{filename}.csv",data)


if __name__ == "__main__":
    main()
