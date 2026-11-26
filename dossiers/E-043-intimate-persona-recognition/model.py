"""E-043 privacy-safe continuity, survey and funded/commercial scenario replay."""

import json
from math import ceil, prod
from pathlib import Path
from statistics import NormalDist
import sys

from continuity import examples, memory_examples, recurring_service
from survey import surveys

HERE=Path(__file__).resolve().parent
OUT=HERE/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

INPUT=json.loads((HERE/"assumptions.json").read_text())
TARGET=INPUT["target_year"]
START=INPUT["start_year"]
ADULTS=INPUT["u_s_adults"]


def planning():
    for case,data in INPUT["national"].items():
        r=prod(data[:4])
        yield {"case":case,"original_u_s_adults":ADULTS,"adult_chooses_relevant_scope_available":data[0],
               "activates_qualified_bond_given_scope":data[1],"passes_two_independent_intimacy_checks_given_active":data[2],
               "voluntary_90_day_continuity_and_adequate_proof_given_bond":data[3],"national_exact_adoption":round(r,9),
               "sustained_independently_verifiable_adults":round(ADULTS*r),
               "independent_recognition_scenario_share":data[4],"recognition_and_use_are_separate_population_marginals":True}


def backcast():
    goal=next(s["sustained_independently_verifiable_adults"] for s in planning() if s["case"]=="high")
    for retention in (.70,.80,.90):
        previous=0
        for year,fraction in ((2030,.21),(2032,.43),(2034,.70),(2036,1.)):
            count=round(goal*fraction)
            from_prior=round(previous*retention**2)
            minimum=ceil((count-from_prior)/(1+retention))
            yield {"annual_original_person_retention":retention,"year":year,"qualifying_adults_at_end":count,
                   "from_prior_qualifying_checkpoint_retained":from_prior,
                   "minimum_newly_qualified_adults_each_year":minimum,"minimum_adult_interaction_days_in_fixed_quarter":12*count}
            previous=count


def market_coverage(financial_summary):
    nation=next(r["sustained_independently_verifiable_adults"] for r in planning() if r["case"]=="high")
    counts=[r["projected_subset_in_exact_90_day_use"] for r in financial_summary
            if r["case"]=="high" and r["projected_subset_in_exact_90_day_use"]!=""]
    largest=max(counts)
    for duplicated_share_of_other_offers in (0,.15,.30,1.):
        covered=largest+round((sum(counts)-largest)*(1-duplicated_share_of_other_offers))
        yield {"share_of_additional_qualified_offer_seats_assumed_duplicates":duplicated_share_of_other_offers,
               "national_high_original_adults":nation,"covered_by_modeled_offers_under_overlap_assumption":covered,
               "distinct_original_adults_required_from_other_qualified_services":max(0,nation-covered)}


def compute_demand():
    nation=next(r["sustained_independently_verifiable_adults"] for r in planning() if r["case"]=="high")
    for days in (12,24,45):
        for turns in (6,18):
            total=nation*days*turns
            yield {"qualifying_adults":nation,"interaction_days_90":days,"completed_responses_per_interaction_day":turns,
                   "responses_across_fixed_quarter":total,"average_completed_responses_per_second":round(total/(90*86400),1),
                   "peak_scenario_response_starts_per_second_at_four_times_average":ceil(total/(90*86400)*4)}


def sizing():
    z=NormalDist().inv_cdf(.95)
    for threshold,spread in ((.01,(.011,.012,.015)),(.05,(.053,.055,.06)),(.25,(.26,.27,.30)),(.50,(.51,.53,.55))):
        for point in spread:
            for deff in (1.,1.5,2.):
                n=ceil(deff*z*z*point*(1-point)/(point-threshold)**2)
                yield {"fixed_threshold":threshold,"illustrative_weighted_point":point,"design_effect":deff,
                       "approximate_usable_probability_observations":n,"invitations_if_60_percent_effectively_usable":ceil(n/.60)}


