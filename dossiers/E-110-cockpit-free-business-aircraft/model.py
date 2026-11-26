"""Reproduce E-110 approved probabilities and dated, supply-limited paid operation."""
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TERM=json.loads((HERE/"assumptions.json").read_text())
REFERENCE=TERM["reference_year"]
EPOCH=TERM["program_epoch"]


def qualified_capacity(offer, case, first, orders):
    active_us = active_export = overbuilt_slots = 0
    retention = 1-case["churn"]
    yld = case["yield_rate"]
    for year,(requested_us,requested_other) in enumerate(zip(*orders,strict=True),first):
        active_us,active_export=round(active_us*retention),round(active_export*retention)
        installed_base=active_us+active_export
        automated=year>=case["robot_year"] and offer["onsite_hours_saved_after_verification"]>0
        mode="qualified" if automated else "conventional"
        starts_available=offer[f"{mode}_starts"]
        hours_available=offer[f"{mode}_site_hours"]
        maintenance_hours=installed_base*offer["site_hours_per_retained"]
        new_hours=offer["site_hours_per_new"]-(offer["onsite_hours_saved_after_verification"] if automated else 0)
        slots=max(0,min(floor(starts_available*yld),floor((hours_available-maintenance_hours)/new_hours)))
        us=min(requested_us,slots,offer["us_sam"]-active_us)
        outside=min(requested_other,slots-us,offer["export_sam"]-active_export)
        actual_starts=ceil((us+outside)/yld)
        actual_hours=maintenance_hours+(us+outside)*new_hours
        assert actual_starts<=starts_available and actual_hours<=hours_available
        expanded_now=max(0,actual_starts-offer["conventional_starts"]-overbuilt_slots)
        overbuilt_slots+=expanded_now
        active_us+=us
        active_export+=outside
        yield {
            "year":year, "qualified_physical_work_available":automated,
            "domestic_authority_and_offering_live":True,
            "separate_export_supported":year-first+1>=offer["export_open_year"],
            "requested_domestic":requested_us,"requested_export":requested_other,"accepted_domestic":us,
            "accepted_export":outside,"site_hour_capacity":hours_available,"site_hours_committed":actual_hours,
            "starts_capacity":starts_available,"factory_or_retrofit_starts":actual_starts,
            "additional_tooling_slots":expanded_now
        }


def development_costs(offer,case,first):
    epochs=list(range(EPOCH,first))
    weights=[1+3*i/max(1,len(epochs)-1) for i in range(len(epochs))]
    total=offer["initial_investment"]*case["cost_multiplier"]
    return [
        {"year":year, "operating_receipts":0, "cash_development_before_authority":round(total*share/sum(weights))}
        for year,share in zip(epochs,weights,strict=True)
    ]


def cash_schedule(offer,case,first,capacity,development):
    service=simulate({**TERM,"first_year":first},offer,case,
                     [r["accepted_domestic"] for r in capacity],[r["accepted_export"] for r in capacity])
    balance=-sum(r["cash_development_before_authority"] for r in development)
    discount=TERM["discount_rate"]
    discounted=-sum(r["cash_development_before_authority"]/(1+discount)**(r["year"]-EPOCH) for r in development)
    peak=-balance
    last_equipment_wc=0
    multiplier=case["cost_multiplier"]
    for row,cap in zip(service,capacity,strict=True):
        local, abroad=cap["accepted_domestic"],cap["accepted_export"]
        sold=local+abroad
        equipment=(local+abroad*offer["export_price_fraction"])*offer["equipment_price"]*case["price_multiplier"]
        labor=offer["qualified_automated_labor"] if cap["qualified_physical_work_available"] else offer["manual_labor"]
        physical=(offer["materials"]+labor)*cap["factory_or_retrofit_starts"]*multiplier
        installation=offer["installation_cost"]*sold*multiplier
        upkeep=offer["warranty_cost_per_retained"]*row["account_years"]*multiplier
        tooling=offer["tooling_cost_per_added_start"]*cap["additional_tooling_slots"]*multiplier
        wc=equipment*TERM["working_capital_fraction_of_revenue"]
        total_net=row["cash_flow_before_tax_debt"]+equipment-physical-installation-upkeep-tooling-(wc-last_equipment_wc)
        last_equipment_wc=wc
        balance+=total_net
        peak=max(peak,-balance)
        discounted+=total_net/(1+discount)**(cap["year"]-EPOCH)
        yield {
            **row,"equipment_cash_receipts":round(equipment),"direct_production_cash":round(physical),
            "installation_and_delivery":round(installation),"warranty_and_reserves":round(upkeep),"additional_tooling":round(tooling),
            "ending_working_capital":row["ending_working_capital"]+round(wc),"cash_flow_before_tax_debt":round(total_net),
            "cumulative_cash_including_development":round(balance),"peak_financing_including_development":round(peak),
            "program_npv_as_of_2027":round(discounted)
        }


