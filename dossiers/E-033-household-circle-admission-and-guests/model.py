"""Replay E-033 original-household gates, deployment and business assumptions."""

import csv
import json
from math import ceil, comb, prod
from pathlib import Path
from statistics import NormalDist
import sys

from benchmark import replay, restore_examples
from reach import national_replay

HERE=Path(__file__).resolve().parent
OUT=HERE/"projections"
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

DATA=json.loads((HERE/"assumptions.json").read_text())
TARGET=DATA["target_year"]
START=DATA["earliest_cash_year"]

with (OUT/"census_pums_2024.csv").open(newline="") as stat:
    CENSUS=next(csv.DictReader(stat))

ADULT_HOMES=round(DATA["projected_all_homes"]*float(CENSUS["share_2_plus_adults"]))


def national_use():
    for case,gates in DATA["gate_national"].items():
        stock,bona,guests,trust=gates
        channel,permissions={"base":(.68,.67),"central":(.84,.80),"high":(.97,.93)}[case]
        volume=prod(gates)
        yield {"case":case,"all_projected_occupied_homes":DATA["projected_all_homes"],"all_homes_with_two_or_more_adults":ADULT_HOMES,
               "reachable_equipment_or_partner_channel":channel,"adult_scope_completion_given_channel":permissions,
               "retained_enabled_given_channel_and_completion":round(stock/(channel*permissions),8),
               "active_installed_scope_stock_share":stock,"active_installed_homes":round(stock*ADULT_HOMES),
               "actual_admission_or_refusal_given_stock_this_quarter":bona,
               "four_actual_guest_days_given_membership_decision":guests,"independent_scope_and_two_adults_given_use":trust,
               "quarterly_same_home_share":round(volume,9),"same_home_verified_both_quarterly":round(volume*ADULT_HOMES),
               "hypothetical_matched_majority_share":round(prod(DATA["alternate_national"][case]),9)}


def national_scale():
    high=next(r for r in national_use() if r["case"]=="high")
    target=high["active_installed_homes"]
    last=0
    for year,fraction in ((2030,.042),(2032,.17),(2034,.52),(2036,1.0)):
        goal=round(target*fraction)
        old=round(last*.92**2)
        yield {"checkpoint":year,"target_active_compatible_households":goal,"retained_from_prior_checkpoint":old,
               "new_qualifying_installs_per_year_in_period":ceil((goal-old)/(1+.92))}
        last=goal


def measurement_need():
    for row in national_use():
        reach=row["same_home_verified_both_quarterly"]
        for goal in (.10,.15,.20,.25,.50):
            presence=row["active_installed_scope_stock_share"]
            visits=row["four_actual_guest_days_given_membership_decision"]
            actual=row["independent_scope_and_two_adults_given_use"]
            yield {"case":row["case"],"target_share":goal,"needed_admission_or_refusal_fraction_each_quarter":round(goal/(presence*visits*actual),8),
                   "can_ever_reach_at_current_other_gates":goal<=presence*visits*actual,
                   "minimum_distinct_guest_days_in_modeled_quarter":reach*4,
                   "minimum_independent_admissions_or_refusals_in_modeled_quarter":reach}


def vote_latency():
    for people in range(2,7):
        for on_time in (.80,.90,.95,.97):
            unanimous=on_time**people
            threshold=people//2+1
            majority=sum(comb(people,k)*on_time**k*(1-on_time)**(people-k) for k in range(threshold,people+1))
            yield {"original_adults":people,"timely_yes_given_all_nominally_favorable":on_time,
                   "independent_unanimous_probability":round(unanimous,8),"independent_strict_majority_probability":round(majority,8),
                   "joint_probability_lower_bound_without_independence":round(max(0,people*on_time-people+1),8),
                   "joint_probability_upper_bound_without_independence":on_time,
                   "unanimous_with_one_durable_substantive_veto":0}


def field_enrolment_sensitivity():
    enrolled, minimum=15,12
    for per_home in (.45,.60,.75,.80,.90):
        pass_count=sum(comb(enrolled,k)*per_home**k*(1-per_home)**(enrolled-k) for k in range(minimum,enrolled+1))
        yield {"original_homes":enrolled,"required_same_home_uses":minimum,
               "assumed_independent_same_home_chance_in_preselected_field_group":per_home,
               "chance_of_at_least_twelve_only":round(pass_count,8)}


def evidence_budget():
    for stage,item,units,price in (
        ("field","preregister qualification, adjudication and privacy review",1,48000),
        ("field","original access and compensated participant time",24,1400),
        ("field","independent providers, field partnership and evidence custody",2,36000),
        ("field","scope, physical readback and interoperability visits",110,370),
        ("field","installed outage and accessibility exercises",30,560),
        ("national","original address draw and eligibility recontact",19000,78),
        ("national","independent household hold, visit, access and privacy audit",6100,205),
        ("national","translations, alternatives and protected provider access agreements",1,330000),
        ("national","weight model, replay and publication through September 2038",1,580000),
    ):
        yield {"stage":stage,"item":item,"quantity":units,"real_2026_dollar_per":price,"cost":units*price}