def source_events():
    for label,center,low,high in (
        ("at_least_one_percent_use_and_quarter_recognition",32.13,10.22,65.53),
        ("one_percent_use_alone",66.93,None,None),("five_percent_use_and_quarter_recognition",9.00,None,None),
        ("one_percent_use_and_half_recognition",4.82,None,None),
        ("human_first_or_hybrid_ordered_on_absence",61.09,33.44,72.72),
        ("main_share_of_ordered_pair",34.47,12.32,66.22),
    ):
        yield {"source_milestone":label,"central_percent":center,"scenario_low":low,"scenario_high":high}


def study_budget():
    for phase,line,volume,fee in (
        ("pilot","independent protocol, age token and evidence/privacy evaluation",1,145000),
        ("pilot","voluntary independent participant visits and allowance",560,620),
        ("pilot","external provider update and consent fixtures, independent response teams",2,125000),
        ("national_use","probability original household and institutional adult invites",38500,62),
        ("national_use","complete independent opening and closing adult assessments and audit",14800,174),
        ("national_use","privacy safe, independently opted in linkage and retained nonuse evidence",10000,108),
        ("recognition","independent neutral vignette interviews and balanced direction",12500,133),
        ("recognition","translation, pilot cognitive interviews and preregistration",1,410000),
        ("combined","independent nonresponse followup, power, weights and disclosure-safe publication",1,1020000),
    ):
        yield {"phase":phase,"priced_activity":line,"units":volume,"real_unit_cost":fee,"outlay":volume*fee}


def matched_examples():
    for name,path,exact,paired,days,choice,acknowledged,expected in (
        ("coexisting_valid_paths","human_first",True,True,(4,5,4),True,True,True),
        ("advice_inside_chosen_human_relationship","human_first",False,True,(4,4,4),True,True,True),
        ("declared_character_bond_no_intimate_self_definition","transparent_character",False,True,(4,4,6),True,True,True),
        ("independently_confirmed_human_peer_help","peer_support",False,True,(5,4,4),True,True,True),
        ("unilateral_claim_no_confirmation","human_first",False,True,(4,5,4),True,False,False),
        ("one_block_below_minimum","peer_support",False,True,(5,3,4),True,True,False),
        ("different_adult_at_closure","transparent_character",False,False,(5,5,5),True,True,False),
        ("required_workplace_program","peer_support",False,True,(4,4,4),False,True,False),
    ):
        matched=paired and min(days)>=4 and choice and acknowledged
        assert matched==expected,(name,matched)
        yield {"scenario":name,"exact_adult_bond":exact,"comparison_path":path,"same_independently_assessed_adult":paired,
               "interaction_days_each_block":"|".join(map(str,days)),"voluntary":choice,
               "independent_acknowledgement":acknowledged,"matched_interaction":matched,
               "ordered_alternative_if_exact_absent":not exact and matched}


