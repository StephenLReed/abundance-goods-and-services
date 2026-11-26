"""E-047 scenario, continuity, operating economics and independent oversight replay."""

import csv
import json
import sys
from math import ceil, exp, log, prod
from pathlib import Path
from statistics import mean

from continuity import matched_protections, restoration
from incident import fixtures

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=json.loads((HERE/"assumptions.json").read_text())
START,TARGET=P["start"],P["target"]


def forecasts():
    for label,a,b,c in (
        ("eligible_major_infrastructure_outage",74,93,98.9),
        ("first_outage_with_prior_exposure_all_domains",22.2,55.8,79.12),
        ("strict_actual_selected_incident",1.665,13.113,37.9776),
        ("strict_given_first_exposed_outage",7.5,23.5,48.0),
        ("alert_inclusive",7.8255,29.33406,60.60592),
        ("exact_e091_national_qualification",.304974,1.109415,3.538849),
        ("exposed_e091_strict_joint",.004880,.083206,.672381),
        ("ordered_independent_essential_continuity",15.81195,37.56456,38.673856),
        ("ordered_main_share",9.526834,25.875358,49.54583),
    ):
        yield {"event":label,"source_slow_percent":a,"source_central_percent":b,"source_rapid_percent":c}


def dependence():
    base=(.70,.60,.10)
    for common, severe in ((0,base),(.07,(.95,.90,.40)),(.15,(.95,.90,.40)),(.22,(.95,.90,.40))):
        ordinary=tuple((a-common*b)/(1-common) for a,b in zip(base,severe))
        joint=common*prod(severe)+(1-common)*prod(ordinary)
        yield {"fixed_location_pr":base[0],"fixed_access_pr":base[1],"fixed_treatment_pr":base[2],
               "severe_state_share":common,"ordinary_location":round(ordinary[0],7),"ordinary_access":round(ordinary[1],7),
               "ordinary_treatment":round(ordinary[2],7),"same_footprint_joint":round(joint,8),
               "dependence_free_lower":max(0,sum(base)-2),"dependence_free_upper":min(base)}


def trend():
    with (HERE/"eia_series.csv").open() as f:
        rows=list(csv.DictReader(f))
    year=[int(r["year"])-2015 for r in rows]

    def fit(x,y):
        x_m,y_m=mean(x),mean(y)
        b=sum((a-x_m)*(z-y_m) for a,z in zip(x,y))/sum((a-x_m)**2 for a in x)
        return y_m-b*x_m,b

    for field in ("ieee_total_min","ieee_excluding_major_event_days_min"):
        y=[log(float(r[field])) for r in rows]
        a,b=fit(year[:8],y[:8])
        _,b_all=fit(year,y)
        expected=[exp(a+b*x) for x in year[8:]]
        observed=[float(r[field]) for r in rows[8:]]
        pivot=float(rows[7][field])
        yield {"proxy":field,"training_2015_to_2022_exponential_growth":round(exp(b)-1,8),
               "doubling_years":round(log(2)/b,5),"full_series_growth":round(exp(b_all)-1,8),
               "fixed_holdout_mean_absolute_error":round(mean(abs(a-b) for a,b in zip(expected,observed)),5),
               "holdout_persistence_error":round(mean(abs(a-pivot) for a in observed),5)}


