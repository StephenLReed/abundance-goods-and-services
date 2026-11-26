"""Reproduce E-031 fixture, survey, adoption, paid operating and public funding analyses."""

import csv
import json
from math import ceil, comb, exp, log, prod
from pathlib import Path
from statistics import NormalDist
import sys

from fleet import examples
from survey import run

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

DATA=json.loads((HERE/"assumptions.json").read_text())
TARGET=DATA["target_year"]
START=DATA["first_projection_year"]
ADULTS=DATA["adult_anchor"]


def adoption():
    for case,c in DATA["national_adoption"].items():
        probability=prod(c["factors"])
        strict_from_people=ADULTS*probability*prod(c["mobile_given_verified"])
        m=DATA["national_mobile_supply"][case]
        strict_from_homes=prod(m.values())
        strict=min(strict_from_people,strict_from_homes)
        yield {"case":case,"original_u_s_adults":ADULTS,"reachable_scope":c["factors"][0],
               "recurring_use_given_access":c["factors"][1],"two_distinct_recurring_roles_given_use":c["factors"][2],
               "physically_verified_given_distinct_use":c["factors"][3],
               "fleet_share":round(probability,9),"fleet_adults":round(ADULTS*probability),
               "single_assistant_matched_share":round(prod(c["single"]),9),"single_adults":round(ADULTS*prod(c["single"])),
               "independent_apps_matched_share":round(prod(c["apps"]),9),"apps_adults":round(ADULTS*prod(c["apps"])),
               "national_homes_with_qualifying_mobile_assumption":m["qualifying_u_s_mobile_households"],
               "strict_adults_from_household_supply_ceiling":round(strict_from_homes),
               "strict_adults_from_fleet_join_ceiling":round(strict_from_people),
               "strict_mobile_share":round(strict/ADULTS,9),"strict_mobile_adults":round(strict)}


def backcast():
    high=next(r for r in adoption() if r["case"]=="high")
    retention=.93
    previous=0
    for year,fraction in ((2030,.022),(2032,.13),(2034,.49),(2036,1.)):
        cutoff=round(high["fleet_adults"]*fraction)
        from_existing=round(previous*retention**2)
        gross=ceil((cutoff-from_existing)/(1+retention))
        yield {"year_end":year,"target_verified_active_adults":cutoff,"retained_from_prior_checkpoint":from_existing,
               "gross_qualifying_activations_required_each_year":gross,"annual_retention":retention,
               "first_attempt_positive_minimum_per_adult":10,"negative_minimum_per_adult":10,
               "positive_original_opportunities_in_target_quarter":cutoff*10,"negative_original_opportunities_in_target_quarter":cutoff*10}
        previous=cutoff

def census_sensitivity():
    high=next(r for r in adoption() if r["case"]=="high")
    for case,adults in (("main",ADULTS),("low_migration",DATA["adult_census_low_migration"]),("high_migration",DATA["adult_census_high_migration"])):
        yield {"census_denominator_variant":case,"original_adults":adults,"target_verified_active_adults":round(adults*high["fleet_share"])}


def ceiling_overlap():
    for row in adoption():
        values=[row[k] for k in ("fleet_share","single_assistant_matched_share","independent_apps_matched_share")]
        for names,(a,b) in zip(("fleet_and_single","fleet_and_apps"),((values[0],values[1]),(values[0],values[2]))):
            union_low=max(a,b)
            union_high=min(1,a+b)
            yield {"case":row["case"],"comparison":names,
                   "first_marginal":a,"second_marginal":b,"overlap_lower_bound":round(max(0,a+b-1),9),
                   "overlap_upper_bound":min(a,b),"union_lower_bound":union_low,"union_upper_bound":round(union_high,9),
                   "union_if_independent":round(a+b-a*b,9)}


def logit_fraction(x,ceiling):
    return log(x/(ceiling-x))


def historical():
    for analog,fit_first,fit_y1,fit_last,fit_y2,limit,holdout_year,actual in (
        ("Pew adult smartphone",.35,2011,.85,2021,.98,2026,.91),
        ("Edison smart speaker age 12+",.07,2017,.33,2021,.60,2025,.35),
        ("Edison smart speaker age 12+",.07,2017,.33,2021,.60,2026,.39),
    ):
        growth=(logit_fraction(fit_last,limit)-logit_fraction(fit_first,limit))/(fit_y2-fit_y1)
        naive_exp=(log(fit_last)-log(fit_first))/(fit_y2-fit_y1)
        yield {"analog":analog,"training_start":fit_y1,"training_start_share":fit_first,"training_end":fit_y2,
               "training_end_share":fit_last,"assumed_saturation":limit,"holdout_year":holdout_year,
               "holdout_reported":actual,
               "holdout_capped":round(limit/(1+exp(-logit_fraction(fit_last,limit)-growth*(holdout_year-fit_y2))),7),
               "holdout_exponential":round(fit_last*exp(naive_exp*(holdout_year-fit_y2)),7),
               "annual_capped_log_odds_gain":round(growth,7)}


