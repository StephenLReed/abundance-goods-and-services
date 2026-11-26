"""E-035 field gates, national visibility, hardware and service deployment economics."""

import json
from math import ceil, log, prod
from pathlib import Path
from statistics import NormalDist
import sys

from benchmark import replay
from reach import replay as national_replay

HERE=Path(__file__).resolve().parent
OUT=HERE/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

DATA=json.loads((HERE/"assumptions.json").read_text())
TARGET=DATA["appraisal_year"]
START=DATA["first_cash_year"]


def national():
    homes=DATA["national_households"]
    for case,params in DATA["national"].items():
        stock=prod(params[:4])
        strict,offline,literal=params[4:]
        yield {"case":case,"national_original_homes":homes,"independently_eligible_compatibility":params[0],
               "maintained_two_room_install_given_eligible":params[1],
               "four_measured_functions_recurrent_and_scoped_given_install":params[2],
               "independent_no_image_capture_given_contextual_pair":params[3],
               "verified_same_home_share":round(stock,9),"same_home_paired_count":round(stock*homes),
               "strict_given_primary":strict,"strict_adopting_homes":round(stock*strict*homes),
               "external_isolation_given_primary":offline,"offline_verified_homes":round(stock*offline*homes),
               "literal_absence_given_primary":literal,"literal_no_imaging_hardware_homes":round(stock*literal*homes),
               "strict_and_offline_join_lower":round(stock*max(0,strict+offline-1)*homes),
               "strict_and_offline_join_upper":round(stock*min(strict,offline)*homes)}


def backcast():
    target=next(r["same_home_paired_count"] for r in national() if r["case"]=="high")
    prior=0
    for year,progress in ((2030,.023),(2032,.13),(2034,.48),(2036,1.)):
        supported=round(target*progress)
        retained=round(prior*.94**2)
        n=ceil((supported-retained)/1.94)
        yield {"year":year,"independently_qualified_active_households":supported,"prior_households_that_survive":retained,
               "minimum_average_new_homes_each_year":n,"minimum_two_room_commissioning_endpoints_each_year":2*n,
               "annual_ordinary_attrition_assumption":.06}
        prior=supported


def forecast():
    for k,c,a,b in (
        ("ordinary_field_same_home_camera_free",75.41,40.22,91.98),("strict_sensor_channels",48.26,18.10,78.18),
        ("same_scope_six_hour_outage",46.,None,None),("national_at_least_one_tenth",39.21,10.06,69.90),
        ("ordered_simple_fixtures",17.95,6.42,37.06),("ordered_imaging_when_both_absent",5.16,1.44,11.36),
        ("primary_share_of_ordered_union",76.54,45.38,92.12),
    ):
        yield {"event":k,"central_percent":c,"low_percent":a,"high_percent":b}


def tech_sizing():
    for p_false in (.001,.003,.01,.025):
        yield {"per_day_unwanted_action_chance":p_false,"one_or_more_in_30_independent_days":round(1-(1-p_false)**30,9),
               "one_or_more_in_90_independent_days":round(1-(1-p_false)**90,9),
               "minimum_independent_zero_events_for_95pct_upper":ceil(log(.05)/log(1-p_false))}

def sample_size():
    z=NormalDist().inv_cdf(.95)
    for result in (.11,.12,.13,.15):
        for effect in (1,1.8,2.6):
            yield {"observed_prevalence":result,"floor":.10,"assumed_design_effect":effect,
                   "usable_original_household_minimum_before_nonresponse":ceil(z*z*effect*result*(1-result)/(result-.10)**2)}


def audit_budget():
    for program,item,n,unit_cost in (
        ("field","independent scope selection and temporal registration",1,56000),
        ("field","original paid or procured household participation support",26,1525),
        ("field","two vendor deployment agreements and evidence custody",2,27500),
        ("field","cross-room hardware inventories and restoration inspections",65,630),
        ("field","independent readback witness and scope challenges",2900,65),
        ("field","nonimaging reconstruction fixture audit and blind panel",1,65000),
        ("field","isolations, access and water hardware stop verification",28,1450),
        ("national","occupied address invitations and retained probability frame",21000,71),
        ("national","privacy safe local room, control and closure audits",7600,225),
        ("national","nonresponse, accessibility and paper receipts",3600,136),
        ("national","statistical replication and release through September 2038",1,920000),
    ):
        yield {"phase":program,"billable_work":item,"unit_count":n,"real_unit_cash_2026":unit_cost,"cost":n*unit_cost}