def programs():
    annual,summary=[],[]
    for name,o in P["programs"].items():
        for case,c in P["public_cases"].items():
            cumulative=npv=-o["initial"]
            peak=o["initial"]
            for i in range(1,P["years"]+1):
                year=o["first_year"]+i-1
                r=round(c["target_regions"]*o["coverage_fraction"]*min(1.20,(i/(1+TARGET-o["first_year"]))**1.33))
                screens=ceil(r*o["screen_per_region"]*c["case_load_factor"])
                full=ceil(screens*o["depth_review_fraction"])
                staff_base=o["core_staff"]*o["core_staff_cost"]+o["fixed_operating"]
                equipment=o["equipment_cost"]*(1-o["qualified_equipment_savings"] if year>=c["lab_ready"] else 1)
                surge=o["surge_independent_review_pool"] if c["surge_in_2036"] and year==TARGET else 0
                screen_and_review=screens*o["screen_cost"]+full*o["depth_review_cost"]
                full_need=round(staff_base+equipment+surge+screen_and_review+r*o["each_region_reporting"])
                money=round(full_need*c["committed_funding_fraction"])
                # Protect locked case review and assess funding for coverage separately.
                left_for_registrations=max(0,money-staff_base-equipment-surge-screen_and_review)
                funded=min(r,int(left_for_registrations/o["each_region_reporting"])) if money<full_need else r
                spent=round(staff_base+equipment+surge+screen_and_review+funded*o["each_region_reporting"])
                cumulative+=money-spent
                npv+=(money-spent)/(1+P["discount_rate"])**i
                peak=max(peak,-cumulative)
                amount=[round(f*money) for f in o["funding_mix"]]
                row={"program":name,"case":case,"year":year,"qualified_operating_year":i,
                     "u_s_maximum_prespecified_regions":P["u_s_registered_region_opportunity_frame"],"planned_region_service_slots":r,
                     "funded_full_region_slots":funded,"screen_capacity_for_original_incident_candidates":screens,"independent_full_review_capacity":full,
                     "staff_and_fixed_oversight_cost":staff_base,"local_lab_and_evidence_equipment":round(equipment),
                     "extra_independent_surge_reserve":surge,"planned_operating_cost":full_need,"actual_operating_cost":spent,
                     "government_funding":amount[0],"utility_or_municipal_funding":amount[1],"philanthropic_funding":amount[2],
                     "total_committed_funding":money,"scope_funding_gap":max(0,full_need-money),
                     "cumulative_cash_including_preparation":round(cumulative),"cumulative_npv_including_preparation":round(npv),"peak_combined_funding_need_beyond_current_commitments":round(peak)}
                annual.append(row)
                if year==TARGET:
                    at=row
            summary.append({**at,"start_capital":o["initial"],"total_ten_year_cost_including_initial":
                            o["initial"]+sum(r["actual_operating_cost"] for r in annual[-P["years"]:]),
                            "ten_year_funding_deficit_at_peak":row["peak_combined_funding_need_beyond_current_commitments"]})
    return {"funded_public_operating_years":annual,"funded_program_2036":summary}


