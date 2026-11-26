"""E-036 clinical evidence replays with clinician capacity and quarterly payer cash."""

import json
from math import ceil, prod
from pathlib import Path
from statistics import NormalDist
import sys

from benchmark import benchmark
from reach import survey

HERE=Path(__file__).resolve().parent
OUT=HERE/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

DATA=json.loads((HERE/"assumptions.json").read_text())
START=DATA["start_year"]
TARGET=DATA["settles_on"]
TERM=DATA["term"]
ROLES=DATA["staff_hourly_loaded_cost"]
TREATED=DATA["adult_anchor"]*DATA["hypertension_prevalence_anchor"]*DATA["treated_fraction_within_hypertension"]
ELIGIBLE=round(TREATED*DATA["active_outpatient_titration_plan_assumption"])


def adoption():
    for case,factors in DATA["national"].items():
        broad=prod(factors[:4])
        exact=broad*factors[-1]
        yield {"case":case,"adult_projection":DATA["adult_anchor"],"treatment_proxy_adults":round(TREATED),
               "all_eligible_active_original_plan_adults":ELIGIBLE,"qualified_clinical_channel":factors[0],
               "covered_and_accepting_given_channel":factors[1],"timely_required_episodes_given_covered":factors[2],
               "raw_local_with_approved_exceptions_given_success":factors[3],"same_strict_qualifies_given_raw_local":factors[4],
               "raw_local_and_summary_share_including_strict":round(broad,8),"raw_local_verified_patients":round(broad*ELIGIBLE),
               "strict_share":round(exact,8),"strict_verified_patients":round(exact*ELIGIBLE)}


def national_supply():
    high=next(r for r in adoption() if r["case"]=="high")["strict_verified_patients"]
    staff=DATA["offers"]["strict_physically_local_care"]["contracted_staff_hours_per_quarter"]
    prior=0
    for year,fraction in ((2030,.018),(2032,.11),(2034,.41),(2036,1.)):
        attained=round(high*fraction)
        annual_at_stable=4*attained
        retained=round(prior*.62**8)
        new=ceil((attained-retained)/sum(.62**i for i in range(8)))
        yield {"year":year,"modeled_active_strict_patients_in_final_quarter":attained,"prior_end_q4_still_active":retained,
               "new_course_entries_each_quarter_to_hit_checkpoint_with_62pct_quarterly_retention":new,
               "covered_quarters_per_year_if_steady_at_checkpoint":annual_at_stable,
               "steady_planning_rn_hours":round(staff["rn"]*annual_at_stable),
               "steady_planning_rn_fte":round(staff["rn"]*annual_at_stable/DATA["annual_productive_hours_per_fte"]),
               "steady_planning_prescriber_fte":round(staff["prescriber"]*annual_at_stable/DATA["annual_productive_hours_per_fte"]),
               "steady_planning_specialist_fte":round(staff["specialist"]*annual_at_stable/DATA["annual_productive_hours_per_fte"])}
        prior=attained


def denominator_scenarios():
    for x in DATA["eligible_plan_sensitivity"]:
        count=round(TREATED*x)
        yield {"assumed_share_treated_on_qualifying_active_plan_in_90_day_frame":x,
               "eligible_original_adults":count,"ten_percent_qualifying_threshold":ceil(count*.1)}


def source():
    for label,p,lo,hi in (
        ("strict_local_paid_field",21.98,4.25,53.94),("raw_local_with_minimal_summary",59.41,28.30,84.28),
        ("strict_ten_percent_national_reach",3.96,None,None),("raw_local_ten_percent_national_reach",26.14,None,None),
        ("additional_limited_summary_after_strict_absent",37.43,None,None),("managed_external_ordered",36.13,None,None),
        ("visiting_clinician_ordered",3.04,None,None),("strict_share_of_ordered_union",22.30,None,None),
        ("raw_local_share_of_ordered_union",60.27,30.35,84.34)
    ):
        yield {"source_milestone":label,"central_percent":p,"low_percent":lo,"high_percent":hi}


def power():
    n=NormalDist()
    for success in (.90,.93,.95):
        for margin in (.03,.05):
            score=n.inv_cdf(.95)+n.inv_cdf(.80)
            simple=ceil(2*success*(1-success)*score**2/margin**2)
            for deff in (1.,1.45,2.0):
                yield {"assumed_substantive_binary_success_in_each_arm":success,"margin_for_planning_only":margin,
                       "target_power":.80,"design_effect":deff,"independent_per_arm_per_family":simple,
                       "gross_opportunities_per_arm_family":ceil(simple*deff),
                       "gross_opportunities_with_12pct_unusable_expectation":ceil(simple*deff/.88)}