def sample_arithmetic():
    z=NormalDist().inv_cdf(.95)
    for share in (.11,.12,.15,.19):
        for effect in (1.,1.8,2.6):
            n=ceil(effect*z*z*share*(1-share)/(share-.10)**2)
            yield {"observed_share":share,"hypothetical_design_effect":effect,"original_eligible_observations_simple":n,
                   "occupied_address_invites_at_50_percent_usable":ceil(n/(.5*float(CENSUS["share_2_plus_adults"])))}


def source_probabilities():
    for event,estimate,low,high in (
        ("exact_unanimous_paid_recurring",61.40,28.73,84.94),("exact_unanimous_interoperable",23.95,5.17,56.06),
        ("exact_unanimous_and_ten_percent_household_reach",28.86,7.47,62.01),("guest_only",97.70,90.00,99.70),
        ("ordered_alternative_when_exact_absent",35.90,None,None),("unanimous_share_of_ordered_union",63.11,32.96,85.33),
    ):
        yield {"source_event":event,"central_percent":estimate,"range_low_percent":low,"range_high_percent":high}


def finance():
    markets,admissions,all_cash,summary=[],[],[],[]
    national={r["case"]:r for r in national_use()}
    for name,offer in DATA["offers"].items():
        tam=ADULT_HOMES if offer["us_tam"]=="eligible_households" else offer["us_tam"]
        markets.append({"offer":name,"paid_unit":offer["unit"],"u_s_tam":tam,"u_s_sam":offer["us_sam"],"launchable_non_us_sam":offer["export_sam"],
                        "annual_us_unit_price":offer["annual_us_fee"],"annual_service_cost_per_account_before_robotics":offer["annual_account_cost"],
                        "once_only_customer_activation":offer["acquisition_and_onboarding_cost"],
                        "mechanical_american_sam_receipts_at_list_price":offer["us_sam"]*offer["annual_us_fee"]})
        for case,risk in DATA["cases"].items():
            opened=offer["launch"][case]
            term={**DATA["term"],"operating_years":opened-START+10,"first_year":START}
            original=[n if i+START>=opened else 0 for i,n in enumerate(offer["central_us_new"])]
            while len(original)<term["operating_years"]:
                original.append(round(original[-1]*1.048))
            target=offer["high_contract_target"] if case=="high" else None
            requested=plan_account_sales({**offer,"central_us_new":original[:term["operating_years"]]},
                                         risk,TARGET-START+1,active_target=target)
            active=[0,0]
            accepted=[[],[]]
            caps=[]
            for i,desired in enumerate(zip(*requested)):
                year=START+i
                released=year>=opened
                robotic=year>=risk["verified_robotics"] and released
                install_cap=(offer["qualified_automation_commissioning_cap"] if robotic else offer["human_annual_commissioning_cap"]) if released else 0
                remaining=install_cap
                for g,n in enumerate(desired):
                    if g and year<opened+offer["export_open_year"]-1:
                        n=0
                    if case=="robotics_delay" and not robotic:
                        n*=1-offer["no_robotics_new_client_reduction"]
                    held=round(active[g]*(1-risk["churn"]))
                    market=offer["us_sam"] if not g else offer["export_sam"]
                    count=min(round(n),market-held,remaining)
                    active[g]=held+count
                    accepted[g].append(count)
                    remaining-=count
                caps.append({"offer":name,"case":case,"calendar_year":year,"release_gate_assumed":released,"physical_automation_matches_scope":robotic,
                             "global_activation_cap":install_cap,"annual_requested_us":desired[0],"annual_requested_non_us":desired[1],
                             "accepted_us":accepted[0][-1],"accepted_non_us":accepted[1][-1]})
            a=ledger(name,case,offer,risk,term,opened,caps,accepted)
            all_cash.extend(a)
            admissions.extend(caps)
            now=a[TARGET-START]
            terminal=a[-1]
            compare=national.get(case,national["central"])
            paired_scope=compare["quarterly_same_home_share"]/compare["active_installed_scope_stock_share"]
            joined=round(now["us_active_end"]*paired_scope) if name in {"unanimous_home_circle","interoperable_oem_circle"} else ""
            summary.append({"offer":name,"case":case,"qualified_launch":opened,"active_us_2036":now["us_active_end"],
                            "active_non_us_2036":now["non_us_active_end"],"expected_us_same_home_verified_quarter_if_ramp_delivered":joined,
                            "global_receipts_2036":now["revenue_us"]+now["revenue_non_us"],
                            "global_service_cost_and_capex_2036":sum(now[k] for k in ("fixed_cash_opex","variable_cash_cost","ongoing_cash_capex")),
                            "early_investment_2026_dollars":round(offer["initial_investment"]*risk["cost_multiplier"]),
                            "peak_required_capital":terminal["peak_cash_deficit"],"ten_operating_year_npv":terminal["npv_including_year_zero"],
                            "high_contract_target":target,"high_volume_shortfall":max(0,target-now["us_active_end"]) if target else ""})
    return {"markets":markets,"operating_case_summary":summary,"annual":all_cash,"admissions":admissions}


