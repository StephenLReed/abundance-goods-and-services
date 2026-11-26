"""Sizing, original-cohort adjudication and operating scenarios for shared room displays."""

import json
import sys
from math import atan, ceil, degrees, prod, radians, tan
from pathlib import Path
from statistics import NormalDist

from field import fixtures
from reach import survey

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=json.loads((HERE/"assumptions.json").read_text())
START,TARGET=P["start"],P["target"]


def optics():
    for area in (.018,.36,1.27,3.20,6.0):
        for light in (250,400,600):
            for gain,black in ((1.,0.),(.83,.018),(.68,.024)):
                required=area*light*2/(gain*(1-3*black))
                effective_for_test=3200*gain/area
                yield {"physical_surface_area_m2":area,"occupied_ambient_lux":light,
                       "relative_projection_response_at_scoring_seat":gain,"projected_black_fraction_of_white":black,
                       "minimum_nominal_on_surface_white_lumens_for_3_to_1":round(required,4),
                       "contrast_with_400_lumens":round((light+400*gain/area)/(light+400*gain/area*black),6),
                       "contrast_with_3200_lumens":round((light+effective_for_test)/(light+effective_for_test*black),6)}


def shared_geometry():
    for d in (.6,1.5,3.):
        for lateral in (1.5,1.8,2.4):
            cone=53.
            max_width=2*d*tan(radians(cone/2))
            needed_cone=degrees(2*atan(lateral/(2*d)))
            yield {"viewer_distance_m":d,"specified_nominal_horizontal_cone_deg":cone,"seat_spread_m":lateral,
                   "maximum_ideal_view_width_m":round(max_width,6),"ideal_cone_for_prespecified_spread_deg":round(needed_cone,6),
                   "all_seats_in_ideal_horizontal_view":max_width>=lateral,
                   "letter_height_mm_for_20_arcmin_stated_design_example":round(1000*2*d*tan(radians(20/60/2)),4)}


def forecasts():
    for name,lo,center,hi in (
        ("qualified_three_projected_formats",49.5282,77.8687,93.98592),("exact_literal_chip",21.792408,56.065464,85.527187),
        ("real_chip_and_panel",15.849024,45.163846,76.128595),("all_including_strict_empty_air_volume",1.743393,12.194238,41.870727),
        ("three_projected_ten_percent_bookable_room_use",12.877332,37.376976,68.609722),
        ("literal_ten_percent_bookable_room_use",5.666026,26.911423,62.434847),
        ("ordered_surface_without_literal_aerial_chip",27.735792,21.803236,8.458733),
        ("ordered_conventional_mounted",45.929338,21.578017,5.977996),("literal_share_of_ordered",22.829426,56.377390,85.558060),
    ):
        yield {"outcome":name,"source_restricted_percent":lo,"source_central_percent":center,"source_rapid_percent":hi}


def venue_plans():
    frame=[]
    splits={}
    for name,(establishments,fraction,multiplier,period) in P["venue_frame"].items():
        count=round(establishments*fraction*multiplier*period)
        splits[name]=count
        frame.append({"venue_type":name,"anchor_or_assumed_feeder_establishments":establishments,"fraction_with_paid_rooms":fraction,
                      "rooms_per_paid_venue":multiplier,"structural_growth_multiplier":period,"estimated_eligible_bookable_rooms_2036":count})
    results,summ=[],[]
    denominator=sum(splits.values())
    for case,fs in P["venue_rates"].items():
        broad=literal=0.
        for (name,n),v in zip(splits.items(),fs):
            b,l=prod(v[:3]),prod(v)
            broad+=b*n
            literal+=l*n
            results.append({"case":case,"venue_type":name,"original_eligible_rooms":n,"has_deliverable_room_and_setup":v[0],
                            "operator_purchases_given_fit":v[1],"verified_90_day_use_given_purchase":v[2],
                            "literal_chip_given_broad":v[3],"broad_use_rate":round(b,8),"literal_use_rate":round(l,8)})
        summ.append({"case":case,"original_u_s_paid_bookable_rooms":denominator,"broad_reach":round(broad/denominator,8),
                     "literal_reach":round(literal/denominator,8),"broad_room_count":round(broad),"literal_room_count":round(literal),
                     "one_in_ten_point_requirement":ceil(denominator*.1)})
    return frame,results,summ,{k:v/denominator for k,v in splits.items()}