def qualification_sales(label, offer, kind, case, term, launch, target):
    plan=offer["central_us_new"].copy()
    size=term["operating_years"]
    while len(plan)<size:
        plan.append(round(plan[-1]*1.04))
    plan=[n if START+i>=launch else 0 for i,n in enumerate(plan[:size])]
    retail=label in {"strict_paired_retrofit","coarse_zone_bundle","local_outage_pair"}
    demand_case={**case}
    if retail and kind=="base":
        demand_case["new_account_multiplier"]*=0.65
    requests=plan_account_sales({**offer,"central_us_new":plan},demand_case,TARGET-START+1,active_target=target)
    accepted=[[],[]]
    active=[0,0]
    caps=[]
    for i,desired in enumerate(zip(*requests)):
        year=START+i
        open_now=year>=launch
        robotics=year>=case["verified_physical_automation"] and open_now
        new_cap=(offer["technician_and_qualified_robotic_cap"] if robotics else offer["human_independent_commissioning_cap"]) if open_now else 0
        left=new_cap
        for g,n in enumerate(desired):
            market=offer["export_sam"] if g else offer["us_sam"]
            if g and year<launch+offer["export_open_year"]-1:
                n=0
            if kind=="robotics_delay" and not robotics:
                n*=1-offer["new_in_scope_if_robotics_delayed_fraction"]
            stayed=round(active[g]*(1-case["churn"]))
            slots=min(left,market-stayed,round(n))
            active[g]=stayed+slots
            left-=slots
            accepted[g].append(slots)
        caps.append({"offer":label,"scenario":kind,"year":year,"released_after_full_scope_gate":open_now,
                     "physical_installation_qualification":robotics,"global_new_install_capacity":new_cap,
                     "us_requested_new":desired[0],"foreign_requested_new":desired[1],
                     "us_granted_install":accepted[0][-1],"foreign_granted_install":accepted[1][-1]})
    return accepted,caps


