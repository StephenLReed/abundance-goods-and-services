#!/usr/bin/env python3
"""Score scoped mobile clinical modalities, transfer alternatives and launch finance."""

import json
from math import ceil
from pathlib import Path
import sys

from evidence_model import docks, transfers

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales,simulate,write_rows


def world_matrix(dock, transfer):
    scenarios = (
        ("base","campus_imaging","campus_sterile",None,None),
        ("no_matched_network","early_roof_imaging","immobile_suite",None,None),
        ("central","ground_imaging","ground_sterile","central_scheduled","urgent_air"),
        ("depicted_high","roof_imaging","roof_sterile","depicted_scheduled","urgent_air"),
        ("both_without_overlapping_market","other_markets_imaging","other_markets_sterile","depicted_scheduled",None),
        ("flight_only","early_roof_imaging","ground_sterile","depicted_scheduled",None),
        ("roof_only","roof_imaging","roof_sterile","central_scheduled",None),
        ("urgent_only","ground_imaging","ground_sterile",None,"urgent_exceptionally_prepositioned"),
        ("faster_scheduled","roof_imaging","roof_sterile","fast_subcase",None),
        ("pilotless_authorized","roof_imaging","roof_sterile","pilotless_subcase",None),
        ("pilotless_without_authority","ground_imaging","ground_sterile","pilotless_unapproved",None),
        ("weather_tail","ground_imaging","ground_sterile","mostly_bad_weather",None),
        ("failed_handoff","ground_imaging","ground_sterile","no_receiving_handoff",None),
        ("volume_one_operating_parent","ground_imaging","ground_sterile","single_parent",None),
        ("thin_air_market","ground_imaging","ground_sterile","thin_market",None),
        ("outside_distance","ground_imaging","ground_sterile","wrong_distance",None),
        ("medic_only","ground_imaging","ground_sterile","medic_only",None),
        ("wrong_acuity","ground_imaging","ground_sterile","incompatible_acuity",None),
        ("unprotected_passage","no_patient_passage","roof_sterile",None,None),
        ("unlicensed_sterile","roof_imaging","unlicensed_sterile",None,None),
        ("missing_sterile_followup","roof_imaging","missed_sterile_followup",None,None),
        ("infection_margin_not_met","roof_imaging","infections_above_limit",None,None),
        ("shared_entity_at_dock","roof_imaging","same_controlled_operators",None,None),
        ("thin_dock_market","roof_imaging","tiny_second_market",None,None),
        ("immobile","roof_imaging","immobile_suite",None,None),
        ("single_major_procedure","roof_imaging","single_major_procedure",None,None),
        ("major_scope_high","roof_imaging","rare_major_pass","depicted_scheduled",None),
    )
    for name,imaging,sterile,scheduled,urgent in scenarios:
        img,care = dock[imaging],dock[sterile]
        plane=transfer.get(scheduled,{})
        response=transfer.get(urgent,{})
        both=[img["residential_roof"],care["residential_roof"]]
        roof="below" if "below" in both else "unresolved" if "unresolved" in both else "passes"
        air=plane.get("service")=="scheduled" and plane.get("full_gate",False)
        emergency=response.get("service")=="urgent" and response.get("full_gate",False)
        markets=set(img["qualified_markets"].split("|")) & set(care["qualified_markets"].split("|"))
        common=markets & set(plane.get("eligible_markets","").split("|")) - {""} if roof=="passes" and air else set()
        success=roof=="passes" or air
        comparison=(name!="no_matched_network" and dock["campus_imaging"]["campus_or_fixed"]
                    and dock["campus_sterile"]["campus_or_fixed"] and transfer["base_conventional"]["full_gate"])
        status="qualifying_new_route" if success else "unresolved_roof_with_incumbent" if roof=="unresolved" and comparison else "incumbent" if comparison else "remaining"
        yield {"world":name,"imaging_fixture":imaging,"sterile_fixture":sterile,"scheduled_fixture":scheduled or "",
               "urgent_fixture":urgent or "","residential_imaging_at_any_level":img["residential_any_level"],
               "residential_sterile_at_any_level":care["residential_any_level"],"both_modalities_roof":roof,
               "scheduled_air_gate":air,"urgent_air_gate":emergency,"either_strict_branch":success,
               "both_strict_branches":roof=="passes" and air,"overlapping_qualified_markets":"|".join(sorted(common)),
               "both_with_overlap":bool(common),"major_surgery_sensitivity":roof=="passes" and care["qualifying_major_surgery"],
               "median_20_sensitivity":air and plane["median_20_sensitivity"],"pilotless_sensitivity":air and plane["pilotless_sensitivity"],
               "incumbent_matched_clinical_access":comparison,"highest_demonstrated":status}


def count_growth(settings, plan, year):
    return settings["annual_growth"][year-settings["first_year"]] if year>=plan["start"] else 0


def build_row(name, year, phase, activity, state):
    returned={**activity,**state}
    return {"case":name, "year":year, "operating_year":max(0,phase+1), **returned}


