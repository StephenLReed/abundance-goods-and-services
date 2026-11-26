"""E-011 economics, shared cost allocations and authorized outcome evidence replay."""

from collections import defaultdict
import json
from math import ceil, floor
from pathlib import Path
import sys

import evidence_gate
import planning


HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

P=json.loads((HERE/"assumptions.json").read_text())
TARGET=P["target_year"]
SCOPES={
    "owner_authorized_telemetry":"eligible_cooperating_independently_operated_assets",
    "hosted_fixed_optical":"series_or_case_need_hosted_plus_station_observation",
    "dedicated_small_inspector":"series_or_case_need_dedicated_small",
    "recoverable_large_hosted_survey":"series_or_case_need_survey_from_large_carrier",
    "spaceport_and_docked_station_inspection":"series_or_case_need_station_docked_campaign",
}
CARRIER_NEED={
    "recoverable_large_hosted_survey":"paid_external_large_carrier_flights_reference",
    "spaceport_and_docked_station_inspection":"paid_docked_carrier_flights_reference",
}


def approved_options(economy):
    return {(r["case"], r["market"]): r for r in economy}


def scoped_demand(o,case_name,case,opening):
    high = case_name == "series_high"
    pattern = o["central_us_bookings"]
    to_target = TARGET-opening
    factor = o["high_us_completions"]/(pattern[to_target]*case["attempt_success"]) if high else case["ramp_multiplier"]
    for year, norm in enumerate(pattern,opening):
        domestic = round(norm*factor)
        international = round(domestic * o["export_demand_per_us"]) if year-opening>=1 else 0
        yield year,domestic,international


def assets_and_finance(key,o,case_name,c,market):
    supply_case = {"launch_and_qualification_downturn":"base","physical_automation_delayed":"central"}.get(case_name,case_name)
    us,export = (market[supply_case,x] for x in ("us","outside_us"))
    opening=o["first_year"]+c["first_paid_delay"]
    retained=0
    cash=npv=-o["initial_development"]*c["captured_margin_cost"]
    peak=-cash
    last_working=0
    for year,want_us,want_export in scoped_demand(o,case_name,c,opening):
        service_year=year-opening+1
        ready=year>=c["robotics_year"]
        months_available= min(1, .56+ .091*(service_year-1))
        cap_us=ceil(min(us[SCOPES[key]],o["annual_us_sam"])*months_available)
        cap_export=ceil(min(export[SCOPES[key]],o["annual_export_sam"])*months_available)
        wanted_us,wanted_export=min(want_us,cap_us),min(want_export,cap_export)
        schedule_limit=floor((o["annual_qualified_slots_linear_start"]+(service_year-1)*o["annual_qualified_slots_growth"])*c["approval_and_range_factor"])
        jobs_per_slot=o["per_slot"]
        fleet = o["classification"] in ("hosted_fleet","small_fleet")
        carrier = key in CARRIER_NEED
        build=carriers=0
        if fleet:
            retained=floor(retained*o["fleet_asset_survival"])
            needed_slots=max(0,ceil((wanted_us+wanted_export)/(jobs_per_slot*c["attempt_success"]))-retained)
            prequalified_factory_intake=.57 if not ready else 1
            build=min(needed_slots,floor(prequalified_factory_intake*schedule_limit))
            slots=retained+build
            retained=slots
        elif carrier:
            earliest_tier=ceil((us[CARRIER_NEED[key]]+export[CARRIER_NEED[key]])*months_available)
            carriers=min(schedule_limit,earliest_tier,ceil((wanted_us+wanted_export)/(jobs_per_slot*c["attempt_success"])))
            slots=carriers
        else:
            slots=schedule_limit
        cap_all=slots*jobs_per_slot
        accepted_us=min(cap_all,wanted_us)
        accepted_export=min(cap_all-accepted_us,wanted_export)
        # Floor actual scoped outcomes, allowing a single booked demonstration in early small cohorts.
        good_us=round(accepted_us*c["attempt_success"])
        good_export=round(accepted_export*c["attempt_success"])
        unsuccessful=accepted_us+accepted_export-good_us-good_export
        qualify_cash=o["list_price"]*c["discount_to_list"]
        revenue=(good_us+o["export_price_fraction"]*good_export)*qualify_cash
        ordinary=o["robot_cost"] if ready else o["conventional_cost"]
        operations=(accepted_us+accepted_export)*(ordinary+o["third_party_ops"])
        fixed=o["annual_fixed"]*(1+o["fixed_real_growth"])**(service_year-1)
        allocated_assets= (build+carriers)*o["per_reserved_slot_asset_or_charter_cost"]
        cost=(operations+fixed+allocated_assets)*c["captured_margin_cost"]
        working=revenue*P["working_capital_fraction"]
        net=revenue-cost-(working-last_working)
        last_working=working
        cash+=net
        npv+=net/((1+P["real_discount"])**service_year)
        peak=max(peak,-cash)
        yield {"calendar_year":year,"operating_year":service_year,"physical_automation_measured_and_available":ready,
               "planned_us_eligible_demand":want_us,"planned_outside_us_eligible_demand":want_export,
               "bounded_us_eligible_contract_opportunities":cap_us,"bounded_export_eligible_contract_opportunities":cap_export,
               "external_carrier_slots_resourced":carriers,"new_authorized_host_or_small_inspection_assets":build,
               "active_funded_compatible_capacity_slots":slots,"booked_us":accepted_us,"booked_elsewhere":accepted_export,
               "completed_and_conclusive_us":good_us,"completed_and_conclusive_elsewhere":good_export,
               "booked_but_unresolved_or_failed":unsuccessful,"global_scope_receipts":round(revenue),
               "capex_charter_or_hardware_cash":round(allocated_assets*c["captured_margin_cost"]),"attempt_variable_cash":round(operations*c["captured_margin_cost"]),
               "program_fixed_cash":round(fixed*c["captured_margin_cost"]),"total_global_cash_cost_before_working_capital":round(cost),
               "working_capital_requirement":round(working),"net_cash":round(net),"cumulative_cash":round(cash),
               "peak_financing_need":round(peak),"npv_including_development":round(npv)}