def backcast(high):
    for survival in (.68,.80,.90):
        prior=0
        for year,share in ((2030,.095),(2032,.27),(2034,.58),(2036,1.)):
            count=round(high["literal_room_count"]*share)
            new=ceil((count-prior*survival**2)/(1+survival))
            yield {"annual_retention_of_verified_paid_room_use":survival,"year":year,"required_literal_rooms":count,
                   "new_qualified_or_requalified_rooms_annually":new,
                   "active_aerial_chip_positions_at_one_per_room":count,
                   "minimum_observed_original_cases_for_full_cohort_if_tested_identically":count*10}
            prior=count


def density():
    z=NormalDist().inv_cdf(.95)
    for point in (.105,.11,.12,.145):
        for effect in (1.,1.6,2.2):
            n=ceil(effect*z*z*point*(1-point)/(point-.1)**2)
            yield {"fixed_floor":.1,"verified_point_hypothesis":point,"design_effect":effect,"minimum_usable_rooms_under_normal_approximation":n,
                   "approximate_invites_at_62_percent_effective_followup":ceil(n/.62)}


def funded_study():
    for phase,line,n,p in (
        ("field","blind protocol, metrology, calibration and safety scope",1,278000),
        ("field","unrelated fixed rooms supported by 4 independent installers",48,4850),
        ("field","prespecified individual occupied session observations",1728,205),
        ("field","independent view, optics and accessibility witness",4,117000),
        ("national","draw and screen a broad bookable room frame",38500,37),
        ("national","verified original paid room interviews and baseline check",18800,71),
        ("national"," independent attendance, receipts and mode audits",11200,142),
        ("national","weighting, sensitive data handling, accessibility and adjudication",1,814000),
    ):
        yield {"program":phase,"priced_activity":line.strip(),"units":n,"constant_2026_cost_per_unit":p,"outlay":n*p}


def delivery(o,c,launch,wanted):
    installed=[0,0]
    accepted=[[],[]]
    limits=[]
    h=o["hardware"]
    for i,(us_want,export_want) in enumerate(zip(*wanted)):
        year=START+i
        open_=year>=launch
        verified=open_ and year>=c["robotics_ready"]
        cap=o["automated_capacity" if verified else "manual_calibration_capacity"] if open_ else 0
        returns=post_yield=0
        if h and open_:
            post_yield=int(h["after_automation_started_units" if verified else "before_automation_started_units"]*c["yield"])
            returns=ceil(sum(installed)*h["replacement_unit_fraction"])
            assert returns<=post_yield
            cap=min(cap,post_yield-returns)
        retained=[round(a*(1-c["churn"])) for a in installed]
        intake=[min(us_want,cap,o["us_sam"]-retained[0]) if open_ else 0]
        intake.append(min(export_want,cap-intake[0],o["export_sam"]-retained[1]) if open_ else 0)
        installed=[a+b for a,b in zip(retained,intake)]
        for i,n in enumerate(intake):
            accepted[i].append(n)
        limits.append({"year":year,"open_for_qualified_service":open_,"physical_automation_qualified":verified,
                       "qualified_installers_and_hardware_cap":cap,"u_s_new_approved":intake[0],"export_new_approved":intake[1],
                       "post_yield_units":post_yield,"new_installation_units":sum(intake) if h else 0,"reserved_replacements":returns})
    return accepted,limits