def cash_dock(settings,name,plan,qualified_cases):
    start=plan["start"]
    fleet=[0,0]
    retire=[[],[]]
    wc,accum,npv,peak=0,0,0,0
    initial=[qualified_cases[plan[m]]["completed"] for m in ("imaging","sterile")]
    for year in range(settings["first_year"],start+settings["years"]):
        age=year-start
        ramp=count_growth(settings,plan,year)
        original=sum(initial)
        domestic_limit=min(plan["us_tam"],round(plan["us_sam"]*1.10**max(0,year-2036)))
        domestic_total=min(domestic_limit,round(original*ramp*plan.get("demand",1)))
        dom=[round(domestic_total*initial[0]/original)]
        dom.append(domestic_total-dom[0])
        export_total=min(plan["export_sam"],round(domestic_total*.15)) if year>=2040 else 0
        export=[round(export_total*initial[0]/original)]
        export.append(export_total-export[0])
        total=[a+b for a,b in zip(dom,export,strict=True)]
        robots=year>=plan.get("record_year",2045)
        new_assets=0
        active_units=0
        for i,needed in enumerate(total):
            retired=retire[i][-settings["rotation_life"]] if len(retire[i])>=settings["rotation_life"] else 0
            open_units=fleet[i]-retired
            added=max(0,ceil(needed/plan["capacity"][i])-open_units)
            retire[i].append(added)
            fleet[i]=open_units+added
            new_assets+=added*plan["assets"][i]
            active_units+=fleet[i]
        sites=plan["dock_sites"] if age>=0 else 0
        financing_site=sites*plan["site_capital"] if age==0 else 0
        operating_staff=sum(fleet[i]*plan["fixed_per_unit"][i] for i in range(2))
        site_ready=sites*plan["site_annual"]
        patient_variable=sum(total[i]*(plan["variable"][i]-(65 if robots else 0)) for i in range(2))
        paid_procedures=sum(plan["patient_price"][i]*(dom[i]+export[i]*settings["foreign_price_factor"]) for i in range(2))
        availability=plan["subsidy"]*plan.get("support_factor",1)*min(1.15, .54+.46*ramp) if age>=0 else 0
        sales=round(paid_procedures+availability)
        setup=plan["setup"] if year==start else 0
        cash_cost=round(operating_staff+site_ready+patient_variable)
        nwc=round(sales*settings["wc"])
        cash=sales-cash_cost-new_assets-financing_site-setup-(nwc-wc)
        wc=nwc
        accum+=cash
        npv+=cash/(1+settings["discount"])**(year-settings["first_year"]+1)
        peak=max(peak,-accum)
        activity={"domestic_imaging":dom[0],"domestic_sterile":dom[1],"export_cases":sum(export),"assets_in_operation":active_units,
                  "imaging_units":fleet[0],"sterile_units":fleet[1],"ready_docks":sites,"qualified_ancillary_automation":robots}
        money={"patient_procedure_revenue":round(paid_procedures),"availability_funding":round(availability),"cash_revenue":sales,
               "clinical_and_field_operations":cash_cost,"new_asset_capital":new_assets,"site_capital":financing_site,"commissioning":setup,
               "working_capital":wc,"annual_cash":cash,"discounted_cash":round(npv),"total_cash":accum,"peak_need":peak}
        yield build_row(name,year,age,activity,money)


