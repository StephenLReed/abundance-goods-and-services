"""Approved forecast replay and independent household, rollout and public-service scales."""

import csv
from math import ceil, floor, sqrt
from pathlib import Path
import runpy
from statistics import NormalDist


PARENT=Path(__file__).resolve().parent.parent/"E-014-prestand-automated-toilet-hygiene"
GATES={
    "restricted": ((.75,.30,.29,.13,.53,.28,.17,.86),(.86,.45,.42,.23,.66,.39,.24,.91)),
    "central": ((.90,.46,.41,.23,.72,.38,.25,.91),(.97,.68,.63,.42,.84,.65,.42,.96)),
    "fast_manufacturing": ((.96,.62,.58,.43,.84,.56,.34,.95),(.994,.85,.83,.66,.95,.81,.58,.985)),
}


def parent_table(key):
    with (PARENT/"projections"/f"{key}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def source_state(user,state):
    bowl,full_cond,labor,reach,public,identity,link,manual=state
    full=bowl*full_cond
    e014=user.tech*user.paid
    lower=max(0,full+e014-1)
    upper=min(full,e014)
    independent=full*e014
    joined=independent+link*(upper-independent)
    assert lower<=joined<=upper
    return (bowl,full,full*labor,full*reach,public,joined,lower,upper,lower*identity,upper*identity,
            joined*identity,(1-full)*manual)


def forecast():
    upstream=runpy.run_path(str(PARENT/"adoption.py"))
    keys=("automatic_bowl_and_wand","full_fixture_paid_households","full_fixture_and_75pct_less_human_time","active_one_percent_of_homes",
          "verified_public_service","national_joint_e014","fixed_margin_joint_lower","fixed_margin_joint_upper",
          "fixed_identity_joint_lower","fixed_identity_joint_upper","same_original_fixture_with_e014","ordered_blended_automatic_manual")
    for case,(weight,low,high) in upstream["CASES"].items():
        early=source_state(low,GATES[case][0])
        mature=source_state(high,GATES[case][1])
        joint=tuple((1-weight)*l+weight*h for l,h in zip(early,mature,strict=True))
        yield {"case":case,**dict(zip(keys,joint,strict=True)),"share_full_automation_of_qualifying_ordered_pair":joint[1]/(joint[1]+joint[-1])}


def homes():
    previous=parent_table("national_and_access_adoption")
    profiles={
        "base": ((.042,.004),(.022,.0014),.26,.26),
        "central": ((.212,.043),(.126,.020),.50,.57),
        "series_high": ((.912,.743),(.800,.54),.80,.86),
    }
    totals,detailed=[],[]
    for r in previous:
        label=r["case"]
        n=int(r["original_us_occupied_homes"])
        owner=round(n*.65)
        profiles_for_case=profiles[label]
        household=[]
        for tenure,pop,(bowl,full) in zip(("own","rent"),(owner,n-owner),profiles_for_case[:2],strict=True):
            info={"case":label,"tenure":tenure,"original_occupied_homes":pop,"scope_bowl_recurring_share":bowl,"scope_full_recurring_share":full,
                  "bowl_and_wand_original_recurring_homes":round(pop*bowl),"full_fixture_original_recurring_homes":round(pop*full)}
            detailed.append(info)
            household.append(info)
        complete=sum(x["full_fixture_original_recurring_homes"] for x in household)
        only=sum(x["bowl_and_wand_original_recurring_homes"] for x in household)
        earlier=int(r["qualified_primary_one_request_recurrent_homes"])
        conjunction=round(complete*profiles_for_case[-1])
        assert conjunction<=earlier and complete<=only
        totals.append({"case":label,"original_occupied_homes":n,"bowl_and_wand_homes_including_full":only,"qualified_full_home_fixture":complete,
                       "full_home_scope_share":complete/n,"full_homes_verified_75pct_manual_reduction":round(complete*profiles_for_case[-2]),
                       "same_original_product_home_and_paid_configuration_shared_with_e014":conjunction,
                       "independent_earlier_e014_scope_upper":earlier})
    return totals,detailed


def field_ramp(households):
    high=next(r for r in households if r["case"]=="series_high")
    upstream={int(r["year"]):int(r["qualified_original_us_home_target"]) for r in parent_table("high_active_backcast")
              if r["annual_eligible_retention"]=="0.95"}
    for remain in (.9,.95,.98):
        prior=0
        for year,share,paired_share in ((2030,.06,.025),(2032,.24,.18),(2034,.57,.53),(2036,1,1)):
            active=round(high["qualified_full_home_fixture"]*share)
            paired=round(high["same_original_product_home_and_paid_configuration_shared_with_e014"]*paired_share)
            assert paired<=min(active,upstream[year])
            additions=ceil((active-prior*remain**2)/(1+remain))
            real_units=additions+ceil(additions*.105)
            yield {"year":year,"annual_repeat_retention":remain,"series_high_active_full":active,
                   "concurrent_home_fixture_and_e014_on_original_identity":paired,"concurrent_e014_home_scope_upper":upstream[year],
                   "annual_placements_or_renewals_two_year_step":additions,"annual_extra_fixtures_adjusted":real_units,
                   "starts_required_if_all_virgin_at_97pct_yield":ceil(real_units/.97),
                   "professional_field_visits_at_43pct":ceil(.43*real_units),
                   "minimum_existing_homes_if_all_1_5m_new_qualify":max(0,additions-1_500_000)}
            prior=active


def civic():
    for case,sites,day,days,uptime,per_site,local_process in (
        ("base",1200,95,305,.91,1.3,55),
        ("central",14_000,190,328,.93,2.1,45),
        ("series_high",135_000,320,349,.96,3.4,34),
    ):
        units=ceil(sites*per_site)
        visits=round(sites*day*days*uptime)
        ceiling=units*days*16*3600/(180+local_process)*.70
        assert visits<=ceiling
        yield {"case":case,"independently_eligible_public_facing_sites":sites,"qualified_fixtures_in_those_sites":units,
               "site_daily_demand_before_uptime":day,"active_days_per_year":days,"available_qualified_use_fraction":uptime,
               "model_completed_post_use_cycles_annually":visits,
               "qualified_capacity_at_reference_operating_hours_and_utilization":round(ceiling),"verified_cycle_time_s_assumption":local_process}


def operating_sensitivities():
    for flow in (.22,.35,.65):
        for use in (3,5,8):
            for dwell in (30,60,120):
                yield {"daily_assumed_fixture_cycle_count":use,"additional_water_per_cycle_l":flow,"additional_water_per_year_l":round(flow*use*365),
                       "fixture_readiness_seconds":dwell,"other_assumed_public_occupancy_seconds":180,
                       "public_continuous_arrival_ceiling_per_fixture_hour":3600/(dwell+180)}


def marker_sensitivities():
    for per in (.94,.95,.98,.99):
        for regions in (4,6):
            yield {"marginal_per_region_pass":per,"separate_regions":regions,"joint_if_independent":per**regions,
                   "frechet_joint_lower":max(0,regions*per-regions+1),"frechet_joint_upper":per}


def population_evidence():
    z=NormalDist().inv_cdf(.95)
    for name,n,installed,verified in (("near_boundary",1400,47,17),("sufficient_headroom",1800,67,34),
                                       ("working_inventory_without_original_household_use",1800,105,0)):
        p=verified/n
        adjustment=z*z/n
        lower=(p+.5*adjustment-z*sqrt((p*(1-p)+adjustment/4)/n))/(1+adjustment)
        yield {"scenario":name,"original_occupied_population_observations":n,"owned_or_installed":installed,
               "original_households_with_six_successful_cycles_across_three_weeks_in_final_13":verified,
               "illustrative_equal_weight_one_sided_lower":lower,"one_percent_use_evidence_gate":lower>=.01}


def civic_program(venues):
    reference=next(r for r in venues if r["case"]=="series_high")
    for name,hardware,annual,personnel_fraction,staffed_extra in (
        ("contracted_renovation",43_000,9300,.03,96_000),("central_public_program",72_000,14_500,.08,142_000),
        ("heavy_site_or_coverage_requirements",125_000,31_500,.18,185_000),
    ):
        prior=total=npv=0
        for year,share in enumerate((.006,.02,.045,.09,.17,.31,.49,.72,1,1.16),2028):
            goal=round(reference["independently_eligible_public_facing_sites"]*.12*share)
            active=round(prior*.94)
            new=goal-active
            annual_cost=new*hardware+goal*annual+round(goal*personnel_fraction)*staffed_extra
            total+=annual_cost
            npv+=annual_cost/1.12**(year-2027)
            visits=round(goal*reference["site_daily_demand_before_uptime"]*reference["active_days_per_year"]*reference["available_qualified_use_fraction"])
            yield {"funding_case":name,"year":year,"independently_eligible_active_sites":goal,"new_or_replacement_site_projects":new,
                   "active_sites_requiring_separately_funded_staff":round(goal*personnel_fraction),"annual_verified_cycles_at_reference_load":visits,
                   "new_install_spend_real_2026":new*hardware,"annual_service_and_staff_cash_real_2026":annual_cost-new*hardware,
                   "total_annual_cash":annual_cost,"cost_per_eligible_cycle":annual_cost/visits,
                   "cumulative_budget_real_2026":total,"npv_budget_2027":round(npv)}
            prior=goal
