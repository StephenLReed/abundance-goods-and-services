"""Evidence and finance for three distinct private visual paths."""

import json
import sys
from math import ceil, prod
from pathlib import Path
from statistics import NormalDist

from field import fixtures
from privacy import precision, routing
from survey import adjudicate

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=json.loads((HERE/"assumptions.json").read_text())
START,TARGET=P["start"],P["target"]
ADULTS=P["adults"]


def national():
    plans,stages=[],[]
    for case,paths in P["national"].items():
        values={}
        for path,conditions in paths.items():
            reach=prod(conditions.values())
            for stage,(key,chance) in enumerate(conditions.items(),1):
                stages.append({"case":case,"path":path,"sequence":stage,"conditional_gate":key,"fraction":chance})
            values[f"{path}_reach"]=round(reach,9)
            values[f"{path}_original_verified_adults"]=round(reach*ADULTS)
        plans.append({"case":case,"original_adults":ADULTS,**values,
                      "lens_target_count":ceil(ADULTS*.001),"surface_target_count":ceil(ADULTS*.10),
                      "lower_than_five_percent_glasses_max_count":ceil(ADULTS*.05)-1})
    return plans,stages


def forecast():
    for outcome,a,b,c in (
        ("qualified_recurring_surface",83,95,99.5),("surface_population_ten_percent",34.86,64.60,88.555),
        ("qualified_recurring_contact_lens",18,41,72),("lens_population_point_one_percent",2.52,12.71,43.2),
        ("positive_lens_and_surface_reach",1.0836,8.7699,39.744),
        ("full_mixed_architecture_event",.465948,3.683358,22.65408),("qualified_display_glasses_at_least_five_percent",55.2,74.86,72.781),
        ("ordered_screen_fallback",36.353923,20.169243,4.459927),("exact_share_in_ordered_outcomes",.506356,3.731396,22.67789),
    ):
        yield {"event":outcome,"source_restricted_percent":a,"source_central_percent":b,"source_rapid_percent":c}


def opportunity_availability():
    for illustrative_hours in (4,8,12):
        for qualified_other in (.92,.97):
            for total in (14,16):
                uniform=illustrative_hours/total
                yield {"illustrative_context_hours":total,"fictional_covered_operation_hours":illustrative_hours,
                       "max_overlap_uniform_original_cues":round(uniform,7),
                       "other_conditional_first_success_given_covered_time":qualified_other,
                       "original_first_success_ceiling":round(uniform*qualified_other,7),
                       "share_of_tasks_to_schedule_inside_covered_context_for_90_percent_first_pass":round(.90/qualified_other,6)}


def sample_size():
    z=NormalDist().inv_cdf(.95)
    for path,floor,points in (("lens",.001,(.00105,.0012,.0015,.002,.004)),("surface",.10,(.105,.11,.12)),
                              ("strict_glasses_upper",.05,(.049,.045,.040,.032))):
        for value in points:
            for effect in (1.,1.6,2.):
                n=ceil(effect*z*z*value*(1-value)/(value-floor)**2)
                yield {"path":path,"threshold":floor,"hypothesized_observed_point":value,"design_effect":effect,
                       "simple_usable_eligible_records":n,"invitations_at_60_percent_effective_followthrough":ceil(n/.60)}


def study():
    for phase,name,n,cost in (
        ("field","independent clinical scope, equipment review and authority protocol",1,710000),
        ("field","original clinicians and eligible patients under any required authorization",156,4700),
        ("field","independent routines outside lens in each visual comparator",260,2060),
        ("field","masked balanced tests across three paths and vantage strata",7800,127),
        ("field","surveillance of failures, retention, consent and optical metrology",2,288000),
        ("national","original adults drawn through verified probability household frame",112000,35),
        ("national","original eligible adult interviews and negative screen",58400,49),
        ("national","2-phase corroboration of positive, nonuser and originally unreached",22000,137),
        ("national","privacy safe independent weighting, translation, repeats and sparse count review",1,1070000),
    ):
        yield {"phase":phase,"priced_item":name,"units":n,"real_2026_per_unit":cost,"total":n*cost}