def handoff_capacity():
    for scenario,arrival_end in (("steady",100),("same_count_four_bursts",4),("poor_rural_access",4)):
        for role_count in (2,4,6):
            arrivals=[i*3+((i//25)*arrival_end) if scenario=="steady" else (i//30)*32+(i%30)*.15 for i in range(120)]
            lane=[0]*role_count
            passed=0
            for a in arrivals:
                slot=min(range(role_count),key=lane.__getitem__)
                start=max(a,lane[slot])
                lane[slot]=start+4
                effect=lane[slot]+(7 if scenario=="poor_rural_access" else 2)
                passed+=effect<=a+12
            yield {"scenario":scenario,"synthetic_cases":len(arrivals),"dedicated_staff_slots":role_count,
                   "synthetic_deadline_normalized_ticks":12,"within_the_original_window":passed,
                   "abstract_clock_model_no_clinical_timing_guidance":True}


def unit_cost(offer):
    return offer["nonstaff_direct_cost_per_quarter"]+sum(offer["contracted_staff_hours_per_quarter"][kind]*rate for kind,rate in ROLES.items())


def funded_staff_limit(offer, case, year, region_case):
    """Distinct people-hours cap applies to both U.S. and export admitted courses."""
    names=offer["reserved_staff_us_and_export_2036_depicted" if region_case=="high" else "reserved_staff_us_and_export_2036_central"]
    if not names:
        return {},None
    ramp=min(max(0,(year-2027)/9)**1.75,2.4)
    staff={r:round(n*case["staff_capacity_factor"]*ramp) for r,n in names.items()}
    hours_quarter=DATA["annual_productive_hours_per_fte"]/4
    cap=min(int(staff[r]*hours_quarter/offer["contracted_staff_hours_per_quarter"][r]) for r in staff)
    return staff,cap


def demand_schedule(offer, case, name, horizon, launch):
    raw=offer["annual_new_us_requests_central"].copy()
    while len(raw)<horizon:
        raw.append(round(raw[-1]*1.053))
    within=[round(n/4) if START+i>=launch else 0 for i,n in enumerate(raw[:horizon]) for _ in range(4)]
    retention=min(.995,offer["quarterly_retention"]*case["retention_factor"])
    if name=="high":
        cutoff=(TARGET-START+1)*4
        retained=sum(n*retention**(cutoff-1-i) for i,n in enumerate(within[:cutoff]))
        factor=offer["high_active_target"]/retained
    else:
        factor=case["new_multiplier"]
    scale=ceil if name=="high" else round
    return [scale(n*factor) for n in within],retention


def national_vendor_limit(key, name, year, scopes):
    pathway={"strict_physically_local_care":"strict_verified_patients","local_raw_with_bounded_summary":"raw_local_verified_patients"}.get(key)
    if pathway is None:
        return None
    captured={"base":.38 if key=="strict_physically_local_care" else .40,"central":.45 if key=="strict_physically_local_care" else .36,
              "high":.24,"capacity_and_payment_downside":.25,"robotics_delay":.38}
    return round(scopes.get(name,scopes["central"])[pathway]*captured[name]*max(0,(year-2028)/8)**1.85)


def finance():
    annual,quarterly,summary,markets=[],[],[],[]
    scopes={r["case"]:r for r in adoption()}
    for key,offer in DATA["offers"].items():
        is_patient=offer["us_tam"]=="active_plan"
        tam=ELIGIBLE if is_patient else offer["us_tam"]
        unit=unit_cost(offer)
        markets.append({"offer":key,"unit":offer["paid_unit"],"u_s_tam":tam,"u_s_sam":offer["us_sam"],"export_sam":offer["launchable_export_sam"],
                        "projected_fee_for_a_qualified_quarter":offer["cash_fee_per_covered_quarter"],
                        "modeled_direct_service_per_quarter":round(unit,2),"one_time_setup":offer["first_install_cost"],
                        "contracted_rn_hours_per_quarter":offer["contracted_staff_hours_per_quarter"]["rn"],
                        "contracted_prescriber_hours_per_quarter":offer["contracted_staff_hours_per_quarter"]["prescriber"],
                        "contracted_specialist_hours_per_quarter":offer["contracted_staff_hours_per_quarter"]["specialist"]})
        for name,case in DATA["cases"].items():
            launch=offer["launch_year"][name]
            horizon=launch-START+TERM["years_after_launch"]
            requests,retain=demand_schedule(offer,case,name,horizon,launch)
            cash,capacity=delivery(key,offer,case,name,horizon,launch,requests,retain,unit,scopes)
            annual.extend(cash)
            quarterly.extend(capacity)
            focus=cash[TARGET-START]
            last=cash[-1]
            national_map={"strict_physically_local_care":"strict_verified_patients","local_raw_with_bounded_summary":"raw_local_verified_patients"}
            reference=scopes.get(name,scopes["central"])[national_map[key]] if key in national_map else ""
            high_target=offer["high_active_target"] if name=="high" else ""
            summary.append({"offer":key,"case":name,"qualified_launch":launch,"u_s_patients_or_contracts_last_quarter_2036":focus["u_s_active_at_year_end"],
                            "export_active_end_2036":focus["export_active_at_year_end"],"global_course_or_agreement_quarters_2036":focus["global_billable_service_quarters"],
                            "global_2036_revenue":focus["global_service_revenue"],"global_2036_cash_cost_before_working_capital":focus["global_total_cash_cost"],
                            "global_2036_cash_flow":focus["net_cash"],"initial_preparation":round(offer["upfront_investment"]*case["cost_multiplier"]),
                            "peak_ever_cash_deficit":last["peak_cash_deficit"],"ten_operating_year_npv":last["npv"],
                            "approximated_eligible_u_s_national_path_if_applicable":reference,"depicted_seller_final_quarter_target":high_target,
                            "depicted_shortfall":max(0,high_target-focus["u_s_active_at_year_end"]) if high_target else ""})
    return {"markets":markets,"annual":annual,"quarterly_capacity":quarterly,"operator_summary":summary}


def delivery(key,offer,case,name,horizon,launch,requests,retention,direct_unit,scopes):
    initial=offer["upfront_investment"]*case["cost_multiplier"]
    cumulative=npv=-initial
    old_working=0
    peak=initial
    active=[0,0]
    cash,capacity=[],[]
    for i in range(horizon):
        year=START+i
        open_=year>=launch
        robotics=open_ and year>=case["robotics_ready"]
        qualified_market=national_vendor_limit(key,name,year,scopes)
        domestic_limit=min(offer["us_sam"],qualified_market) if qualified_market is not None else offer["us_sam"]
        sizes=(domestic_limit,offer["launchable_export_sam"])
        fee=offer["cash_fee_per_covered_quarter"]*case["price_multiplier"]
        cap=(offer["annual_qualified_robotics_install_limit"] if robotics else offer["annual_conventional_install_limit"]) if open_ else 0
        staff,course_cap=funded_staff_limit(offer,case,year,name)
        accepted=service=0
        staff_actual={k:0. for k in ROLES}
        rev=health_cost=0.
        domestic_course=foreign_course=0
        for q in range(4):
            demand=requests[i*4+q]
            foreign=round(demand*offer["export_fraction_of_us_new_requests"]) if year>=launch+offer["export_delay_years"] else 0
            desired=[demand,foreign]
            if name=="robotics_delay" and not robotics:
                desired=[round(n*.84) for n in desired]
            retained=[round(n*retention) for n in active]
            remaining_staff=course_cap-sum(retained) if course_cap is not None else sum(sizes)
            if remaining_staff<0:
                raise ValueError("Planned staffing leaves admitted continuing patients unsupported.",key,name,year,q)
            same=[]
            for g,n in enumerate(desired):
                admission=min(max(0,cap-accepted),max(0,remaining_staff),n,sizes[g]-retained[g])
                active[g]=retained[g]+admission
                remaining_staff-=admission
                accepted+=admission
                same.append(admission)
            enrolled=sum(active)
            service+=enrolled
            domestic_course+=active[0]
            foreign_course+=active[1]
            rev+=fee*(active[0]+active[1]*offer["export_fee_factor"])
            health_cost+=enrolled*direct_unit*case["cost_multiplier"]
            for role,rate in offer["contracted_staff_hours_per_quarter"].items():
                staff_actual[role]+=rate*enrolled
            capacity.append({"offer":key,"case":name,"year":year,"quarter":q+1,"covered_scope_open":open_,
                             "automated_physical_setup_independently_qualified":robotics,"annual_install_ceiling":cap,
                             "reserved_rn_fte":staff.get("rn",""),"reserved_prescriber_fte":staff.get("prescriber",""),
                             "reserved_specialist_fte":staff.get("specialist",""),"clinician_coverage_max_active":course_cap,
                             "u_s_qualified_scope_and_vendor_share_limit":domestic_limit,
                             "u_s_new_requested":desired[0],"foreign_new_requested":desired[1],"u_s_accepted_new":same[0],
                             "foreign_accepted_new":same[1],"u_s_retained":retained[0],"export_retained":retained[1],
                             "u_s_active":active[0],"export_active":active[1]})
        setup_bill=accepted*offer["first_install_cost"]*case["cost_multiplier"]
        saved=setup_bill*offer["fraction_of_setup_cost_physically_automatable"] if robotics else 0
        fixed=offer["full_first_year_fixed_opex"]*(1+TERM["annual_growth_fixed"])**max(0,year-launch)
        fixed*=case["cost_multiplier"]*(1 if open_ else .26)
        capital=accepted*offer["first_install_cost"]*.075*case["cost_multiplier"]
        new_working=rev*TERM["working_cash_fraction_of_annualized_coverage_receipts"]
        all_cost=health_cost+setup_bill-saved+fixed+capital
        value=rev-all_cost-(new_working-old_working)
        cumulative+=value
        peak=max(peak,-cumulative)
        npv+=value/(1+TERM["annual_discount"])**(i+1)
        old_working=new_working
        cash.append({"offer":key,"case":name,"year":year,"qualified_operating_year":year-launch+1 if open_ else "",
                     "u_s_active_at_year_end":active[0],"export_active_at_year_end":active[1],
                     "global_billable_service_quarters":service,"u_s_billable_service_quarters":domestic_course,
                     "non_u_s_billable_service_quarters":foreign_course,"one_time_enrollments_global":accepted,
                     "global_service_revenue":round(rev),"quarterly_direct_care_cash":round(health_cost),
                     "remaining_setup_cash":round(setup_bill-saved),"physical_setup_savings_when_proven":round(saved),
                     "fixed_cash":round(fixed),"new_service_capex":round(capital),"ending_working_cash":round(new_working),
                     "global_total_cash_cost":round(all_cost),"net_cash":round(value),"cumulative_cash_with_preparation":round(cumulative),
                     "peak_cash_deficit":round(peak),"npv":round(npv),
                     "global_rn_hours":round(staff_actual["rn"]),"global_prescriber_hours":round(staff_actual["prescriber"]),
                     "global_specialist_hours":round(staff_actual["specialist"])})
    return cash,capacity


def funded():
    p=DATA["public"]
    strict=DATA["offers"]["strict_physically_local_care"]
    base_strict=next(r["strict_verified_patients"] for r in adoption() if r["case"]=="base")
    result,summary=[],[]
    for case,(launch,ramp,retention,take,cost,funder) in p["case"].items():
        enrollment=p["annual_original_first_invites"].copy()
        horizon=launch-START+10
        while len(enrollment)<horizon:
            enrollment.append(round(enrollment[-1]*1.046))
        active=original=0
        total=pv=p["initial_program_preparation"]*cost
        lines=[]
        for i,a in enumerate(enrollment[:horizon]):
            year=START+i
            open_=year>=launch
            robot=open_ and year>=DATA["cases"][case]["robotics_ready"]
            cap=p["first_offers_annual_qualified_robotic_capacity"] if robot else p["first_offers_annual_human_capacity"]
            _,staff_cap=funded_staff_limit(strict,DATA["cases"][case],year,case)
            # Separate public contracts use a separately assembled proportional staffing envelope.
            staff_cap=round(staff_cap*(.44 if case=="high" else .72))
            if case=="base":
                staff_cap=min(staff_cap,round(base_strict*.67*max(0,(year-2028)/8)**1.85))
            invitations=total_coverage=accepted_starts=0
            for j in range(4):
                retained=round(active*retention)
                available=max(0,staff_cap-retained)
                asked=round(a*ramp/4) if open_ else 0
                invited=min(max(0,cap-invitations),asked,max(0,p["eligible_supported_pool"]-original))
                placed=min(round(invited*take),available)
                invitations+=invited
                original+=invited
                active=retained+placed
                accepted_starts+=placed
                total_coverage+=active
            variable=p["quarterly_fee_substitute"]*total_coverage
            setup=p["new_service_setup_cost"]*(.80 if robot else 1.)*accepted_starts+invitations*28
            fixed=p["fixed_annual_program_cost"]*1.042**max(0,year-launch)*(1 if open_ else .24)
            outlay=(variable+setup+fixed)*cost
            appropr=round(outlay*1.12)
            state=round(appropr*funder)
            total+=outlay
            pv+=outlay/(1+TERM["annual_discount"])**(i+1)
            lines.append({"case":case,"year":year,"operating_year":year-launch+1 if open_ else "",
                          "new_original_adults_offered_this_year":invitations,"all_distinct_original_offers_to_date":original,
                          "new_covered_provider_starts":accepted_starts,"total_covered_courses":total_coverage,
                          "staffed_eligible_max_active":staff_cap,"eligible_active_in_final_quarter":active,
                          "course_cash_outlay":round(outlay),"budget_authority_with_12_percent_reserve":appropr,
                          "regional_state_cost_share":state,"national_or_other_committed_funders_required":appropr-state,
                          "physical_setup_robotics_qualified":robot,"cumulative_cost_with_preparation":round(total),"present_cost":round(pv)})
        result.extend(lines)
        summary.append({**lines[TARGET-START],"ten_year_with_preparation":lines[-1]["cumulative_cost_with_preparation"],"ten_year_present_cost":lines[-1]["present_cost"]})
    return {"program_annual":result,"program_summary":summary}


def audit():
    for phase,work,n,c in (
        ("clinical","trial registration, reference standard, monitoring board",1,370000),
        ("clinical","independent original enrollment and follow-up support",5632,410),
        ("clinical","blinded source outcome and rescue review",5100,210),
        ("clinical","independent on-premises privacy, throughput and recovery audits",16,46500),
        ("clinical","statistics, appropriate consent and publication custody",1,615000),
        ("national","eligible patient frame draw and privacy protection",18000,85),
        ("national","independent original in-home or supervised audits",6900,280),
        ("national","rural sampling, accessibility, translations and recontact",1,530000),
        ("national","external review and settlement through September 2038",1,730000),
    ):
        yield {"phase":phase,"work":work,"units":n,"cost_per":c,"cash_cost":n*c}


def clinical_availability_stress(annual):
    for key in ("strict_physically_local_care","local_raw_with_bounded_summary"):
        offer=DATA["offers"][key]
        for case in ("central","high"):
            history=[r for r in annual if r["offer"]==key and r["case"]==case]
            unused_paid={}
            for row in history:
                year=row["year"]
                staff,_=funded_staff_limit(offer,DATA["cases"][case],year,case)
                work=0
                if row["qualified_operating_year"]:
                    for role,fte in staff.items():
                        unassigned=max(0,fte*DATA["annual_productive_hours_per_fte"]-row[f"global_{role}_hours"])
                        work+=unassigned*ROLES[role]*DATA["cases"][case]["cost_multiplier"]
                unused_paid[year]=work
            npv_unused=sum(cost/(1+TERM["annual_discount"])**(year-START+1) for year,cost in unused_paid.items())
            for fraction in (.10,.30,1.):
                yield {"offer":key,"case":case,"incremental_unassigned_staff_reserve_fee_fraction":fraction,
                       "incremental_2036_standby_cash":round(fraction*unused_paid[TARGET]),
                       "ten_year_npv_after_incremental_standby":round(history[-1]["npv"]-fraction*npv_unused)}


def main():
    data={**benchmark(),**survey(),**finance(),**funded(),"national_planning":list(adoption()),
          "strict_high_staffing_backcast":list(national_supply()),"eligible_denominator_sensitivity":list(denominator_scenarios()),
          "source_projections":list(source()),"noninferiority_power":list(power()),"handoff_queue":list(handoff_capacity()),
          "independent_study_budget":list(audit())}
    data["staff_availability_cost_stress"]=list(clinical_availability_stress(data["annual"]))
    for key,rows in data.items():
        write_rows(OUT/(key+".csv"),rows)


if __name__=="__main__":
    main()
