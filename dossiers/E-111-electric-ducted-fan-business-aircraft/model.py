"""E-111 dated offer cash, field capacity, and verified aviation scope."""
import csv
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import mission

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

PARAM=json.loads((HERE/"assumptions.json").read_text())
START=PARAM["base_year"]
REF=PARAM["reference_year"]


def site_capacity(offer, operating_year):
    scope=offer["support_source_type"]
    if scope=="hydrogen":
        hubs=2+2*operating_year
        return hubs,hubs*4
    if scope=="battery":
        hubs=1+2*operating_year
        return hubs,hubs*3
    if scope=="series_liquid":
        hubs=3+6*operating_year
        return hubs,hubs*11
    return 0,offer["us_sam"]+offer["export_sam"]


def deliver(offer,case,start,plan):
    domestic=foreign=expanded=0
    for age,(us_order,foreign_order) in enumerate(zip(*plan,strict=True),1):
        year=start+age-1
        domestic,foreign=round(domestic*(1-case["churn"])),round(foreign*(1-case["churn"]))
        fleet=domestic+foreign
        physical=year>=case["robot_year"]
        gross_limit,hour_limit=offer["verified_starts_and_hours"] if physical else offer["manual_starts_and_hours"]
        each=offer["field_hours_after_robotics"] if physical else offer["field_hours"]
        operating_sites, field_fleet_limit=site_capacity(offer,age)
        recurring=offer["recurring_field_hours"]*fleet
        available=max(0,min(
            floor(gross_limit*case["yield_rate"]),floor((hour_limit-recurring)/each),field_fleet_limit-fleet
        ))
        us=min(available,us_order,offer["us_sam"]-domestic)
        outside=min(available-us,foreign_order,offer["export_sam"]-foreign)
        gross=ceil((us+outside)/case["yield_rate"])
        hours=recurring+(us+outside)*each
        new_slots=max(0,gross-offer["manual_starts_and_hours"][0]-expanded)
        expanded+=new_slots
        domestic+=us
        foreign+=outside
        assert gross<=gross_limit and hours<=hour_limit and domestic+foreign<=field_fleet_limit
        yield {
            "year":year,"qualified_robotic_work":physical,"requested_us":us_order,"requested_export":foreign_order,
            "accepted_us":us,"accepted_export":outside,"gross_qualified_factory_starts":gross,"factory_start_cap":gross_limit,
            "used_field_hours":hours,"field_hour_cap":hour_limit,"new_tooling_slots":new_slots,
            "qualified_source_hubs_if_dedicated":operating_sites,
            "energy_supported_max_active":field_fleet_limit,"actual_active_total":domestic+foreign
        }


def prelaunch(offer,case,start):
    sequence=list(range(START,start))
    weights=[1+3*i/max(1,len(sequence)-1) for i in range(len(sequence))]
    dollars=offer["initial_investment"]*case["cost_multiplier"]
    return [
        {"year":y,"pre_operating_cash":round(dollars*w/sum(weights)),"revenue":0}
        for y,w in zip(sequence,weights,strict=True)
    ]


def economics(offer,case,start,supply,initial):
    d=PARAM["discount_rate"]
    cumulative=-sum(r["pre_operating_cash"] for r in initial)
    npv=-sum(r["pre_operating_cash"]/(1+d)**(r["year"]-START) for r in initial)
    peak=-cumulative
    multiplier=case["cost_multiplier"]
    prior_wc=0
    recurring=simulate({**PARAM,"first_year":start},offer,case,
                       [r["accepted_us"] for r in supply],[r["accepted_export"] for r in supply])
    for out,factory in zip(recurring,supply,strict=True):
        us,foreign=factory["accepted_us"],factory["accepted_export"]
        sales=(us+foreign*offer["export_price_fraction"])*case["price_multiplier"]*offer["sale"]
        labor=offer["automated_labor"] if factory["qualified_robotic_work"] else offer["manual_labor"]
        manufacturing=(offer["materials"]+labor)*multiplier*factory["gross_qualified_factory_starts"]
        site=offer["site_cost"]*(us+foreign)*multiplier
        spares=offer["annual_warranty_cash"]*out["account_years"]*multiplier
        tools=offer["per_expanded_start_tooling"]*factory["new_tooling_slots"]*multiplier
        wc=sales*PARAM["working_capital_fraction_of_revenue"]
        cash=out["cash_flow_before_tax_debt"]+sales-manufacturing-site-spares-tools-(wc-prior_wc)
        prior_wc=wc
        cumulative+=cash
        npv+=cash/(1+d)**(factory["year"]-START)
        peak=max(peak,-cumulative)
        yield {
            **out,"hardware_cash_receipts":round(sales),"manufacturing_cash":round(manufacturing),
            "delivery_conformity_and_site_cash":round(site),"warranty_and_spare_cash":round(spares),"expansion_tooling_cash":round(tools),
            "net_cash_including_working_capital":round(cash),
            "cumulative_net_cash_since_2027":round(cumulative),"peak_financing_to_date":round(peak),
            "cumulative_npv_2027":round(npv)
        }