def operator_cash(offer,case,kind,term,sales,rows_,launch):
    first=offer["initial_investment"]*case["cost_multiplier"]
    cumulative=npv=-first
    peak=first
    hardware_working_prior=0
    for i,(r,cap) in enumerate(zip(simulate(term,offer,case,*sales),rows_),1):
        new=r["new_us_accounts"]+r["new_non_us_accounts"]
        setup_labour=case["cost_multiplier"]*offer["acquisition_and_onboarding_cost"]*new
        stepped=cap["physical_setup_verified"]
        saving=setup_labour*offer["physical_activation_share"] if stepped else 0
        idle_moderator_cost=0
        if cap["qualified_open"] and offer.get("moderator_hours_per_account_year"):
            used=r["account_years"]*offer["moderator_hours_per_account_year"]
            idle=max(0,cap["human_moderators_reserved_fte"]*1500-used)
            idle_moderator_cost=round(idle*offer["moderator_cost_per_reserved_productive_hour"]*case["cost_multiplier"])
        fixed_reduction=round((1-term["pre_open_fixed_fraction"])*r["fixed_cash_opex"]) if not cap["qualified_open"] else 0
        hardware=offer["device"]
        device_revenue=device_cost=device_setup_savings=hardware_working=0
        if hardware:
            u_s_units=r["new_us_accounts"]*hardware["fraction_buying_new_device"]
            export_units=r["new_non_us_accounts"]*hardware["fraction_buying_new_device"]
            parts=(u_s_units+export_units)*hardware["manufactured_device_cost"]
            device_setup=(u_s_units+export_units)*hardware["manual_setup_per_device"]
            device_revenue=case["price_multiplier"]*hardware["u_s_device_price"]*(u_s_units+export_units*offer["export_price_fraction"])
            device_setup_savings=device_setup*hardware["automation_fraction_of_device_setup"]*case["cost_multiplier"] if stepped else 0
            device_cost=(parts+device_setup)*case["cost_multiplier"]-device_setup_savings
            hardware_working=device_revenue*term["working_capital_fraction_of_revenue"]
        delta=r["cash_flow_before_tax_debt"]+fixed_reduction+saving+device_revenue-device_cost-idle_moderator_cost-(hardware_working-hardware_working_prior)
        cumulative+=delta
        npv+=delta/(1+term["discount_rate"])**i
        peak=max(peak,-cumulative)
        hardware_working_prior=hardware_working
        yield {**r,"qualified_operating_year":r["calendar_year"]-launch+1 if cap["qualified_open"] else "",
               "annual_hw_receipts":round(device_revenue),"device_cost_after_qualified_physical_savings":round(device_cost),
               "physical_savings_only_after_qualified_setup":round(saving+device_setup_savings),
               "idle_reserved_moderation_cost":idle_moderator_cost,
               "variable_cash_cost":round(r["variable_cash_cost"]-saving),"fixed_cash_opex":r["fixed_cash_opex"]-fixed_reduction,
               "ending_working_capital":r["ending_working_capital"]+round(hardware_working),"cash_flow_before_tax_debt":round(delta),
               "cumulative_cash_including_year_zero":round(cumulative),"peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def admissions(name,offer,case,kind,term,requests,launch):
    active=[0,0]
    accepted=[[],[]]
    rows=[]
    for t,request in enumerate(zip(*requests)):
        year=term["first_year"]+t
        open_=year>=launch
        robot=open_ and year>=case["robotic_setup_ready"]
        cap=(offer["automated_admission"] if robot else offer["manual_admission"]) if open_ else 0
        fte=""
        people_cap=None
        if offer.get("moderator_hours_per_account_year"):
            reserve=offer["fte_reserved_2036_high" if kind=="high" else "fte_reserved_2036_central"]
            fte=round(reserve*min(1.60,max(0,(year-2027)/9))**1.65)
            people_cap=int(1500*fte/offer["moderator_hours_per_account_year"])
        remaining=cap
        survivors=[round(x*(1-case["churn"])) for x in active]
        seats=people_cap-sum(survivors) if people_cap is not None else sum((offer["us_sam"],offer["export_sam"]))
        if seats<0:
            raise ValueError("Reserved moderator hours fail admitted users.",name,kind,year)
        for g,n in enumerate(request):
            market=offer["us_sam" if g==0 else "export_sam"]
            if not open_ or (g and year<launch+offer["export_open_year"]-1):
                n=0
            if kind=="robotics_delay" and not robot:
                n=round(n*(1-offer["physical_activation_share"]*.75))
            take=min(remaining,market-survivors[g],seats,n)
            active[g]=survivors[g]+take
            accepted[g].append(take)
            remaining-=take
            seats-=take
        rows.append({"offer":name,"case":kind,"year":year,"qualified_open":open_,"physical_setup_verified":robot,
                     "total_admission_cap":cap,"human_moderators_reserved_fte":fte,"active_cap_if_moderated":people_cap,
                     "u_s_accepted_new":accepted[0][-1],"non_u_s_accepted_new":accepted[1][-1],"end_total_qualified_service_accounts":sum(active)})
    return accepted,rows


def business():
    annual,summaries,capacity,markets=[],[],[],[]
    qual_index={"base":0,"central":1,"high":2,"trust_and_price_downside":0,"robotics_delay":1}
    for name,offer in INPUT["offers"].items():
        markets.append({"offer":name,"paid_unit":offer["unit"],"us_tam":offer["us_tam"],"us_sam":offer["us_sam"],"plausible_export_sam":offer["export_sam"],
                        "u_s_base_list_fee_annual":offer["annual_us_fee"],"variable_service_cost":offer["annual_account_cost"],
                        "one_time_cost_to_enroll":offer["acquisition_and_onboarding_cost"],"base_fixed_initial_year":offer["first_year_fixed_opex"]})
        for kind,case in INPUT["assumptions_by_case"].items():
            launch=offer["launch"][kind]
            years=launch-START+10
            term={**INPUT["annual_assumptions"],"first_year":START,"operating_years":years}
            plan=offer["central_us_new"].copy()
            while len(plan)<years:
                plan.append(round(plan[-1]*1.045))
            plan=[n if START+t>=launch else 0 for t,n in enumerate(plan[:years])]
            goal=offer["high_seller_target"] if kind=="high" else None
            demand=plan_account_sales({**offer,"central_us_new":plan},case,TARGET-START+1,active_target=goal)
            sale,limits=admissions(name,offer,case,kind,term,demand,launch)
            results=[{"offer":name,"case":kind,**r} for r in operator_cash(offer,case,kind,term,sale,limits,launch)]
            annual.extend(results)
            capacity.extend(limits)
            at=results[TARGET-START]
            end=results[-1]
            captures=offer["qualified_fraction"]
            proven=round(at["us_active_end"]*captures[qual_index[kind]]) if captures else ""
            summaries.append({"offer":name,"case":kind,"first_qualified_release":launch,"us_active_paid_or_sponsored_2036":at["us_active_end"],
                              "export_active_paid_2036":at["non_us_active_end"],"projected_subset_in_exact_90_day_use":proven,
                              "global_2036_cash_receipts":at["revenue_us"]+at["revenue_non_us"]+at["annual_hw_receipts"],
                              "global_2036_cost_before_working_capital":sum(at[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","device_cost_after_qualified_physical_savings","idle_reserved_moderation_cost")),
                              "global_2036_net_operating_cash":at["cash_flow_before_tax_debt"],
                              "upfront_preparation":round(offer["initial_investment"]*case["cost_multiplier"]),
                              "peak_cash_required":end["peak_cash_deficit"],"ten_year_npv_including_preparation":end["npv_including_year_zero"],
                              "depicted_vendor_target":goal,"high_shortfall":max(0,goal-at["us_active_end"]) if goal else ""})
    return {"markets":markets,"annual":annual,"financial_summary":summaries,"delivery_capacity":capacity}


def main():
    qualification,example_visits=examples()
    financed=business()
    data={**surveys(),**financed,"continuity_controls":qualification,"original_visit_examples":example_visits,
          "commercial_availability_examples":list(recurring_service()),"memory_authorization_examples":list(memory_examples()),
          "national_planning":list(planning()),
          "high_distinct_market_coverage":list(market_coverage(financed["financial_summary"])),
          "high_compute_workload":list(compute_demand()),
          "depicted_high_backcast":list(backcast()),"sample_size_scenarios":list(sizing()),"source_events":list(source_events()),
          "independent_study_budget":list(study_budget()),"matched_path_examples":list(matched_examples())}
    for name,value in data.items():
        write_rows(OUT/(name+".csv"),value)


if __name__=="__main__":
    main()