def cash(label, offer, kind, case, term, launch, sales, caps):
    cost_multiplier=case["cost_multiplier"]
    init=offer["initial_investment"]*cost_multiplier
    cumulative=npv=-init
    peak=init
    working_hardware_prior=0
    unit_price=offer["hardware_and_install_revenue_us_per_new"]*case["price_multiplier"]
    bom=sum(offer["equipment_bill_of_materials"].values())
    for j,(row,c) in enumerate(zip(simulate(term,offer,case,*sales),caps),1):
        units=row["new_us_accounts"]+row["new_non_us_accounts"]
        home_hardware=round(row["new_us_accounts"]*unit_price)
        export_hardware=round(row["new_non_us_accounts"]*unit_price*offer["export_price_fraction"])
        physical_cash=round(offer["manual_install_labour"]*units*cost_multiplier)
        robotics_credit=round(physical_cash*offer["installation_cost_share_saved_under_qualified_robotics"]) if c["physical_installation_qualification"] else 0
        material=round(bom*units*cost_multiplier)
        hw_working=round((home_hardware+export_hardware)*term["working_capital_fraction_of_revenue"])
        pre_open_reduction=round(row["fixed_cash_opex"]*(1-term["pre_release_fixed_share"])) if not c["released_after_full_scope_gate"] else 0
        hardware_cash=home_hardware+export_hardware-material-physical_cash+robotics_credit-(hw_working-working_hardware_prior)
        net=row["cash_flow_before_tax_debt"]+hardware_cash+pre_open_reduction
        cumulative+=net
        npv+=net/(1+term["discount_rate"])**j
        peak=max(peak,-cumulative)
        working_hardware_prior=hw_working
        yield {"offer":label,"case":kind,**row,
               "qualified_operating_year":row["calendar_year"]-launch+1 if c["released_after_full_scope_gate"] else "",
               "new_install_equipment_and_labour_cash_receipts_us":home_hardware,
               "new_install_equipment_and_labour_cash_receipts_non_us":export_hardware,
               "materials_cash_cost_all_regions":material,"remaining_installation_cash_labour":physical_cash-robotics_credit,
               "installation_cash_saved_only_after_proven_automation":robotics_credit,
               "fixed_cash_opex":row["fixed_cash_opex"]-pre_open_reduction,
               "ending_working_capital":row["ending_working_capital"]+hw_working,
               "cash_flow_before_tax_debt":net,"cumulative_cash_including_year_zero":round(cumulative),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def finance():
    annual,capacity,summary,markets,materials=[],[],[],[],[]
    coverage={row["case"]:row for row in national()}
    for name,offer in DATA["offers"].items():
        material_total=sum(offer["equipment_bill_of_materials"].values())
        for item,value in offer["equipment_bill_of_materials"].items():
            materials.append({"offer":name,"component_or_assigned_material_group":item,"cost_per_new_unit":value})
        markets.append({"offer":name,"paid_unit":offer["unit"],"us_tam":offer["us_tam"],"us_sam":offer["us_sam"],
                        "non_us_launchable_sam":offer["export_sam"],
                        "recurring_fee":offer["annual_us_fee"],"direct_annual_cost":offer["annual_account_cost"],
                        "new_install_kit_and_labour_price":offer["hardware_and_install_revenue_us_per_new"],
                        "projected_component_cost_per_new":material_total,"manual_labour_per_new":offer["manual_install_labour"],
                        "variable_qualification_sales_cost_per_new":offer["acquisition_and_onboarding_cost"]})
        for kind,case in DATA["cases"].items():
            launch=offer["launch"][kind]
            target=offer["high_backcast_seller_target"] if kind=="high" else None
            term={**DATA["term"],"operating_years":launch-START+10,"first_year":START}
            sales,caps=qualification_sales(name,offer,kind,case,term,launch,target)
            history=list(cash(name,offer,kind,case,term,launch,sales,caps))
            annual.extend(history)
            capacity.extend(caps)
            r=history[TARGET-START]
            terminal=history[-1]
            comparison={"strict_paired_retrofit":"strict_adopting_homes",
                        "coarse_zone_bundle":"same_home_paired_count","local_outage_pair":"offline_verified_homes"}.get(name)
            cap=coverage.get(kind,coverage["central"])[comparison] if comparison else ""
            summary.append({"offer":name,"case":kind,"launch_year":launch,"us_active_2036":r["us_active_end"],
                            "export_active_2036":r["non_us_active_end"],
                            "us_new_equipment_and_service_installs_2036":r["new_us_accounts"],
                            "global_2036_equipment_and_labour_receipts":r["new_install_equipment_and_labour_cash_receipts_us"]+r["new_install_equipment_and_labour_cash_receipts_non_us"],
                            "global_2036_recurring_service_receipts":r["revenue_us"]+r["revenue_non_us"],
                            "global_2036_cash_cost_before_working_capital":sum(r[k] for k in ("fixed_cash_opex","variable_cash_cost","ongoing_cash_capex","materials_cash_cost_all_regions","remaining_installation_cash_labour")),
                            "global_2036_net_cash":r["cash_flow_before_tax_debt"],
                            "prep_cash":round(offer["initial_investment"]*case["cost_multiplier"]),
                            "peak_cash_need":terminal["peak_cash_deficit"],"ten_operating_year_npv":terminal["npv_including_year_zero"],
                            "reference_qualified_national_market_2036":cap,
                            "high_seller_target":target,"high_target_shortfall":max(0,target-r["us_active_end"]) if target else ""})
    return {"annual":annual,"capacity":capacity,"sales_and_cash_summary":summary,"markets":markets,"equipment_components":materials}


def funded_access():
    p=DATA["funded_access"]
    output=[]
    summary=[]
    for label,flags in p["case"].items():
        launch,multiplier,churn,conversion,cost,state_share=flags
        active=original=0
        term=launch-START+10
        forecast=p["annual_first_invites"].copy()
        while len(forecast)<term:
            forecast.append(round(forecast[-1]*1.022))
        total=pv=p["setup"]*cost
        series=[]
        for i,n in enumerate(forecast[:term]):
            year=START+i
            open_=year>=launch
            robotics=year>=DATA["cases"][label]["verified_physical_automation"] and open_
            new=min(p["qualified_limit"] if robotics else p["manual_limit"],p["eligible_households"]-original,round(n*multiplier)) if open_ else 0
            original+=new
            start=active
            given=round(new*conversion)
            active=round(start*(1-churn))+given
            cost_new=p["cost_per_first_service_kit_and_labour"]*(.86 if robotics else 1.)
            fixed=p["fixed_annual_prepared"]*(1.043**max(0,year-launch))*(1 if open_ else .26)
            annual=cost*(fixed+new*p["onboarding_and_eligibility_per_original_offer"]+given*cost_new+(active+start)/2*p["annual_service_per_active_home"])
            total+=annual
            pv+=annual/(1+DATA["term"]["discount_rate"])**(i+1)
            authorization=round(1.12*annual)
            cofund=round(state_share*authorization)
            series.append({"case":label,"year":year,"operating_year":year-launch+1 if open_ else "",
                           "new_eligible_households_offered":new,"all_distinct_first_offers":original,
                           "new_verified_supported_pairs":given,"eligible_active_households":active,
                           "cash_outlays":round(annual),"appropriation_including_12pct_reserve":authorization,
                           "regional_or_local_funding":cofund,"state_federal_or_partner_transfer_needed":authorization-cofund,
                           "qualified_physical_automation":robotics,"cumulative_cash_with_preparation":round(total),
                           "present_cost":round(pv)})
        output.extend(series)
        summary.append({**series[TARGET-START],"ten_year_outlay_with_prep":series[-1]["cumulative_cash_with_preparation"],
                        "ten_year_present_cost":series[-1]["present_cost"]})
    return {"funded_annual":output,"funded_summary":summary}


def main():
    data={**replay(),**national_replay(),**finance(),**funded_access(),"national_planning":list(national()),
          "depicted_backcast":list(backcast()),"source_forecast":list(forecast()),"nuisance_sizing":list(tech_sizing()),
          "survey_size":list(sample_size()),"audit_budget":list(audit_budget())}
    for label,records in data.items():
        write_rows(OUT/(label+".csv"),records)


if __name__=="__main__":
    main()