def finances():
    annual,development,capacity,summaries,tam=[],[],[],[],[]
    keys=("unit annual_us_tam us_sam export_sam sale annual_us_fee initial_investment materials manual_labor "
          "automated_labor site_cost support_source_type").split()
    for label,o in PARAM["offers"].items():
        tam.append({"offer":label,**{k:o[k] for k in keys},
                    "annual_us_first_year_list_tam":o["annual_us_tam"]*(o["sale"]+o["annual_us_fee"])})
        for name,case in PARAM["cases"].items():
            start=o["first_year_by_case"][name]
            age=REF-start+1
            target=o["high_paid_target"] if name=="series_high" else None
            before=prelaunch(o,case,start)
            supply=list(deliver(o,case,start,plan_account_sales(o,case,age,active_target=target)))
            cash=list(economics(o,case,start,supply,before))
            tags={"offer":label,"case":name}
            annual.extend({**tags,**row} for row in cash)
            development.extend({**tags,**row} for row in before)
            capacity.extend({**tags,**row} for row in supply)
            y=cash[age-1] if age>0 else dict.fromkeys(cash[0],0)
            pre=next((v["pre_operating_cash"] for v in before if v["year"]==REF),0)
            summary_cost=("variable_cash_cost fixed_cash_opex ongoing_cash_capex manufacturing_cash "
                          "delivery_conformity_and_site_cash warranty_and_spare_cash expansion_tooling_cash").split()
            summaries.append({
                **tags,"first_paid_year":start,"us_active_2036":y["us_active_end"],"international_active_2036":y["non_us_active_end"],
                "receipt_world_2036":y["revenue_us"]+y["revenue_non_us"]+y["hardware_cash_receipts"],
                "cash_cost_2036_before_working_capital":sum(y[k] for k in summary_cost)+pre,
                "net_world_cash_2036":y["net_cash_including_working_capital"]-pre,"peak_total_financing":cash[-1]["peak_financing_to_date"],
                "npv_in_2027_at_end_of_ten_operating_years":cash[-1]["cumulative_npv_2027"],
                "series_high_us_supplier_target":target or "", "shortfall":max(0,target-y["us_active_end"]) if target else ""
            })
    return {"annual_paid_cash":annual,"preapproval_development_cash":development,"qualified_source_and_production_capacity":capacity,
            "offer_summary":summaries,"market_terms":tam}


def supply_gaps(reach,summary):
    scopes=(
        ("liquid_fuel_series_turbogenerator_aircraft","strict_quiet_electric_turbogenerator",.88),
        ("cryogenic_hydrogen_fuel_cell_aircraft","strict_quiet_electric_fuel_cell",.84),
        ("battery_only_large_derivative","strict_quiet_battery",.77)
    )
    for current in reach:
        case=current["case"]
        if case.startswith("conditional"):
            continue
        paid={row["offer"]:row["us_active_2036"] for row in summary if row["case"]==case}
        for offer,scope,qualification in scopes:
            target=current[scope]
            supplied=floor(paid[offer]*qualification)
            assert supplied<=target
            yield {"case":case,"source":scope,"in_scope_target_us":target,"lead_qualified_us":supplied,
                   "remaining_us_national_capacity_gap":target-supplied}


def linked_e110_adoption():
    source = HERE.parent / "E-110-cockpit-free-business-aircraft" / "projections" / "series_high_fleet_backcast.csv"
    with source.open() as file:
        available = {int(row["year"]): int(row["us_strict_active_series_high"]) for row in csv.DictReader(file)}
    for row in adoption.fleet_backcast():
        n = row["same_e110_active_qualifying_tails"]
        e110 = available[row["year"]]
        e111 = row["high_active_qualified_quiet_electric_tails"]
        assert n <= min(e110,e111)
        yield {"year":row["year"],"e110_qualified_ceiling":e110,"e111_qualified_ceiling":e111,
               "same_airframe_and_legs_target":n}


def main():
    demand=list(adoption.demand())
    f=finances()
    outputs={
        "approved_forecast":list(adoption.forecast()),"us_full_and_conditional_adoption":demand,
        "series_high_backcast":list(adoption.fleet_backcast()),"linked_e110_qualification_ceiling":list(linked_e110_adoption()),
        "source_and_architecture":list(mission.power_architecture_table()),"loaded_mission_and_reserves":list(mission.mission_table()),
        "battery_only_range":list(mission.battery_range()),"airport_recharge_and_pack_use":list(mission.airport_turn()),
        "fuel_delivery_sensitivity":list(mission.fuel_prices()), "operator_block_hour_economics":list(mission.block_hour_economics()),"lead_provider_and_scope_gap":list(supply_gaps(demand,f["offer_summary"])),
        "funded_independent_airport_capacity":list(adoption.funded_airports()),
        "source_program_development_cost":list(adoption.program_budget()),**f
    }
    for branch, records in acceptance.examples().items():
        outputs[f"synthetic_{branch}_examples"]=[{"case":key,**row} for key,row in records.items()]
    for name, rows in outputs.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__=="__main__":
    main()