def reliability():
    for p in (.93,.95,.97,.98,.99,.995):
        end=p**5
        pos=sum(comb(10,k)*end**k*(1-end)**(10-k) for k in (9,10))
        neg=sum(comb(10,k)*p**k*(1-p)**(10-k) for k in (9,10))
        yield {"conditional_reliability_each_of_five_stages":p,"single_action_chain":round(end,8),
               "actionable_adult_gate_if_ten_independent":round(pos,8),
               "negative_adult_gate_if_ten_independent":round(neg,8),
               "joint_adult_action_gates_if_independent_before_recurrence":round(pos*neg,8)}


def source_worlds():
    for metric,central,low,high in (
        ("fleet_ge_90",.89,.05,14.23),("fleet_ge_80",6.12,.70,40.22),("fleet_ge_50",40.08,12.32,85.28),
        ("fleet_ge_25",72.98,38.37,97.25),("own_mobile_same_adult_ge_50",7.98,2.15,46.49),
        ("own_mobile_same_adult_ge_90",.0088,.0002,.7607),
        ("matched_single_ge_90",7.00,1.43,7.00),("matched_apps_ge_90",.28,.02,1.82),
        ("union_conditional_overlap_diagnostic_ge_90",62.33,34.21,82.75),
    ):
        yield {"source_event":metric,"central_percent":central,"range_low_percent":low,"range_high_percent":high}


def own_mobile_install_limit(case, year, estimates, hand_homes):
    if case == "high":
        scope=DATA["national_mobile_supply"]["high"].copy()
        scope["qualifying_u_s_mobile_households"]=hand_homes.get(min(year,max(hand_homes)),0)
        return round(prod(scope.values())*.15)
    if case == "base":
        eligible=estimates["base"]["strict_mobile_adults"]*.30
    else:
        eligibility={"central":.40,"channel_and_trust_downside":.22,"robotics_delay":.18}
        eligible=estimates["central"]["strict_mobile_adults"]*eligibility[case]
    return round(eligible*max(0,(year-2030)/6)**1.7)