def admit(o,c,launch,requested,case):
    active=[0,0]
    actual=[[],[]]
    capacity=[]
    staff_hours=o.get("required_qualified_human_hours_site_year",0)
    h=o["hardware"]
    for i,requests in enumerate(zip(*requested)):
        year=START+i
        opened=year>=launch
        ready=opened and year>=c["robotics_ready"]
        retained=[round(a*(1-c["churn"])) for a in active]
        free=o["automated_install_capacity" if ready else "manual_install_capacity"] if opened else 0
        fte=actual_reserve=new_units=spares=0
        committed_hours=0
        if staff_hours and opened:
            headcount=o["high_staff_fte_2036" if case=="high" else "central_staff_fte_2036"]
            if case in {"base","funding_and_service_surge"}:
                headcount*=.72
            fte=ceil(headcount*min(1.55,((year-launch+1)/(TARGET-launch+1))**1.52))
            committed_hours=fte*1460
            free=min(free,max(0,committed_hours//staff_hours-sum(retained)))
        if h and opened:
            actual_reserve=int(c["yield"]*h["automated_units" if ready else "manual_units"])
            spares=ceil(sum(active)*h["annual_replacement_fraction"])
            assert spares<=actual_reserve
            free=min(free,actual_reserve-spares)
        accepted=[]
        for k,wanted in enumerate(requests):
            ceiling=o["export_sam" if k else "us_sam"]
            used=min(wanted,ceiling-retained[k],free-sum(accepted)) if opened else 0
            actual[k].append(used)
            accepted.append(used)
        active=[a+b for a,b in zip(retained,accepted)]
        if h:
            new_units=sum(accepted)
        capacity.append({"year":year,"qualified_operation":opened,"physical_automation_proven":ready,
                         "maximum_new_installations_after_staff_hardware":free,"new_us_admitted":accepted[0],
                         "new_export_admitted":accepted[1],"active_paid_site_or_person_capacity_used":sum(active),
                         "human_staff_equivalents_reserved":fte,"productive_human_hours_reserved":committed_hours,
                         "human_hours_reserved_for_active_accounts":sum(active)*staff_hours,
                         "all_post_yield_available_hardware_units":actual_reserve,"new_install_hardware":new_units,
                         "reserved_replacements":spares})
    return actual,capacity


def cash(o,c,term,accepted,capacity,launch):
    initial=o["initial_investment"]*c["cost_multiplier"]
    cumulative=npv=-initial
    peak=initial
    hw_previous=0
    h=o["hardware"]
    for r,d in zip(simulate(term,o,c,*accepted),capacity):
        yr=r["calendar_year"]
        new=r["new_us_accounts"]+r["new_non_us_accounts"]
        weight=c["cost_multiplier"]
        equipment=equipment_cost=0
        robotic=d["physical_automation_proven"]
        if h:
            equipment=(r["new_us_accounts"]+o["export_price_fraction"]*r["new_non_us_accounts"])*h["price"]*c["price_multiplier"]
            rate=h["bom"]/c["yield"]+h["manual_fulfill_cost"]*(1-h["automation_saves_of_fulfill"] if robotic else 1)
            equipment_cost=(d["new_install_hardware"]+d["reserved_replacements"])*rate*weight
        savings=new*o["acquisition_and_onboarding_cost"]*weight*o["physical_intake_cost_share"]*.52 if robotic else 0
        staffing=o.get("required_qualified_human_hours_site_year",0)
        # Charge for idle contracted clinical/access capacity separately from utilized staff in annual costs.
        idle=max(0,d["productive_human_hours_reserved"]-r["account_years"]*staffing)*o.get("staff_reserve_hour_rate",0)*weight
        cut=r["fixed_cash_opex"]*(1-P["prelaunch_burn"]) if not d["qualified_operation"] else 0
        hw_wc=equipment*term["working_capital_fraction_of_revenue"]
        flow=r["cash_flow_before_tax_debt"]+equipment-equipment_cost+savings-idle+cut-(hw_wc-hw_previous)
        hw_previous=hw_wc
        cumulative+=flow
        npv+=flow/(1+P["discount_rate"])**r["operating_year"]
        peak=max(peak,-cumulative)
        yield {**r,"qualified_year":yr-launch+1 if d["qualified_operation"] else "",
               "hardware_receipts":round(equipment),"hardware_and_replacements_cost":round(equipment_cost),
               "post_readiness_savings":round(savings),"paid_idle_reserved_human_staff_cost":round(idle),
               "fixed_cash_opex":round(r["fixed_cash_opex"]-cut),"ending_working_capital":r["ending_working_capital"]+round(hw_wc),
               "cash_flow_before_tax_debt":round(flow),"cumulative_cash_including_year_zero":round(cumulative),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def business():
    annual,cap,summ,markets=[],[],[],[]
    for name,initial in P["offers"].items():
        o={**initial,"ongoing_capex_per_active_account":initial["ongoing_cash_capex"]}
        keys=("unit","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")
        markets.append({"offer":name,**{k:o[k] for k in keys},"recurring_us_tam_at_list":o["annual_us_fee"]*o["us_tam"]})
        for case,c in P["cases"].items():
            launch=o["launch"]+c["launch_delay"]
            length=launch-START+P["years"]
            term={"first_year":START,"operating_years":length,"discount_rate":P["discount_rate"],
                  "working_capital_fraction_of_revenue":P["working_capital_fraction_of_revenue"]}
            high=o["high_active_us"] if case=="high" else None
            inputs={**o,"central_us_new":[n if START+i>=launch else 0 for i,n in enumerate(o["central_us_new"][:length])],
                    "export_open_year":launch-START+o["export_open_year"]}
            requested=plan_account_sales(inputs,c,TARGET-START+1,active_target=high)
            planned,capacity=admit(o,c,launch,requested,case)
            results=[{"offer":name,"case":case,**r} for r in cash(o,c,term,planned,capacity,launch)]
            annual.extend(results)
            cap.extend({"offer":name,"case":case,**a} for a in capacity)
            r=results[TARGET-START]
            end=results[-1]
            revenue=sum(r[k] for k in ("revenue_us","revenue_non_us","hardware_receipts"))
            cost=sum(r[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","hardware_and_replacements_cost","paid_idle_reserved_human_staff_cost"))-r["post_readiness_savings"]
            summ.append({"offer":name,"case":case,"first_qualified_operation":launch,"paid_u_s_active_2036":r["us_active_end"],
                         "paid_export_active_2036":r["non_us_active_end"],"global_receipts_2036":revenue,"global_operating_and_capital_cost_2036":cost,
                         "global_operating_cash_2036":r["cash_flow_before_tax_debt"],"capital_required_at_preparation":round(o["initial_investment"]*c["cost_multiplier"]),
                         "peak_financing_requirement":end["peak_cash_deficit"],"ten_year_npv":end["npv_including_year_zero"],
                         "high_intended_target":high or "","high_shortfall_after_capacity":max(0,high-r["us_active_end"]) if high else ""})
    return {"annual_paid_cash":annual,"qualified_capacity":cap,"cash_summary":summ,"market_assumptions":markets}


def high_regional_ramp(public):
    for row in public:
        if row["program"]!="federated_independent_incident_observatory" or row["case"]!="high":
            continue
        year=row["year"]
        workforce_funded=row["funded_full_region_slots"]
        if year in (2030,2032,2034,2036):
            yield {"year":year,"funded_region_slots":workforce_funded,
                   "minimum_lawful_location_accounts_to_cover_equal_footprints":200*workforce_funded,
                   "minimum_access_doorways_to_cover_equal_footprints":25*workforce_funded,
                   "minimum_normal_clinical_dosing_patients_to_cover_equal_footprints":100*workforce_funded,
                   "minimum_distinct_local_sites_to_cover_equal_footprints":5*workforce_funded,
                   "assumes_nonoverlapping_registered_regions_for_scale":True}


def staffed_fee_sensitivity(cash_outputs):
    offer="staffed_local_care_and_access_retainer"
    terms=P["offers"][offer]
    for case in ("central","high","funding_and_service_surge"):
        annual=[r for r in cash_outputs if r["offer"]==offer and r["case"]==case]
        year=next(r for r in annual if r["calendar_year"]==TARGET)
        effective_price=terms["annual_us_fee"]*P["cases"][case]["price_multiplier"]
        effective_seats=(year["revenue_us"]+year["revenue_non_us"])/effective_price
        prior_revenue=0
        sensitivity=0.
        for r in annual:
            seats=(r["revenue_us"]+r["revenue_non_us"])/effective_price
            incremental_cash=seats-(seats-prior_revenue)*P["working_capital_fraction_of_revenue"]
            sensitivity+=incremental_cash/(1+P["discount_rate"])**r["operating_year"]
            prior_revenue=seats
        increase=max(0,-annual[-1]["npv_including_year_zero"]/sensitivity)
        yield {"case":case,"effective_billed_2036_full_price_equivalent_seats":round(effective_seats,3),
               "price_per_equivalent_seat_2036":round(effective_price),
               "equivalent_full_fee_increase_to_zero_ten_year_npv_at_fixed_volumes_and_costs":ceil(increase),
               "equivalent_break_even_annual_fee_at_fixed_volumes_and_costs":ceil(effective_price+increase)}


def main():
    public=programs()
    operating=business()
    outputs={**fixtures(),**public,**operating,"original_forecast":list(forecasts()),"correlation_sensitivity":list(dependence()),
             "eia_trend_replay":list(trend()),"matched_local_protections":matched_protections(),
             "safe_restoration":list(restoration()),"high_regional_readiness":list(high_regional_ramp(public["funded_public_operating_years"])),
             "staffed_fee_sensitivity":list(staffed_fee_sensitivity(operating["annual_paid_cash"]))}
    for name,rs in outputs.items():
        write_rows(HERE/"projections"/(name+".csv"),rs)


if __name__=="__main__":
    main()