def capacity(o,c,launch,demands,case):
    h=o["hardware"]
    lens=o["path"]=="lens"
    active=[0,0]
    cohort=[[],[]]
    rows=[]
    for i,requests in enumerate(zip(*demands)):
        year=START+i
        live=year>=launch
        robotic=live and year>=c["robotics_ready"]
        y=c["advanced_yield" if lens else "device_yield"]
        cap=o["after_setup" if robotic else "before_setup"] if live else 0
        keep=[round(a*(1-c["churn"])) for a in active]
        physical=replacements=staff_hours=new_staff=0
        if live and h:
            physical=int(y*h["qualified_started_units" if robotic else "manual_started_units"])
            replacements=ceil(sum(active)*h["initial_purchase_share"]*h["replacement_fraction_of_initial_units_per_open_account"])
            assert replacements<=physical,(case,year,physical,replacements)
            cap=min(cap,int((physical-replacements)/h["initial_purchase_share"]))
        if live and lens:
            benchmark_year=TARGET if launch<=TARGET else launch+3
            cap_fte=o["high_fte_by_2036" if case=="high" else "central_fte_by_2036"]
            new_staff=ceil(cap_fte*min(2.40,((year-launch+1)/(benchmark_year-launch+1))**1.12))
            staff_hours=new_staff*1460
            held=sum(keep)*o["clinical_followup_per_active_year"]
            cap=min(cap,max(0,int((staff_hours-held)/(o["new_adult_clinician_hours"]+o["clinical_followup_per_active_year"]))))
        admitted=[]
        for j,n in enumerate(requests):
            room=o["export_sam" if j else "us_sam"]-keep[j]
            enrolled=min(n,room,cap-sum(admitted)) if live else 0
            admitted.append(enrolled)
            cohort[j].append(enrolled)
        active=[a+b for a,b in zip(keep,admitted)]
        planned_hours=(sum(active)*o["clinical_followup_per_active_year"]+sum(admitted)*o["new_adult_clinician_hours"]) if lens else 0
        assert planned_hours<=staff_hours+.0001
        rows.append({"year":year,"all_scope_release_conditions_attained_in_case":live,"physical_automation_ready":robotic,
                     "maximum_admitted_new_after_all_constraints":cap,"u_s_new_accepted":admitted[0],"export_new_accepted":admitted[1],
                     "post_yield_new_and_replacement_device_packages":physical,"new_kit_packages_delivered":round(sum(admitted)*h["initial_purchase_share"]) if h else 0,
                     "reserved_replacement_package_equivalents":replacements,"productive_qualified_clinical_hours_capacity":staff_hours,
                     "assigned_clinical_hours_at_year_end":round(planned_hours,6),"qualified_clinical_person_equivalents":new_staff})
    return cohort,rows