def financial_tables():
    summaries, operations, physical, prerequisites, markets=[],[],[],[],[]
    fields=(
        "unit annual_us_tam us_sam export_sam equipment_price annual_us_fee materials manual_labor "
        "qualified_automated_labor installation_cost initial_investment"
    ).split()
    for name,offer in TERM["offers"].items():
        markets.append({"offer":name,**{key:offer[key] for key in fields},
                        "us_annual_list_tam":offer["annual_us_tam"]*(offer["equipment_price"]+offer["annual_us_fee"])})
        for scenario,case in TERM["cases"].items():
            first=offer["first_pay_by_case"][scenario]
            age=REFERENCE-first+1
            target=offer["us_2036_target_high"] if scenario=="series_high" else None
            orders=plan_account_sales(offer,case,age,active_target=target)
            supply=list(qualified_capacity(offer,case,first,orders))
            before=development_costs(offer,case,first)
            cash=list(cash_schedule(offer,case,first,supply,before))
            identity={"offer":name,"case":scenario}
            operations.extend({**identity,**row} for row in cash)
            physical.extend({**identity,**row} for row in supply)
            prerequisites.extend({**identity,**row} for row in before)
            y={k:0 for k in cash[0]} if age<=0 else cash[age-1]
            pre_y=next((row["cash_development_before_authority"] for row in before if row["year"]==REFERENCE),0)
            receipts=y["equipment_cash_receipts"]+y["revenue_us"]+y["revenue_non_us"]
            cost_fields=(
                "variable_cash_cost fixed_cash_opex ongoing_cash_capex direct_production_cash installation_and_delivery "
                "warranty_and_reserves additional_tooling"
            ).split()
            summaries.append({
                **identity,"first_paid_year":first,"active_us_2036":y["us_active_end"],"active_export_2036":y["non_us_active_end"],
                "world_receipts_2036":receipts,"world_cash_cost_before_working_capital_2036":sum(y[k] for k in cost_fields)+pre_y,
                "net_cash_2036":y["cash_flow_before_tax_debt"]-pre_y,
                "partner_capital_need":cash[-1]["peak_financing_including_development"],
                "npv_at_2027_after_ten_paid_years":cash[-1]["program_npv_as_of_2027"],
                "lead_series_high_target":target or "","unfilled_lead_series_target":max(0,target-y["us_active_end"]) if target else ""
            })
    return {"annual_paid_cash":operations,"annual_preapproval_cost":prerequisites,"qualified_production":physical,
            "offer_summary":summaries,"market_terms":markets}


def provider_and_field_gap(reach,summaries):
    scopes=(
        ("active_advanced_two_pilot_aircraft","two_pilot_advanced_assistance_retrofit",.81),
        ("active_authorized_one_pilot_aircraft","one_pilot_certified_derivative",.89),
        ("active_normally_unoccupied_retained_station","remotely_managed_retained_station_derivative",.84),
        ("active_strict_cockpit_free_passenger_aircraft","strict_cockpit_free_passenger_program",.93),
        ("separate_remote_cargo_aircraft_may_overlap_operators","loaded_cargo_remote_conversion",.63),
    )
    for row in reach[:3]:
        case=row["case"]
        paid={s["offer"]:s["active_us_2036"] for s in summaries if s["case"]==case}
        for service,offer,rate in scopes:
            qualified=floor(paid[offer]*rate)
            target=row[service]
            assert qualified<=target,(case,service,qualified,target)
            yield {"case":case,"service":service,"national_target":target,"lead_ordinary_service":qualified,
                   "other_or_remaining_service":target-qualified}


def main():
    reach=list(adoption.adoption())
    financial=financial_tables()
    outputs={
        "approved_forecast":list(adoption.approval_probabilities()),"us_adoption_and_service":reach,
        "series_high_fleet_backcast":list(adoption.backcast()),
        "illustrative_remote_intervention_overlap":list(adoption.intervention_and_exposure()),
        "zero_event_exposure_limits":list(adoption.exposure_only()),"charter_unit_economics":list(adoption.aircraft_unit()),
        "strict_initial_program_budget":list(adoption.launch_project_budget()),
        "illustrative_charter_cash":list(adoption.charter_commercial_path()),
        "original_service_acceptance":[{"case":k,**v} for k,v in acceptance.examples().items()],
        "provider_scope":list(provider_and_field_gap(reach,financial["offer_summary"])),**financial
    }
    for name,rows in outputs.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__=="__main__":
    main()