def cash(o,c,term,admitted,capacity,launch):
    cumulative=npv=-o["initial_investment"]*c["cost_multiplier"]
    max_deficit=-cumulative
    prior_hw_working=0
    h=o["hardware"]
    for r,d in zip(simulate(term,o,c,*admitted),capacity):
        cost=c["cost_multiplier"]
        auto=d["physical_automation_qualified"]
        new=r["new_us_accounts"]+r["new_non_us_accounts"]
        setup_savings=new*o["acquisition_and_onboarding_cost"]*o["physical_setup_share"]*.54*cost if auto else 0
        hw_revenue=hw_cost=0.
        if h:
            hw_revenue=(r["new_us_accounts"]+o["export_price_fraction"]*r["new_non_us_accounts"])*h["initial_price"]*c["price_multiplier"]
            manuf=h["direct_bom"]/c["yield"]
            install=h["conventional_preflight_and_install"]*(1-h["qualified_savings_on_physical"] if auto else 1)
            hw_cost=(d["new_installation_units"]+d["reserved_replacements"])*(manuf+install)*cost
        burn_return=r["fixed_cash_opex"]*(1-P["pre_open_burn"]) if not d["open_for_qualified_service"] else 0
        hw_working=hw_revenue*P["working_share"]
        flow=r["cash_flow_before_tax_debt"]+setup_savings+hw_revenue-hw_cost+burn_return-(hw_working-prior_hw_working)
        prior_hw_working=hw_working
        cumulative+=flow
        npv+=flow/(1+P["discount"])**r["operating_year"]
        max_deficit=max(max_deficit,-cumulative)
        yield {**r,"postrelease_year":r["calendar_year"]-launch+1 if d["open_for_qualified_service"] else "",
               "insured_or_paid_hardware_receipts":round(hw_revenue),"hardware_cost_and_replacement":round(hw_cost),
               "qualified_physical_setup_savings":round(setup_savings),"ending_working_capital":r["ending_working_capital"]+round(hw_working),
               "fixed_cash_opex":round(r["fixed_cash_opex"]-burn_return),"cash_flow_before_tax_debt":round(flow),
               "cumulative_cash_including_year_zero":round(cumulative),"peak_cash_deficit":round(max_deficit),"npv_including_year_zero":round(npv)}