def finances(economy):
    market=approved_options(economy)
    annual,summary,tams=[],[],[]
    for key,o in P["offers"].items():
        terms=("unit","list_price","annual_us_tam","annual_us_sam","annual_export_sam","per_slot","per_reserved_slot_asset_or_charter_cost")
        tams.append({"offer":key,**{k:o[k] for k in terms},"theoretical_us_tam_at_list":o["list_price"]*o["annual_us_tam"]})
        for case,terms in P["cases"].items():
            ar=list(assets_and_finance(key,o,case,terms,market))
            info={"offer":key,"case":case}
            annual.extend({**info,**r} for r in ar)
            last=ar[-1]
            a=next(r for r in ar if r["calendar_year"]==TARGET)
            target=o["high_us_completions"] if case=="series_high" else 0
            first_paid=next((r["calendar_year"] for r in ar if r["global_scope_receipts"]>0),"")
            summary.append({**info,"conditional_program_start_year":ar[0]["calendar_year"],"first_paid_delivery_in_projection":first_paid,
                            "us_conclusive_outcomes_in_2036":a["completed_and_conclusive_us"],
                            "completed_elsewhere_in_2036":a["completed_and_conclusive_elsewhere"],
                            "2036_global_receipts":a["global_scope_receipts"],"2036_global_cash_cost":a["total_global_cash_cost_before_working_capital"],
                            "2036_net_cash":a["net_cash"],"peak_financing_needed":last["peak_financing_need"],"ten_year_npv":last["npv_including_development"],
                            "desired_high_us_if_any":target or "","unfunded_or_unavailable_share_of_offer_target":max(0,target-a["completed_and_conclusive_us"]) if target else ""})
    return {"annual_offer_cash":annual,"cash_summary":summary,"market_terms":tams}


def supply(economy,results):
    total=defaultdict(int)
    home=next(r for r in economy if r["case"]=="series_high" and r["market"]=="us")
    pathways=[r for r in results if r["case"]=="series_high" and r["offer"]!="owner_authorized_telemetry"]
    for r in pathways:
        key=r["offer"]
        expected=home[SCOPES[key]]
        supplied=r["us_conclusive_outcomes_in_2036"]
        total["requested"]+=expected
        total["supplied"]+=supplied
        yield {"path":key,"2036_expected_us_diagnostics_needed_in_path":expected,"lead_offer_verified_deliveries":supplied,
               "documented_independent_delivery_must_cover":expected-supplied}
    yield {"path":"sum_of_distinct_physical_diagnostic_requests","2036_expected_us_diagnostics_needed_in_path":total["requested"],
           "lead_offer_verified_deliveries":total["supplied"],"documented_independent_delivery_must_cover":total["requested"]-total["supplied"]}


def acceptance_costs():
    for scope,n,cost in (
        ("owner consent, test protocol and calibrated target evidence",2,410000),
        ("independent data and mission acceptance equipment",8,460000),
        ("cooperating hosted verification including approved leased capacity",2,4500000),
        ("dedicated inspector qualification and independent validation",2,12600000),
        ("carrier shared-flight recovery demonstration and acceptance",1,26800000),
        ("receipts, independent audit, physical safety and handling evidence",1,2900000),
    ):
        yield {"scope":scope,"independent_study_units":n,"unit_2026_cost":cost,"full_observation_budget":n*cost}


def main():
    economy=list(planning.demand())
    financial=finances(economy)
    tables={"approved_outcome_forecast_reference":list(planning.forecast()),"cooperating_adoption":economy,
            "first_flight_evidence_fixtures":list(evidence_gate.examples()),"repeat_and_cost_fixtures":list(evidence_gate.repeat_examples()),
            "original_primary_aspect_fixtures":list(evidence_gate.primary_aspect_examples()),
            "matched_original_diagnostic_comparison":list(evidence_gate.matched_diagnostics()),"program_cost_per_completed_flight":list(planning.program_cost()),
            "compatible_capacity_reference":list(planning.payload_access()),"series_high_provider_shortfalls":list(supply(economy,financial["cash_summary"])),
            "independent_evidence_budget":list(acceptance_costs()),**financial}
    for key,rows in tables.items():
        write_rows(HERE/"projections"/f"{key}.csv",rows)


if __name__=="__main__":
    main()