def ledger(name,case,offer,risk,term,opened,caps,accepted):
    model=simulate(term,offer,risk,*accepted)
    running=npv=-offer["initial_investment"]*risk["cost_multiplier"]
    peak=-running
    fixed_part,new_part=offer["affected_physical_cost_shares"]
    out=[]
    for j,(r,c) in enumerate(zip(model,caps),1):
        saving=0
        if c["physical_automation_matches_scope"]:
            saving=round(risk["cost_multiplier"]*(
                r["account_years"]*offer["annual_account_cost"]*fixed_part
                +(r["new_us_accounts"]+r["new_non_us_accounts"])*offer["acquisition_and_onboarding_cost"]*new_part))
        prep_shift=round(r["fixed_cash_opex"]*(1-term["pre_open_opex_fraction"])) if not c["release_gate_assumed"] else 0
        adjusted=r["cash_flow_before_tax_debt"]+saving+prep_shift
        running+=adjusted
        npv+=adjusted/(1+term["discount_rate"])**j
        peak=max(peak,-running)
        out.append({"offer":name,"case":case,**r,"qualified_operating_year":r["calendar_year"]-opened+1 if r["calendar_year"]>=opened else "",
                    "variable_cash_cost":r["variable_cash_cost"]-saving,"fixed_cash_opex":r["fixed_cash_opex"]-prep_shift,
                    "robotics_savings_after_confirmation":saving,"cash_flow_before_tax_debt":adjusted,
                    "cumulative_cash_including_year_zero":round(running),"peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)})
    return out


def funded_support():
    program=DATA["funded_assistance"]
    all_years,summary=[],[]
    for case,status in program["scenario"].items():
        launch,demand,churn,activation,cost,cofund=status
        numbers=program["annual_invitations"].copy()
        horizon=launch-START+10
        while len(numbers)<horizon:
            numbers.append(round(numbers[-1]*1.03))
        before=program["setup"]*cost
        total=npv=before
        active=original_homes=0
        annual=[]
        for i,planned in enumerate(numbers[:horizon]):
            year=START+i
            released=year>=launch
            physical=released and year>=DATA["cases"][case]["verified_robotics"]
            cap=program["automated_annual_enrolment_cap"] if physical else program["human_annual_enrolment_cap"]
            invites=min(cap,round(planned*demand),program["eligible_cap"]-original_homes) if released else 0
            original_homes+=invites
            qualifying=round(invites*activation)
            retained=round(active*(1-churn))
            old=active
            active=retained+qualifying
            fixed=program["annual_fixed"]*(1.05**max(0,year-launch))*(1 if released else .30)
            commissions=program["enrolment_cost"]*(.80 if physical else 1.)
            cash=cost*(fixed+invites*commissions+(old+active)/2*program["per_active_annual"])
            authority=round(cash*1.12)
            state=round(authority*cofund)
            total+=cash
            npv+=cash/(1+DATA["term"]["discount_rate"])**(i+1)
            annual.append({"scenario":case,"year":year,"qualified_operating_year":year-launch+1 if released else "",
                          "distinct_first_offers":invites,"original_ever_offered":original_homes,"new_verified_supported_use":qualifying,
                          "active_supported_homes":active,"outlays":round(cash),"budget_authority_including_12pct_reserve":authority,
                          "state_or_pooled_buyer_funding":state,"other_required_appropriations":authority-state,
                          "cumulative_outlays_with_prep":round(total),"present_cost":round(npv),"local_tasks_automation_qualified":physical})
        all_years.extend(annual)
        summary.append({**annual[TARGET-START],"ten_year_outlay_with_prep":annual[-1]["cumulative_outlays_with_prep"],
                        "ten_year_pv_with_prep":annual[-1]["present_cost"]})
    return {"public_annual":all_years,"public_summary":summary}


def main():
    output={**replay(),**national_replay(),**finance(),**funded_support(),
            "full_period_requalification":list(restore_examples()),
            "national_adoption":list(national_use()),"adoption_high_backcast":list(national_scale()),
            "membership_frequency_and_usage":list(measurement_need()),"consent_sizing":list(vote_latency()),
            "field_enrolment_sensitivity":list(field_enrolment_sensitivity()),
            "independent_audit_budget":list(evidence_budget()),"survey_planning":list(sample_arithmetic()),
            "source_event_forecasts":list(source_probabilities())}
    for key,rows in output.items():
        write_rows(OUT/(key+".csv"),rows)


if __name__=="__main__":
    main()