def business():
    annual,capacities,summary,markets=[],[],[],[]
    for key,o in P["offers"].items():
        market=("unit","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")
        markets.append({"offer":key,**{k:o[k] for k in market},"annual_u_s_tam_at_list":o["us_tam"]*o["annual_us_fee"]})
        for case,c in P["cases"].items():
            launch=o["launch"]+c["launch_delay"]
            term={"first_year":START,"operating_years":launch-START+P["years"],"discount_rate":P["discount"],
                  "working_capital_fraction_of_revenue":P["working_share"]}
            desired=o["high_us_active"] if case=="high" else None
            inputs={**o,"central_us_new":[a if START+i>=launch else 0 for i,a in enumerate(o["central_us_new"][:term["operating_years"]])],
                    "export_open_year":o["export_open_year"]+launch-START}
            target=plan_account_sales(inputs,c,TARGET-START+1,active_target=desired)
            admitted,cap=delivery(o,c,launch,target)
            rows=[{"offer":key,"case":case,**a} for a in cash(o,c,term,admitted,cap,launch)]
            annual.extend(rows)
            capacities.extend({"offer":key,"case":case,**a} for a in cap)
            r,end=rows[TARGET-START],rows[-1]
            rate=o["qualifying_use_base_central_high"]
            ind={"base":0,"central":1,"high":2,"optics_and_procurement_downside":0,"robotics_delayed_to_2041":1}[case]
            verified=round(r["us_active_end"]*o["bookable_share"]*rate[ind]) if rate else 0
            rev=sum(r[k] for k in ("revenue_us","revenue_non_us","insured_or_paid_hardware_receipts"))
            op=sum(r[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","hardware_cost_and_replacement"))-r["qualified_physical_setup_savings"]
            summary.append({"offer":key,"case":case,"first_qualified_deployment":launch,
                            "paid_u_s_active_2036":r["us_active_end"],"paid_export_active_2036":r["non_us_active_end"],
                            "qualified_potential_bookable_projection_rooms_within_offer":verified,
                            "qualified_potential_literal_chip_rooms_within_offer":verified if o["literal"] else 0,
                            "global_2036_receipts":rev,"global_2036_cost":op,"global_2036_operating_cash":r["cash_flow_before_tax_debt"],
                            "preparation":round(o["initial_investment"]*c["cost_multiplier"]),"peak_cash":end["peak_cash_deficit"],
                            "ten_year_npv":end["npv_including_year_zero"],"desired_high_target":desired or "",
                            "unmet_high_after_qualified_capacity":max(0,desired-r["us_active_end"]) if desired else ""})
    return {"operator_cash":annual,"delivery_capacity":capacities,"cash_summary":summary,"market_terms":markets}


def coverage(high,operators):
    for scope,verified in (("broad", "qualified_potential_bookable_projection_rooms_within_offer"),
                           ("literal","qualified_potential_literal_chip_rooms_within_offer")):
        total=high[f"{scope}_room_count"]
        v=[r[verified] for r in operators if r["case"]=="high"]
        primary=max(v)
        for overlap in (0,.15,.35):
            mass=primary+round((sum(v)-primary)*(1-overlap))
            yield {"scope":scope,"national_high_original_bookable_room_goal":total,"duplicate_rate_beyond_top_offer":overlap,
                   "potential_unique_room_supply_across_modeled_offers":mass,"required_distinct_rooms_from_alternative_suppliers":max(0,total-mass)}


def venue_frame_sensitivity(planning):
    for multiplier in (.80,1.0,1.20):
        for row in planning:
            frame=round(row["original_u_s_paid_bookable_rooms"]*multiplier)
            yield {"case":row["case"],"relative_room_frame":multiplier,"adjusted_bookable_room_count":frame,
                   "point_target_rooms_at_ten_percent":ceil(frame*.10),
                   "estimated_broad_verified_rooms_at_fixed_adoption_rates":round(frame*row["broad_reach"]),
                   "estimated_literal_verified_rooms_at_fixed_adoption_rates":round(frame*row["literal_reach"])}


def frontier():
    for case, funded_term, fixed, license_paths, starting_capex in (
        ("controlled_only_base",3,4200000,False,6200000),("controlled_only_central",7,5700000,False,9100000),
        ("independent_volume_gate_remains_unmet_in_high",10,7100000,False,12900000),
        ("follow_on_if_safety_performance_and_buyers_independently_pass",10,9600000,True,38000000),
    ):
        npv=cumulative=-starting_capex
        billable=0
        for i in range(1,11):
            new=(70+57*i) if license_paths else 0
            billable=round(.87*billable)+new
            receipts=117000*new+14300*billable
            expense=(92000*new+6500*billable+fixed) if license_paths else fixed if i<=funded_term else 0
            public_or_private_research_commitment=expense if not license_paths else 0
            net=receipts+public_or_private_research_commitment-expense
            cumulative+=net
            npv+=net/(1+P["discount"])**i
            yield {"case":case,"year_since_research_or_conditional_field_start":i,"stage":"conditional_postqualification_sale" if license_paths else "controlled_research",
                   "equipment_qualification_attained_for_this_scenario":license_paths,"zero_year_preparation_cost":starting_capex,
                   "approved_active_rooms":billable,"num_new_qualified":new,"sales_receipts":receipts,"recurrent_cost":expense,
                   "grant_or_research_commitments":public_or_private_research_commitment,"cumulative_after_capital":round(cumulative),
                   "discounted_cash_including_preparation":round(npv)}


def main():
    frame,byvenue,nat,weights=venue_plans()
    op=business()
    output={**fixtures(),**survey(byvenue,weights),**op,"source_forecast":list(forecasts()),"venue_frame":frame,
            "adoption_by_venue":byvenue,"national_reach":nat,"high_install_backcast":list(backcast(nat[-1])),
            "market_coverage":list(coverage(nat[-1],op["cash_summary"])),"luminance_sizing":list(optics()),
            "view_geometry":list(shared_geometry()),"sampling_requirements":list(density()),"study_budget":list(funded_study()),
            "venue_frame_sensitivity":list(venue_frame_sensitivity(nat)),
            "strict_volume_funded_option":list(frontier())}
    for name,rs in output.items():
        write_rows(HERE/"projections"/(name+".csv"),rs)


if __name__=="__main__":
    main()
