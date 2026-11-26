"""E-112 varied commercial packages and operational evidence, real 2026 dollars."""
from csv import DictReader
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import operations

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows

P=json.loads((HERE/"assumptions.json").read_text())


def supply(o,c,first,ramp):
    active_us=active_export=extra_slots=0
    for year,(ask_us,ask_export) in enumerate(zip(*ramp,strict=True),first):
        active_us,active_export=round(active_us*(1-c["churn"])),round(active_export*(1-c["churn"]))
        existing=active_us+active_export
        ready=year>=c["robot_year"]
        capacity,hours=o["qualified_numbers"] if ready else o["manual_numbers"]
        hour_per=o["after_hours_new"] if ready else o["hours_new"]
        ongoing=existing*o["hours_per_retained"]
        usable=max(0,min(floor(capacity*c["yield"]),floor((hours-ongoing)/hour_per)))
        us=min(ask_us,usable,o["us_sam"]-active_us)
        abroad=min(ask_export,usable-us,o["export_sam"]-active_export)
        active_us+=us
        active_export+=abroad
        starts=ceil((us+abroad)/c["yield"])
        field=ongoing+(us+abroad)*hour_per
        assert field<=hours and starts<=capacity
        extra=max(0,starts-o["manual_numbers"][0]-extra_slots)
        extra_slots+=extra
        yield {
            "year":year,"independently_qualified_physical_automation":ready,"requested_us":ask_us,"requested_export":ask_export,
            "accepted_us":us,"accepted_export":abroad,"all_gross_acceptable_factory_inputs":starts,"gross_input_capacity":capacity,
            "field_hours_allocated":field,"certified_field_capacity":hours,"new_production_slots":extra
        }


def development(o,c,first):
    years=list(range(P["program_start"],first))
    weights=[1+3*i/max(1,len(years)-1) for i in range(len(years))]
    return [
        {"year":y,"preauthority_cash_cost":round(o["initial_investment"]*c["cost_multiplier"]*w/sum(weights)),"revenue":0}
        for y,w in zip(years,weights,strict=True)
    ]


def paid_cash(o,c,first,capacity,pre):
    term={**P,"first_year":first}
    epoch=P["program_start"]
    discount=P["discount_rate"]
    cumulative=-sum(r["preauthority_cash_cost"] for r in pre)
    pv=-sum(r["preauthority_cash_cost"]/(1+discount)**(r["year"]-epoch) for r in pre)
    prior_wc=0
    peak=-cumulative
    recurring=simulate(term,o,c,[r["accepted_us"] for r in capacity],[r["accepted_export"] for r in capacity])
    for row,cap in zip(recurring,capacity,strict=True):
        w=c["cost_multiplier"]
        sold=cap["accepted_us"]+cap["accepted_export"]
        hardware=o["price"]*c["price_multiplier"]*(cap["accepted_us"]+o["export_price_fraction"]*cap["accepted_export"])
        labor=o["qualified_assembly"] if cap["independently_qualified_physical_automation"] else o["manual_assembly"]
        factory=(o["materials"]+labor)*cap["all_gross_acceptable_factory_inputs"]*w
        site=sold*o["site_delivery"]*w
        extra=cap["new_production_slots"]*o["extra_slot_cost"]*w
        wc=hardware*P["working_capital_fraction_of_revenue"]
        net=row["cash_flow_before_tax_debt"]+hardware-factory-site-extra-(wc-prior_wc)
        prior_wc=wc
        cumulative+=net
        pv+=net/(1+discount)**(cap["year"]-epoch)
        peak=max(peak,-cumulative)
        yield {
            **row,"installation_and_equipment_receipts":round(hardware),"physical_manufacturing_and_labor":round(factory),
            "qualified_site_delivery_cash":round(site),"incremental_tooling_cash":round(extra),
            "combined_net_cash_including_working_capital":round(net),"cash_to_date_from_2027":round(cumulative),
            "full_program_peak_financing_to_date":round(peak),"full_program_npv_at_2027":round(pv)
        }