def finance():
    annual,summaries,capacity,markets=[],[],[],[]
    mature={row["case"]:row for row in adoption()}
    agreed_high=HERE.parent/"E-133-household-robot-form"/"projections"/"depicted-high.csv"
    with agreed_high.open(newline="") as stream:
        hand_homes={int(r["calendar_year"]):int(r["us_active_households"]) for r in csv.DictReader(stream) if r["prices"]=="reference"}
    for label,offer in DATA["offers"].items():
        markets.append({"offer":label,"paid_unit":offer["unit"],"us_tam":offer["us_tam"],"us_sam":offer["us_sam"],
                        "launchable_non_us_sam":offer["export_sam"],"central_yearly_us_price":offer["annual_us_fee"],
                        "central_direct_yearly_service_cost":offer["annual_account_cost"],
                        "once_only_signup_and_activation_cost":offer["acquisition_and_onboarding_cost"],
                        "mechanical_us_sam_annual_receipts":offer["us_sam"]*offer["annual_us_fee"]})
        for name,c in DATA["cases"].items():
            launch=offer["launch"][name]
            years=launch-START+DATA["term"]["operating_years"]
            term={**DATA["term"],"operating_years":years,"first_year":START}
            new = [n if i+START>=launch else 0 for i,n in enumerate(offer["central_us_new"])]
            while len(new)<years:
                new.append(round(new[-1]*1.049))
            goal=offer["high_target"] if name=="high" else None
            proposed=plan_account_sales({**offer,"central_us_new":new[:years]},c,TARGET-START+1,active_target=goal)
            active=[0,0]
            admitted=[[],[]]
            date_rows=[]
            for i,demand in enumerate(zip(*proposed)):
                year=START+i
                enabled=year>=launch
                robot=year>=c["qualified_physical_installation"] and enabled
                limit=(offer["robotic_new_cap"] if robot else offer["manual_new_cap"]) if enabled else 0
                left=limit
                mobile_us_limit=own_mobile_install_limit(name,year,mature,hand_homes) if label=="own_mobile_link" else None
                for g,leads in enumerate(demand):
                    if g and year<launch+offer["export_open_year"]-1:
                        leads=0
                    if not robot and name=="robotics_delay":
                        leads*=1-offer["no_qualified_robotics_demand_loss"]
                    size=offer["us_sam"] if g==0 else offer["export_sam"]
                    if not g and mobile_us_limit is not None:
                        size=min(size,mobile_us_limit)
                    retained=round(active[g]*(1-c["churn"]))
                    count=min(round(leads),left,size-retained)
                    admitted[g].append(count)
                    left-=count
                    active[g]=retained+count
                date_rows.append({"offer":label,"case":name,"year":year,"open_for_qualified_scope":enabled,
                                  "physical_service_verified":robot,"commissioning_limit_global":limit,
                                  "qualified_mobile_hardware_bound_us_accounts":mobile_us_limit,
                                  "gross_requested_us":demand[0],"gross_requested_non_us":demand[1],
                                  "us_allowed":admitted[0][-1],"non_us_allowed":admitted[1][-1]})
            capacity.extend(date_rows)
            own_cash=npv=-offer["initial_investment"]*c["cost_multiplier"]
            peak=-own_cash
            physical_s,physical_new=offer["physical_cost_shares"]
            ledger=[]
            for j,(net,cap) in enumerate(zip(simulate(term,offer,c,*admitted),date_rows),1):
                savings=round(c["cost_multiplier"]*(physical_s*net["account_years"]*offer["annual_account_cost"]+
                    physical_new*(net["new_us_accounts"]+net["new_non_us_accounts"])*offer["acquisition_and_onboarding_cost"])) if cap["physical_service_verified"] else 0
                preopen=round(net["fixed_cash_opex"]*(1-term["pre_open_fixed_fraction"])) if not cap["open_for_qualified_scope"] else 0
                cash=net["cash_flow_before_tax_debt"]+savings+preopen
                own_cash+=cash
                npv+=cash/(1+term["discount_rate"])**j
                peak=max(peak,-own_cash)
                real={"offer":label,"case":name,**net,"physical_savings_only_when_qualified":savings,
                      "variable_cash_cost":net["variable_cash_cost"]-savings,"fixed_cash_opex":net["fixed_cash_opex"]-preopen,
                      "cash_flow_before_tax_debt":cash,"cumulative_cash_including_year_zero":round(own_cash),
                      "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv),
                      "qualified_operating_year":net["calendar_year"]-launch+1 if cap["open_for_qualified_scope"] else ""}
                ledger.append(real)
            annual.extend(ledger)
            year=ledger[TARGET-START]
            last=ledger[-1]
            market_data=mature.get(name,mature["central"])
            comparison_key={"two_role_subscription":"fleet_adults","embedded_two_role_bundle":"fleet_adults",
                            "own_mobile_link":"strict_mobile_adults","one_assistant_direct_routines":"single_adults"}.get(label)
            forecast_footprint=market_data[comparison_key] if comparison_key else None
            summaries.append({"offer":label,"case":name,"start_qualified":launch,"active_us_2036":year["us_active_end"],
                              "active_non_us_2036":year["non_us_active_end"],
                              "global_2036_revenue":year["revenue_us"]+year["revenue_non_us"],
                              "global_2036_cash_service_cost_and_capex":sum(year[k] for k in ("fixed_cash_opex","variable_cash_cost","ongoing_cash_capex")),
                              "cashflow_global_2036":year["cash_flow_before_tax_debt"],
                              "upfront_prep_cash":round(offer["initial_investment"]*c["cost_multiplier"]),
                              "cash_peak_requirement":last["peak_cash_deficit"],"ten_operating_year_npv":last["npv_including_year_zero"],
                              "high_target":goal,"high_shortfall":max(0,goal-year["us_active_end"]) if goal else "",
                              "comparison_qualified_u_s_adults":forecast_footprint,
                              "vendor_share_of_comparison_frame":round(year["us_active_end"]/forecast_footprint,6) if forecast_footprint else ""})
    return {"annual":annual,"paid_summary":summaries,"capacity_and_release":capacity,"markets":markets}


