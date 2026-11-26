"""Generate the performance, mechanics and business replays for E-025."""

import json
from math import atan2, ceil, cos, degrees, radians, sin, sqrt, tan
from pathlib import Path
from statistics import NormalDist
import sys

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"projections"
sys.path.insert(0,str(ROOT.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

from benchmark import benchmark_replay

INPUT=json.loads((ROOT/"assumptions.json").read_text())
TARGET=INPUT["target_year"]
G=9.81
RIM_H=3.048
RIM_R=.2286
BALL_R=.12


def ballistic():
    for height in (2.30,2.75,3.15):
        aim=radians(52)
        for distance in (4.25,6.75,7.239):
            velocity=sqrt(G*distance**2/(2*cos(aim)**2*(distance*tan(aim)-(RIM_H-height))))
            flight=distance/(velocity*cos(aim))
            slope=tan(aim)-G*distance/((velocity*cos(aim))**2)
            entry=atan2(-slope,1)
            raised=height+distance*tan(aim)-G*distance**2/(2*(velocity*1.01*cos(aim))**2)
            steeper=height+distance*tan(aim+radians(1))-G*distance**2/(2*(velocity*cos(aim+radians(1)))**2)
            yield {"release_height_m":height,"range_m":distance,"angle_deg":52,"required_speed_m_s":round(velocity,4),
                   "flight_s":round(flight,4),"descending_entry_deg":round(degrees(entry),3),
                   "height_shift_for_plus_one_percent_speed_cm":round(100*(raised-RIM_H),3),
                   "height_shift_for_plus_one_degree_elevation_cm":round(100*(steeper-RIM_H),3),
                   "lateral_shift_for_plus_one_degree_azimuth_cm":round(100*distance*tan(radians(1)),3),
                   "ideal_normal_entry_width_cm":round(200*max(0,RIM_R*sin(entry)-BALL_R),3),
                   "vertical_error_at_hoop_from_10ms_apex_error_cm":round(100*flight*.010*G,3)}


def jump_sizing():
    for mass in (45,60,80):
        for elevation in (.25,.50,1):
            for arrest_distance in (.12,.18,.25):
                takeoff=sqrt(2*G*elevation)
                yield {"mass_kg":mass,"com_ballistic_rise_m":elevation,"takeoff_vertical_m_s":round(takeoff,4),
                       "time_to_apex_s":round(takeoff/G,4),"vertical_com_energy_j":round(mass*G*elevation,2),
                       "mean_net_vertical_power_w_if_200ms_push":round(mass*G*elevation/.2,1),
                       "arrest_distance_m":arrest_distance,
                       "average_landing_contact_force_bodyweights":round(1+elevation/arrest_distance,3),
                       "average_landing_contact_force_n":round(mass*G*(1+elevation/arrest_distance),2)}


def sizing():
    n=480
    for robot,human in ((.45,.40),(.50,.40),(.60,.50)):
        z=NormalDist().inv_cdf(.95)
        lower=robot-human-z*sqrt((robot*(1-robot)+human*(1-human))/n)
        yield {"comparison":"independent_binomial_sensitivity","attempts_per_side":n,"robot":robot,"human":human,
               "result":round(lower,7),"unit":"lower probability difference"}
    for execution,conditional in ((.90,.65),(.84,.76),(.99,.65),(.95,.75)):
        yield {"comparison":"original_score_from_chain","attempts_per_side":"","robot":execution,"human":conditional,
               "result":round(execution*conditional,7),"unit":"valid and made fraction"}


def funded_trial():
    for cost,unit in (
        ("72 participant stipends",72*420),("12 audited days at two courts",12*1860),
        ("two independent observer tracks",12*2*480),("mechanical attendance and spare coverage",16500),
        ("independent statistics and signed adjudication",18900),("secure evidence, recruitment and insurance",22300),
        ("travel and access expenses",20300),
    ):
        yield {"item":cost,"cost_in_2026_dollars":unit}


def ceiling_for_platform(calendar,launch,market,case):
    if calendar<launch:
        return 0
    stated=market["platform_2036"][case]
    mature_at=max(TARGET,launch)
    if calendar<mature_at:
        share=market["platform_initial_fraction"]
        return round(stated*(share+(1-share)*(calendar-launch)/(mature_at-launch)))
    initial=stated or market["platform_initial_if_late"]
    return min(market["us_sam"],round(initial*(1+market["platform_post_2036_annual_growth"])**(calendar-mature_at)))


def load_plan(offer, case, case_name, desired, launch):
    """Gate admissions and cost attribution to documented capability and support capacity."""
    active=[0,0]
    accounts=[[],[]]
    outcomes=[]
    for offset,requests in enumerate(zip(*desired)):
        year=offer["first_year"]+offset
        robots=year>=case["qualified_automation"]
        can_open=year>=launch
        limit=(offer["max_new_robot"] if robots else offer["max_new_pre_robot"]) if can_open else 0
        max_us,max_export=offer["us_sam"],offer["export_sam"]
        if "platform_2036" in offer:
            max_us=ceiling_for_platform(year,launch,offer,case_name)
            max_export=min(max_export,round(max_us*offer["export_platform_ceiling_multiple"]))
        if not can_open:
            max_us=max_export=0
        caps=(max_us,max_export)
        available=limit
        for idx in range(2):
            hold=round(active[idx]*(1-case["churn"]))
            if hold>caps[idx]:
                raise ValueError("An eligible fleet contraction needs explicit retirement.")
            take=min(requests[idx],caps[idx]-hold,available)
            accounts[idx].append(take)
            active[idx]=hold+take
            available-=take
        outcomes.append({"year":year,"operating_release":can_open,"qualified_factory_automation":robots,
                         "eligible_us_active_capacity":max_us,"eligible_export_active_capacity":max_export,"global_new_install_limit":limit,
                         "new_us_requested":requests[0],"new_export_requested":requests[1],
                         "new_us_accepted":accounts[0][-1],"new_export_accepted":accounts[1][-1]})
    return accounts,outcomes


def annual_cash(term,offer,case,accounts,capacity,no_go):
    """Use the shared lease model and recognize savings only after physical qualification."""
    economics={**offer,"initial_investment":0,"first_year_fixed_opex":0} if no_go else offer
    rows=list(simulate(term,economics,case,*accounts))
    running=npv=-economics["initial_investment"]*case["cost_multiplier"]
    peak=-running
    for i,(row,available) in enumerate(zip(rows,capacity),1):
        correction=0
        staged_opex_reduction=0 if available["operating_release"] else (1-term["prelaunch_fixed_cost_fraction"])*row["fixed_cash_opex"]
        if available["qualified_factory_automation"]:
            correction=case["cost_multiplier"]*(
                offer["annual_account_cost"]*offer["service_saving"]*row["account_years"]+
                offer["acquisition_and_onboarding_cost"]*offer["onboarding_saving"]*(row["new_us_accounts"]+row["new_non_us_accounts"]))
        net=row["cash_flow_before_tax_debt"]+correction+staged_opex_reduction
        running+=net
        npv+=net/(1+term["discount_rate"])**i
        peak=max(peak,-running)
        yield {**row,"variable_cash_cost":round(row["variable_cash_cost"]-correction),
               "fixed_cash_opex":round(row["fixed_cash_opex"]-staged_opex_reduction),"cash_flow_before_tax_debt":round(net),
               "cumulative_cash_including_year_zero":round(running),"npv_including_year_zero":round(npv),"peak_cash_deficit":round(peak),
               "physical_automation_savings":round(correction)}


def projections():
    annual,summary,markets,admissions=[],[],[],[]
    for name,offer in INPUT["offers"].items():
        markets.append({"offer":name,"unit":offer["unit"],"us_tam":offer["us_tam"],"us_sam":offer["us_sam"],
                        "export_sam":offer["export_sam"],"central_receipt_us":offer["annual_us_fee"],
                        "mechanical_us_sam_receipts":offer["annual_us_fee"]*offer["us_sam"],
                        "annual_direct_cost":offer["annual_account_cost"],"initial_case_onboarding":offer["acquisition_and_onboarding_cost"]})
        start=offer["first_year"]
        for label,case in INPUT["cases"].items():
            launch=offer["qualified_first"][label]
            no_go=launch is None
            postlaunch_years=INPUT["term"]["operating_years"]
            total_years=postlaunch_years+(launch-start if not no_go else 0)
            term={**INPUT["term"],"first_year":start,"operating_years":total_years}
            # Backsolve 2036. When the high offer only opens later in the
            # decision window, omit the unreleased start from its target ramp.
            ramp=offer["central_us_new"].copy()
            while len(ramp)<total_years:
                ramp.append(round(ramp[-1]*(1+term["extended_ramp_annual_growth"])))
            if label=="high":
                ramp=[0 if start+index<launch else n for index,n in enumerate(ramp)]
            adjusted_offer={**offer,"central_us_new":ramp}
            planned=plan_account_sales(adjusted_offer,case,TARGET-start+1,
                                       active_target=offer["high_target"] if label=="high" else None,
                                       robotics_delay=label=="robotics_delay")
            accepted,caps=load_plan(offer,case,label,planned,launch if launch is not None else start+total_years)
            records=list(annual_cash(term,offer,case,accepted,caps,no_go))
            annual.extend({"offer":name,"case":label,**r,"years_since_release":r["calendar_year"]-launch+1
                           if launch is not None and r["calendar_year"]>=launch else ""} for r in records)
            admissions.extend({"offer":name,"case":label,**r} for r in caps)
            current=records[TARGET-start]
            last=records[-1]
            summary.append({"offer":name,"case":label,"modeled_operating_start":"" if no_go else launch,
                            "us_2036":current["us_active_end"],"export_2036":current["non_us_active_end"],
                            "new_us_2036":current["new_us_accounts"],"global_2036_receipts":current["revenue_us"]+current["revenue_non_us"],
                            "global_2036_cost_before_working_capital":sum(current[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex")),
                            "global_2036_cash":current["cash_flow_before_tax_debt"],
                            "startup_cash":0 if no_go else round(offer["initial_investment"]*case["cost_multiplier"]),
                            "peak_cash_need":last["peak_cash_deficit"],"ten_operating_year_npv_including_prelaunch":last["npv_including_year_zero"],
                            "first_positive_cumulative_year":next((r["calendar_year"] for r in records if r["cumulative_cash_including_year_zero"]>0),""),
                            "high_case_us_target":offer["high_target"] if label=="high" else ""})
    return {"annual":annual,"summary":summary,"market":markets,"admissions":admissions}


def source_worlds():
    for key,point,low,high in (
        ("physical_sequence",91.29,69.86,96.81),("audited_protocol",78.30,45.67,89.47),
        ("recreational",73.29,38.14,88.71),("recreational_and_trained",53.55,19.28,80.90),
        ("all_three",21.22,4.89,46.06),("two_ranges",35.46,8.45,72.85),("holdout_joint",36.19,8.64,74.07),
        ("household_humanoid_trained",13.66,3.00,30.98),("planted_beats_both",96.04,95.60,96.70),
    ):
        yield {"source_event":key,"central_percent":point,"scenario_low_percent":low,"scenario_high_percent":high}


def source_timing():
    for year, early, late in ((2028,83.76,52.29),(2030,77.17,48.88),(2032,71.31,45.53)):
        yield {"si_verified_by_year":year,"trained_chance_given_early_si_percent":early,"trained_chance_without_early_si_percent":late}


def main():
    tables=benchmark_replay()
    tables.update(projections(),ballistics=list(ballistic()),jump_sizing=list(jump_sizing()),
                  sampling=list(sizing()),funded_trial=list(funded_trial()),worlds=list(source_worlds()),si_timing=list(source_timing()))
    for name,rows in tables.items():
        write_rows(OUT/f"{name}.csv",rows)


if __name__=="__main__":
    main()