def financials():
    market,summary,years,capacity,preauthority=[],[],[],[],[]
    fields="unit annual_us_tam us_sam export_sam price annual_us_fee initial_investment materials manual_assembly qualified_assembly site_delivery".split()
    for name,o in P["offers"].items():
        market.append({"offer":name,**{k:o[k] for k in fields},"annual_us_list_tam":o["annual_us_tam"]*(o["price"]+o["annual_us_fee"])})
        for label,c in P["cases"].items():
            first=o["first_by_case"][label]
            elapsed=P["report_year"]-first+1
            goal=o["series_target"] if label=="series_high" else None
            before=development(o,c,first)
            limits=list(supply(o,c,first,plan_account_sales(o,c,elapsed,active_target=goal)))
            paid=list(paid_cash(o,c,first,limits,before))
            ids={"offer":name,"case":label}
            preauthority.extend({**ids,**r} for r in before)
            years.extend({**ids,**r} for r in paid)
            capacity.extend({**ids,**r} for r in limits)
            y=paid[elapsed-1] if elapsed>0 else dict.fromkeys(paid[0],0)
            pre_cost=next((r["preauthority_cash_cost"] for r in before if r["year"]==2036),0)
            spend=("variable_cash_cost fixed_cash_opex ongoing_cash_capex physical_manufacturing_and_labor "
                   "qualified_site_delivery_cash incremental_tooling_cash").split()
            summary.append({
                **ids,"first_paid_year":first,"live_us_2036":y["us_active_end"],"live_export_2036":y["non_us_active_end"],
                "receipts_world_2036":y["installation_and_equipment_receipts"]+y["revenue_us"]+y["revenue_non_us"],
                "spend_before_working_capital_2036":sum(y[k] for k in spend)+pre_cost,
                "net_cash_2036":y["combined_net_cash_including_working_capital"]-pre_cost,
                "peak_total_cash_required":paid[-1]["full_program_peak_financing_to_date"],
                "ten_paid_year_npv_at_2027":paid[-1]["full_program_npv_at_2027"],"series_target":goal or "",
                "series_target_shortfall":max(0,goal-y["us_active_end"]) if goal else ""
            })
    return {"market_terms":market,"offer_summary":summary,"ten_operating_year_cash":years,
            "qualified_installation_capacity":capacity,"development_before_approval":preauthority}


def linked_ceilings():
    path=HERE.parent/"E-111-electric-ducted-fan-business-aircraft"/"projections"/"linked_e110_qualification_ceiling.csv"
    with path.open() as file:
        original={int(r["year"]):int(r["same_airframe_and_legs_target"]) for r in DictReader(file)}
    for row in adoption.series_backcast():
        year=row["year"]
        joint=row["same_aircraft_already_in_e110_and_e111_scope"]
        assert joint<=min(original[year],row["with_verified_fast_booking_program"])
        yield {"year":year,"prior_e110_and_e111_full_joint":original[year],"e112_aircraft_fast_scope":row["with_verified_fast_booking_program"],
               "same_airframe_and_ordinary_mission_all_three":joint}


def lead_coverage(summary):
    rates={"base":.55,"central":.68,"series_high":.87}
    for national in adoption.reach():
        case=national["case"]
        if case not in rates:
            continue
        actual={r["offer"]:r["live_us_2036"] for r in summary if r["case"]==case}
        fast=floor(actual["site_dispatch_and_original_booking_audit"]*rates[case])
        literal_segmented=floor(actual["approved_segmented_forward_hull_and_berth"]*.79)
        literal_contiguous=floor(actual["approved_contiguous_forward_hull_and_berth"]*.78*.90)
        simultaneous=floor(literal_segmented*.76)+floor(literal_contiguous*.81)
        for scope,target,provided in (
            ("unique_qualified_fast_airports",national["independently_prepared_fast_airports_all_eligible_cabins"],fast),
            ("physical_full_forward_cabins",national["recurrent_original_forward_glazing_and_berth"],literal_segmented+literal_contiguous),
            ("actual_same_cabin_fast_service",national["joint_same_cabin_and_20_minute_program"],simultaneous)
        ):
            assert provided<=target
            yield {"case":case,"scope":scope,"independent_scope_market_target":target,
                   "lead_available_actual_scope":provided,"remaining_provider_gap":target-provided}


def main():
    finance=financials()
    outputs={
        "approved_forecast":list(adoption.forecast()),"us_deployment_and_bookings":list(adoption.reach()),
        "series_high_cabin_and_network":list(adoption.series_backcast()),"linked_aircraft_ceilings":list(linked_ceilings()),
        "original_pressure_and_clear_area":list(operations.loads()),"original_approved_eye_sizing":list(operations.sightlines()),
        "illustrative_departure_chain":list(operations.ground_timing()),
        "operator_site_unit_economics":list(operations.operator_unit_economics()),
        "fifty_booking_date_clustering":list(operations.original_cohort_sensitivity()),
        "sample_interval_sensitivity":list(operations.confidence()),"original_segmented_program_budget":adoption.scope_validation_budget(),
        "lead_coverage_and_gaps":list(lead_coverage(finance["offer_summary"])),**finance
    }
    for name,records in acceptance.examples().items():
        outputs[f"original_{name}_examples"]=[{"case":k,**v} for k,v in records.items()]
    for name,rows in outputs.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__=="__main__":
    main()