def public_funding():
    program=DATA["funded_inclusion"]
    rows,summary=[],[]
    for name,data in program["scenario"].items():
        launch,ramp,churn,activation,continues,cost,regional_share,high_target=data
        original=list(program["ramp_us_original_new_offers"])
        years=launch-START+10
        while len(original)<years:
            original.append(round(original[-1]*1.025))
        original=[n if START+i>=launch else 0 for i,n in enumerate(original[:years])]
        if high_target:
            expected=sum(count*activation*continues*(1-churn)**(TARGET-START-i) for i,count in enumerate(original[:TARGET-START+1]))
            ramp=high_target/expected
        data=DATA["cases"][name]
        active=unexpired_invitations=ever_offered=0
        total=npv=program["setup_total"]*cost
        ledger=[]
        for idx,offered in enumerate(original):
            year=START+idx
            qualified=year>=data["qualified_physical_installation"] and year>=launch
            capacity=program["physical_certified_cap_new_offers" if qualified else "mechanical_manual_cap_new_offers"]
            retained=round(unexpired_invitations*(1-churn))
            appointments=min(round(offered*ramp),capacity,program["us_eligibility_estimate"]-ever_offered)
            ever_offered+=appointments
            prior_active=active
            unexpired_invitations=retained+appointments
            act=round(appointments*activation)
            qualified_now=round(act*continues)
            active=round(active*(1-churn))+qualified_now
            fixed=program["first_full_fixed_public_cost"]*(1.045**max(0,year-launch))*(1 if year>=launch else .28)
            activation_price=program["new_equipment_activation"]*(.78 if qualified else 1.)
            outlay=cost*(fixed+activation_price*act+program["new_enrollment_review"]*appointments+
                         .5*(prior_active+active)*program["support_annual_beneficiary"]+
                         unexpired_invitations*program["offered_annual_access_coverage"])
            npv+=outlay/(1+DATA["term"]["discount_rate"])**(idx+1)
            total+=outlay
            authority=round(outlay*1.12)
            region=round(authority*regional_share)
            ledger.append({"case":name,"year":year,"qualified_operating_year":year-launch+1 if year>=launch else "",
                           "us_new_original_adult_offers":appointments,"open_supported_access":unexpired_invitations,
                           "cumulative_original_adults_ever_offered":ever_offered,
                           "accepted_hardware_or_setup":act,"actually_new_qualified_adults":qualified_now,
                           "eligible_active_adults":active,"outlay":round(outlay),
                           "authority_including_reserve":authority,"regional_or_state_funding":region,
                           "federal_or_other_funding":authority-region,"present_cost_with_initial":round(npv),
                           "cumulative_funded_cost_with_initial":round(total),"physical_installation_qualified":qualified})
        focus=ledger[TARGET-START]
        rows.extend(ledger)
        summary.append({**focus,"launch":launch,"high_qualified_target_if_applicable":high_target or "",
                        "remaining_high_adults_needed":max(0,high_target-focus["eligible_active_adults"]) if high_target else "",
                        "ten_year_outlay_including_preparation":ledger[-1]["cumulative_funded_cost_with_initial"],
                        "ten_year_present_cost":ledger[-1]["present_cost_with_initial"]})
    return {"public_annual":rows,"public_summary":summary}


def measurement_size():
    z=NormalDist().inv_cdf(.95)
    for population,threshold in ((.92,.90),(.925,.90),(.94,.90),(.82,.80)):
        for design in (1.,1.8,2.5):
            n=ceil(design*z*z*population*(1-population)/(population-threshold)**2)
            yield {"observed_qualified_proxy":population,"score_floor":threshold,"design_effect":design,
                   "at_least_original_observations_before_inaccessibility":n,"required_invitations_at_65_percent_effective_use":ceil(n/.65)}


def independent_cost():
    for label,units,price in (
        ("field design, authority protocol and pilot studies",1,380000),
        ("probability frame draws, list checks and group quarters supplements",24000,20),
        ("original first survey and diary recruitment",24000,75),
        ("random enhanced in person or phone nonresponse followup",5700,143),
        ("random household or facility evidence audits",8500,201),
        ("direct downstream review, alternative arms and independent validation",6000,104),
        ("devices, test switch and adapters lent for independent capture",1600,134),
        ("participation support, translation and accommodation",1,495000),
        ("survey inference, published data protection and settlement by September 2038",1,740000),
    ):
        yield {"line":label,"units":units,"unit_cost_real_2026":price,"cost":units*price}


def main():
    generated={**examples(),**run(),**finance(),**public_funding(),"national_adoption":list(adoption()),
               "national_high_backcast":list(backcast()),"census_denominator_sensitivity":list(census_sensitivity()),
               "architecture_overlap":list(ceiling_overlap()),"historical_analog_fit":list(historical()),
               "original_chain_sizing":list(reliability()),"source_forecast":list(source_worlds()),
               "national_survey_sizing":list(measurement_size()),"independent_audit_budgets":list(independent_cost())}
    for name,rows in generated.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