def finance(o,c,terms,sales,layers,launch):
    init=o["initial_investment"]*c["cost_multiplier"]
    cumulative=npv=-init
    peak=init
    prior=0.
    h=o["hardware"]
    lens=o["path"]=="lens"
    if lens:
        clinical_unit_rate=o["clinical_paid_idle_hour"]
    for r,d in zip(simulate(terms,o,c,*sales),layers):
        y=c["advanced_yield" if lens else "device_yield"]
        new=r["new_us_accounts"]+r["new_non_us_accounts"]
        w=c["cost_multiplier"]
        auto=d["physical_automation_ready"]
        licensed=d["all_scope_release_conditions_attained_in_case"]
        hw=expenses=idle=0.
        if h:
            hw=(r["new_us_accounts"]+o["export_price_fraction"]*r["new_non_us_accounts"])*h["new_kit_price"]*h["initial_purchase_share"]*c["price_multiplier"]
            cost=h["bom"]/y+h["manual_handling"]*(1-h["handling_savings_after_proven"] if auto else 1)
            expenses=(d["new_kit_packages_delivered"]+d["reserved_replacement_package_equivalents"])*cost*w
        if lens:
            used_hours=new*o["new_adult_clinician_hours"]+r["account_years"]*o["clinical_followup_per_active_year"]
            idle=clinical_unit_rate*w*max(0,d["productive_qualified_clinical_hours_capacity"]-used_hours)
        physical_saving=new*o["acquisition_and_onboarding_cost"]*o["physical_intake_share"]*.5*w if auto else 0
        cut=r["fixed_cash_opex"]*(1-P["pre_open_share"]) if not licensed else 0
        hw_work=P["working_capital"]*hw
        result=r["cash_flow_before_tax_debt"]+physical_saving+hw-expenses-idle+cut-(hw_work-prior)
        prior=hw_work
        cumulative+=result
        npv+=result/(1+P["discount"])**r["operating_year"]
        peak=max(peak,-cumulative)
        yield {**r,"postqualification_year":r["calendar_year"]-launch+1 if licensed else "",
               "hardware_initial_receipts":round(hw),"hardware_installation_and_warranty_cost":round(expenses),
               "physical_work_savings_after_qualification":round(physical_saving),"paid_unassigned_clinical_capacity_cost":round(idle),
               "fixed_cash_opex":round(r["fixed_cash_opex"]-cut),"ending_working_capital":r["ending_working_capital"]+round(hw_work),
               "cash_flow_before_tax_debt":round(result),"cumulative_cash_including_year_zero":round(cumulative),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def business():
    a,b,s,m=[],[],[],[]
    for name,o in P["offers"].items():
        m.append({"offer":name,"scope":o["path"],**{k:o[k] for k in
                  ("unit","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")},
                  "u_s_tam_annual_recurring_at_list":o["us_tam"]*o["annual_us_fee"]})
        for case,c in P["cases"].items():
            if case=="glasses_forward_alternative" and o["path"]!="glasses":
                continue
            launch=o.get("opens_by_case",{}).get(case,o["opens"]+c["delay"])
            length=launch-START+P["years"]
            requested=o["central_us_new"].copy()
            while len(requested)<length:
                requested.append(round(requested[-1]*1.075))
            target=o["high_us_active"] if case=="high" else None
            plan={**o,"central_us_new":[n if START+i>=launch else 0 for i,n in enumerate(requested[:length])],
                  "export_open_year":o["export_open_year"]+launch-START}
            desired=plan_account_sales(plan,c,TARGET-START+1,active_target=target)
            sales,cap=capacity(o,c,launch,desired,case)
            term={"first_year":START,"operating_years":length,"discount_rate":P["discount"],
                  "working_capital_fraction_of_revenue":P["working_capital"]}
            rows=[{"offer":name,"case":case,**r} for r in finance(o,c,term,sales,cap,launch)]
            a.extend(rows)
            b.extend({"offer":name,"case":case,**r} for r in cap)
            row,end=rows[TARGET-START],rows[-1]
            idx={"base":0,"central":1,"high":2,"privacy_and_approval_downside":0,"robotics_delayed_to_2041":1,"glasses_forward_alternative":1}[case]
            fraction=o["qualification_fraction"]
            verified=round(row["us_active_end"]*fraction[idx]) if fraction else ""
            s.append({"offer":name,"path":o["path"],"case":case,"conditional_first_paid_release":launch,
                      "u_s_paid_2036":row["us_active_end"],"export_paid_2036":row["non_us_active_end"],
                      "modeled_standalone_verified_subset":verified,
                      "global_2036_receipts":sum(row[k] for k in ("revenue_us","revenue_non_us","hardware_initial_receipts")),
                      "global_2036_cash_and_capital_cost":sum(row[k] for k in
                          ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","hardware_installation_and_warranty_cost","paid_unassigned_clinical_capacity_cost"))-row["physical_work_savings_after_qualification"],
                      "global_2036_operating_cash":row["cash_flow_before_tax_debt"],
                      "initial_prep":round(o["initial_investment"]*c["cost_multiplier"]),"peak_financing":end["peak_cash_deficit"],
                      "ten_year_npv":end["npv_including_year_zero"],"deliberately_chosen_series_high_target":target or "",
                      "shortfall_after_admissions":max(0,target-row["us_active_end"]) if target else ""})
    return {"cash_and_cohorts":a,"operating_capacity":b,"cash_summary":s,"market_terms":m}


def high_backcast(high):
    for path,shares in (("lens",(.0,.24,.61,1.)),("surface",(.10,.32,.61,1.)),("glasses",(.18,.43,.75,1.))):
        target=high[f"{path}_original_verified_adults"]
        for retained in (.70,.80,.90):
            prior=0
            for year,f in zip((2030,2032,2034,2036),shares):
                goal=round(f*target)
                new=ceil((goal-prior*retained**2)/(1+retained))
                yield {"path":path,"annual_verified_eligibility_retention":retained,"year":year,
                       "national_original_verified_adults":goal,"new_or_requalified_adults_each_year_of_two_year_step":new,
                       "minimum_qualifying_adult_days_in_90_days":goal*12}
                prior=goal


def separate_suppliers(high,summary):
    for path in ("lens","surface","glasses"):
        goal=high[f"{path}_original_verified_adults"]
        counts=[r["modeled_standalone_verified_subset"] for r in summary if r["path"]==path and r["case"]=="high"]
        max_count=max(counts)
        for overlap in (0,.15,.35):
            value=max_count+round((sum(counts)-max_count)*(1-overlap))
            yield {"path":path,"high_distinct_national_adults":goal,"duplicated_part_of_smaller_offers":overlap,
                   "distinct_covered_across_modeled_operators":value,"distinct_people_required_from_other_services":max(0,goal-value)}


def lens_stage_and_price(cash):
    name="qualified_visual_contact_lens"
    o=P["offers"][name]
    for case in ("central","high","robotics_delayed_to_2041"):
        rows=[r for r in cash if r["offer"]==name and r["case"]==case]
        price=o["annual_us_fee"]*P["cases"][case]["price_multiplier"]
        sensitivity=previous=0.
        for r in rows:
            billable=(r["revenue_us"]+r["revenue_non_us"])/price
            this=billable-P["working_capital"]*(billable-previous)
            sensitivity+=this/(1+P["discount"])**r["operating_year"]
            previous=billable
        add=max(0,-rows[-1]["npv_including_year_zero"]/sensitivity)
        yield {"case":case,"annual_u_s_modeled_fee":round(price,2),
               "minimum_extra_fee_at_fixed_demand_and_costs_for_zero_npv":ceil(add),
               "break_even_fee_at_fixed_demand_and_costs":round(price+ceil(add),2)}


def main():
    plans,stages=national()
    offers=business()
    high=plans[-1]
    out={**fixtures(),**adjudicate(plans),**offers,"observer_exact_power":list(precision()),"private_handoff_fixtures":list(routing()),
         "conditional_context_availability":list(opportunity_availability()),"national_forecast":list(forecast()),
         "national_planning":plans,"national_by_stage":stages,"national_sample_sizes":list(sample_size()),"study_budget":list(study()),
         "high_usage_capacity":list(high_backcast(high)),"high_supplier_coverage":list(separate_suppliers(high,offers["cash_summary"])),
         "lens_price_boundary":list(lens_stage_and_price(offers["cash_and_cohorts"]))}
    for name,rows in out.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