def cash_transfer(settings,name,plan,snapshot):
    start=plan["start"]
    fleet=0
    units_purchased=[]
    wc,accum,npv,peak=0,0,0,0
    for year in range(settings["first_year"],start+settings["years"]):
        age=year-start
        ramp=count_growth(settings,plan,year)
        adopted=ramp*plan.get("demand",1)
        domestic_limit=min(plan["us_tam"],round(plan["us_sam"]*1.10**max(0,year-2036)))
        volume_factor=min(adopted,domestic_limit/snapshot["mode_qualifying_completed"])
        completed=round(snapshot["mode_qualifying_completed"]*volume_factor)
        export=min(plan["export_sam"],round(completed*.17)) if year>=2040 and plan["scope"]!="base_conventional" else 0
        attempts=round(snapshot["distance_eligible_intended_starts"]*volume_factor)
        fallback=round(snapshot["actual_ground_fallback"]*volume_factor)
        n=completed+export
        within_service=age>=0
        desired=ceil(n/plan["capacity"]) if n else 0
        retired=units_purchased[-settings["rotation_life"]] if len(units_purchased)>=settings["rotation_life"] else 0
        existing=fleet-retired
        new=max(0,desired-existing)
        units_purchased.append(new)
        fleet=existing+new
        sites=plan["sites"] if within_service else 0
        aircraft_capital=plan["asset"]*new
        infrastructure=sites*plan["site_capital"] if age==0 else 0
        qualified_robots=year>=plan["record_year"]
        actual_staff=fleet*plan["qualified_crew_fleet"]
        physical_ops=round(n*(plan["per_trip"]-(25 if qualified_robots else 0))
                      +fallback*plan["fallback"]+max(0,attempts-completed-fallback)*112)
        pad=sites*plan["site_annual"]
        fares=round((completed+export*settings["foreign_price_factor"])*plan["individual"]*plan.get("price",1))
        access_funding=round(plan["access_payment"]*plan.get("support_factor",1)*min(1.20,.39+.61*ramp)) if within_service else 0
        revenue=fares+access_funding
        setup=plan["setup"] if age==0 else 0
        nwc=round(revenue*settings["wc"])
        operations=actual_staff+physical_ops+pad
        cash=revenue-operations-aircraft_capital-infrastructure-setup-(nwc-wc)
        wc=nwc
        accum+=cash
        npv+=cash/(1+settings["discount"])**(year-settings["first_year"]+1)
        peak=max(peak,-accum)
        activity={"us_completed_fare_trips":completed,"us_eligible_attempts":attempts,"us_activated_fallbacks":fallback,
                  "export_completed":export,"operating_aircraft_or_vehicles":fleet,"new_aircraft_or_vehicles":new,
                  "retired":retired,"commissioned_sites":sites,"qualified_ancillary_automation":qualified_robots}
        money={"fare_revenue":fares,"readiness_funding":access_funding,"cash_revenue":revenue,"ongoing_operations":operations,
               "crew_budget":actual_staff,"trip_and_fallback_cost":physical_ops,"receiving_and_origin_cost":pad,
               "fleet_capital":aircraft_capital,"site_capital":infrastructure,"commissioning":setup,
               "working_capital":wc,"annual_cash":cash,"discounted_cash":round(npv),"total_cash":accum,"peak_need":peak}
        yield build_row(name,year,age,activity,money)


def vendor_cash(settings):
    term, offer = settings["term"], settings["offer"]
    index=2036-term["first_year"]+1
    out,summary=[],[]
    for name,case in settings["cases"].items():
        a,b=plan_account_sales(offer,case,index,robotics_delay=name=="robotics_delay")
        rows=list(simulate(term,offer,case,a,b))
        out.extend({"case":name, **line} for line in rows)
        summary.append({"case":name, **rows[index-1],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                        "ten_year_peak_cash":rows[-1]["peak_cash_deficit"]})
    return out,summary


def snapshot(rows):
    row=next(r for r in rows if r["year"]==2036)
    return {**row,"ten_year_final_year":rows[-1]["year"],"ten_year_npv":rows[-1]["discounted_cash"],"ten_year_peak_cash":rows[-1]["peak_need"]}


def main():
    config=json.loads((HERE/"assumptions.json").read_text())
    clinical,modal_receipts=docks(config)
    transport,trip_sample,frequencies,groups=transfers(config)
    c={r["case"]:r for r in clinical}
    t={r["case"]:r for r in transport}
    worlds=list(world_matrix(c,t))
    cash_plans=config["money"]
    modalities=[]; modality_summary=[]; travel=[]; travel_summary=[]
    dock = cash_plans["dock"]
    roof=dock["roof_high"]
    for name,plan in {**dock,"roof_staffed":{**roof,"record_year":2046},
                      "roof_low_utilization":{**roof,"demand":.64,"support_factor":.69},
                      "roof_shared_clinical_network":{**roof,"subsidy":9800000,"site_capital":810000,"site_annual":190000},
                      "campus_contracted":{**dock["campus"],"subsidy":3450000}}.items():
        rows=list(cash_dock(cash_plans,name,plan,c))
        modalities.extend(rows)
        modality_summary.append(snapshot(rows))
    aircraft=cash_plans["transport"]
    high=aircraft["depicted_air"]
    for name,plan in {**aircraft, "high_extra_fallback":{**high,"scope":"mostly_bad_weather"},
                      "high_payer_stress":{**high,"demand":.71,"price":.84,"support_factor":.73},
                      "high_staffed":{**high,"record_year":2046},
                      "ground_shared":{**aircraft["ground"],"access_payment":1850000,"site_capital":225000},
                      "high_shared_readiness":{**high,"access_payment":9310000,"site_capital":1310000,"individual":2470}}.items():
        rows=list(cash_transfer(cash_plans,name,plan,t[plan["scope"]]))
        travel.extend(rows)
        travel_summary.append(snapshot(rows))
    service,service_sum=vendor_cash(cash_plans["vendor"])
    for name,rows in {"dock_gates":clinical,"dock_receipts":modal_receipts,"transfer_gates":transport,"transfer_samples":trip_sample,
                      "transfer_clock_buckets":frequencies,"transfer_groups":groups,"worlds":worlds,"dock_annual":modalities,"dock_summary":modality_summary,
                      "transfer_annual":travel,"transfer_summary":travel_summary,"service_annual":service,"service_summary":service_sum}.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for row in worlds:
        print(row["world"],row["both_modalities_roof"],row["scheduled_air_gate"],row["urgent_air_gate"],row["both_with_overlap"])


if __name__=="__main__":
    main()
