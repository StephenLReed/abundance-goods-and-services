"""Replay E-046 outcomes, original-household adoption, delivery and business cases."""

import csv
import json
import sys
from math import ceil, prod, sqrt
from pathlib import Path
from statistics import NormalDist

from operation import fixtures
from household_reach import survey

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P=json.loads((HERE/"assumptions.json").read_text())
START,TARGET=P["start"],P["target"]


def households():
    with (HERE/"source_inputs.csv").open() as f:
        rows=list(csv.DictReader(f))
    x=[int(r["value"]) for r in rows]
    center=P["household_reconstruction"]
    central=("central",center["eligible_age_5_fraction_in_under_6_only_own_child_households"],
             center["eligible_age_fraction_in_related_no_own"],center["incremental_eligible_unrelated_child_households"],
             center["household_per_school_age_child_change_factor"])
    for case,age,relative,other,diffusion in (("lower",.15,.65,80000,.97),central,("upper",.28,.89,400000,1.03)):
        approximate=sum(x[:4])+sum(x[4:6])*age+sum(x[6:8])*relative+other
        scale=x[9]/x[8]*diffusion
        yield {"denominator_case":case,"acs_2024_own_child_6_to_17_stock":sum(x[:4]),
               "acs_2024_own_under_6_only_stock":sum(x[4:6]),"inclusion_fraction_in_under_6_only_stock":age,
               "acs_2024_related_but_no_own_under_18_stock":sum(x[6:8]),"inclusion_fraction_in_related_but_no_own":relative,
               "additional_unrelated_eligible_households":other,"population_scale_5_to_17_2024_to_2036":round(x[9]/x[8],8),
               "structural_household_per_child_factor":diffusion,
               "u_s_eligible_households_2036":round(approximate*scale)}


def national(denominator):
    plans, by_age=[],[]
    for case, strata in P["national"].items():
        totals=[0.,0.,0.]
        for age,a in strata.items():
            weight=P["cohort_share_younger"] if age=="5–12" else 1-P["cohort_share_younger"]
            any_verified=prod(a[k] for k in ("current_willing_scope","qualified_path_operable","enough_elected_opportunities",
                                           "cadence_and_person_verification"))
            fleet=any_verified*a["strict_fleet_conditional"]
            dual=fleet*a["independent_dual_context_conditional_fleet"]
            by_age.append({"case":case,"index_age":age,"modeled_original_household_weight":weight,**a,
                           "any_qualifying_rate":round(any_verified,9),"fleet_rate":round(fleet,9),"fleet_dual_context_rate":round(dual,9)})
            totals=[n+weight*q for n,q in zip(totals,(any_verified,fleet,dual))]
        plans.append({"scenario":case,"u_s_original_eligible_households":denominator,
                      "any_exact_rate":round(totals[0],9),"strict_fleet_rate":round(totals[1],9),"strict_dual_context_rate":round(totals[2],9),
                      "any_exact_households":round(totals[0]*denominator),"strict_fleet_households":round(totals[1]*denominator),
                      "strict_dual_context_households":round(totals[2]*denominator)})
    return plans,by_age


def reliability():
    for description,carriage,live,correct in (
        ("source_ordinary_chain",.92,.96,.97),("source_better_chain",.98,.995,.98),
        ("source_three_99_percent_stages",.99,.99,.99),("severe_indoor_positioning",.98,.99,.88)
    ):
        yield {"scope":description,"child_device_linkage":carriage,"live_given_linkage":live,"accurate_given_both":correct,
               "original_first_attempt_completion":round(carriage*live*correct,8),
               "child_linkage_needed_for_90_percent_at_other_given_rates":round(.90/(live*correct),8)}


def independent_routes():
    for common in (0.,.02,.05,.075,.10):
        residual=(.10-common)/(1-common)
        both_failed=common+(1-common)*residual**2
        yield {"marginal_success_each":.90,"shared_failure_probability":common,"residual_failure_each_if_no_shared_fault":round(residual,7),
               "one_or_more_success_before_timing_gate":round(1-both_failed,7),"correlated_joint_failure":round(both_failed,7)}


def high_backcast(high):
    for retained in (.65,.80,.90):
        prior=0
        for year,fraction in ((2030,.115),(2032,.29),(2034,.59),(2036,1.0)):
            original=round(high["strict_fleet_households"]*fraction)
            annual=ceil((original-prior*retained**2)/(1+retained))
            for existing in (.62,.78,.90):
                initial_purpose_built=ceil(annual*(1-existing)*1.24)
                replacing=ceil(original*(1-existing)*1.24*.12)
                yield {"annual_original_household_retention":retained,"year":year,"same_dyad_qualified_strict_households":original,
                       "annual_new_or_requalified_intakes":annual,"share_new_and_stock_using_existing_compatible_equipment":existing,
                       "purpose_built_new_unit_intake_for_illustration":initial_purpose_built,"purpose_built_replacement_units":replacing,
                       "annual_purpose_built_unit_total":initial_purpose_built+replacing,
                       "minimum_successful_original_days_per_quarter":original*6}
            prior=original


def source_forecast():
    for k,lo,c,hi in (
        ("at_least_one_qualified_offering",94,98.4,99.8),("one_quarter_any_tech",67.68,88.56,98.0036),
        ("one_quarter_strict_fleet",14.8896,46.0512,78.40288),("majority_strict_fleet",2.23344,15.196896,49.393814),
        ("majority_any_tech",27.072,62.8776,88.20324),("quarter_strict_dual_context",6.70032,30.854304,67.426477),
        ("ordered_standalone_after_fleet_absent",45.399744,39.958272,19.208706),("strict_share_of_ordered",24.696902,53.542010,80.321285),
    ):
        yield {"event":k,"source_restricted_percent":lo,"source_central_percent":c,"source_rapid_percent":hi}


def size():
    z=NormalDist().inv_cdf(.95)
    for limit,scopes in ((.25,(.26,.275,.30)),(.50,(.51,.525,.55))):
        for v in scopes:
            for deff in (1.0,1.6,2.2):
                n=ceil(deff*z*z*v*(1-v)/(v-limit)**2)
                yield {"fixed_prevalence_floor":limit,"illustrative_verified_point":v,"design_effect":deff,
                       "approximate_usable_eligible_households":n,"invites_of_eligible_at_60_percent_effective_rate":ceil(n/.60)}


def study_budget():
    for stage,item,n,cost in (
        ("field","provider intake across ordinary sites and verified protocol",1,252000),
        ("field","families with matched approved use across two phases",216,2360),
        ("field","independent child or zone outcome and original positives or negatives",4320,58),
        ("field","independent privacy, lineage and authority sentinel tests",2,168000),
        ("national","draw and screen original addresses and qualifying households",150000,29),
        ("national","eligible original family interviews with no device and opt-out",24400,56),
        ("national","verification and custody/change followup or local independent witnesses",10400,132),
        ("national","probability design, subgroup estimation, translations and deidentification",1,716000),
    ):
        yield {"program":stage,"activity":item,"units":n,"real_2026_cost":cost,"outlay":n*cost}


def admit(o,c,launch,demand):
    h=o["hardware"]
    us=exports=0
    plans=[[],[]]
    capacity=[]
    for i,(u,e) in enumerate(zip(*demand)):
        year=START+i
        opened=year>=launch
        robot=opened and year>=c["robotics_ready"]
        base_cap=o["automated_supported_intakes" if robot else "manually_supported_intakes"] if opened else 0
        retained=[round(x*(1-c["churn"])) for x in (us,exports)]
        g_units=replacements=0
        if h and opened:
            g_units=int(h["factory_qualified_units_before_yield" if robot else "factory_manual_good_units_before_yield"]*c["hardware_yield"])
            replacements=ceil((us+exports)*h["replacement_fraction_annual_of_opening_devices"]*h["new_units_per_new_account"])
            assert replacements <= g_units,(year,replacements,g_units)
            unit_cap=int((g_units-replacements)/h["new_units_per_new_account"])
            base_cap=min(base_cap,unit_cap)
        accepted_us=min(u,base_cap,o["us_sam"]-retained[0]) if opened else 0
        accepted_export=min(e,base_cap-accepted_us,o["export_sam"]-retained[1]) if opened else 0
        us,exports=retained[0]+accepted_us,retained[1]+accepted_export
        plans[0].append(accepted_us)
        plans[1].append(accepted_export)
        new_units=round((accepted_us+accepted_export)*h["new_units_per_new_account"]) if h else 0
        capacity.append({"year":year,"qualified_service_offers":opened,"qualifying_physical_automation":robot,
                         "ceiling_after_site_staff_and_hardware":base_cap,"u_s_intakes_accepted":accepted_us,"export_intakes_accepted":accepted_export,
                         "post_yield_factory_units":g_units,"new_install_units":new_units,"reserved_replacement_units":replacements})
    return plans,capacity


def cash(term,o,c,plans,caps,launch):
    initial=o["initial_investment"]*c["cost_multiplier"]
    total=npv=-initial
    peak=initial
    working_before=0
    h=o["hardware"]
    for r,cap in zip(simulate(term,o,c,*plans),caps):
        robot=cap["qualifying_physical_automation"]
        count=r["new_us_accounts"]+r["new_non_us_accounts"]
        weight=c["cost_multiplier"]
        onboard_savings=count*o["acquisition_and_onboarding_cost"]*weight*o["physical_intake_share"]*.48 if robot else 0
        gross_hw=hw_cost=0
        if h:
            gross_hw=(r["new_us_accounts"]+o["export_price_fraction"]*r["new_non_us_accounts"])*h["new_units_per_new_account"]*h["u_s_unit_price"]*c["price_multiplier"]
            delivered=cap["new_install_units"]+cap["reserved_replacement_units"]
            fulfill=h["manual_physical_fulfillment_cost"]*(1-h["automation_fraction_of_fulfillment_cost"] if robot else 1)
            hw_cost=delivered*(h["unit_manufacturing_cost"]/c["hardware_yield"]+fulfill)*weight
        cut=(1-P["prelaunch_burn_fraction"])*r["fixed_cash_opex"] if not cap["qualified_service_offers"] else 0
        work=gross_hw*P["working_capital_fraction_of_revenue"]
        period=r["cash_flow_before_tax_debt"]+onboard_savings+gross_hw-hw_cost+cut-(work-working_before)
        working_before=work
        total+=period
        npv+=period/(1+P["discount_rate"])**r["operating_year"]
        peak=max(peak,-total)
        yield {**r,"qualified_year":r["calendar_year"]-launch+1 if cap["qualified_service_offers"] else "",
               "hardware_receipts":round(gross_hw),"manufactured_units_fulfillment_and_replacements_cost":round(hw_cost),
               "onboarding_physical_savings_after_readiness":round(onboard_savings),
               "fixed_cash_opex":round(r["fixed_cash_opex"]-cut),"ending_working_capital":r["ending_working_capital"]+round(work),
               "cash_flow_before_tax_debt":round(period),"cumulative_cash_including_year_zero":round(total),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def operators():
    summaries,annual,capacity,markets=[],[],[],[]
    for name,o in P["offers"].items():
        markets.append({"offer":name,**{k:o[k] for k in ("unit","us_tam","us_sam","export_sam","annual_us_fee","annual_account_cost","acquisition_and_onboarding_cost")},
                        "u_s_annual_tam_at_list":o["us_tam"]*o["annual_us_fee"]})
        for case,c in P["cases"].items():
            launch=o["launch"]+c["delay"]
            length=launch-START+P["operating_years"]
            term={"first_year":START,"operating_years":length,"discount_rate":P["discount_rate"],"working_capital_fraction_of_revenue":P["working_capital_fraction_of_revenue"]}
            high=o["high_active_us"] if case=="high" else None
            plan=dict(o,central_us_new=[n if START+i>=launch else 0 for i,n in enumerate(o["central_us_new"][:length])],
                      export_open_year=launch-START+o["export_open_year"])
            wanted=plan_account_sales(plan,c,TARGET-START+1,active_target=high)
            cohorts,caps=admit(o,c,launch,wanted)
            computed=[{"offer":name,"case":case,**rr} for rr in cash(term,o,c,cohorts,caps,launch)]
            annual.extend(computed)
            capacity.extend({"offer":name,"case":case,**rr} for rr in caps)
            r=computed[TARGET-START]
            idx={"base":0,"central":1,"high":2,"privacy_and_procurement_downside":0,"robotics_delayed_to_2041":1}[case]
            strict=o["per_account_strict_use"]
            broad=o["per_account_any_use"]
            summaries.append({"offer":name,"case":case,"first_qualified_deployment":launch,"u_s_2036_active_units":r["us_active_end"],"export_2036_active_units":r["non_us_active_end"],
                              "modeled_strict_verified_households_pre_overlap":round(r["us_active_end"]*strict[idx]) if strict else "",
                              "modeled_any_verified_households_pre_overlap":round(r["us_active_end"]*broad[idx]) if broad else "",
                              "global_2036_receipts":sum(r[k] for k in ("revenue_us","revenue_non_us","hardware_receipts")),
                              "global_2036_cost":sum(r[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex","manufactured_units_fulfillment_and_replacements_cost"))-r["onboarding_physical_savings_after_readiness"],
                              "global_2036_operating_cash":r["cash_flow_before_tax_debt"],
                              "year_zero_prep":round(o["initial_investment"]*c["cost_multiplier"]),"peak_cash_required":computed[-1]["peak_cash_deficit"],
                              "ten_year_npv_with_prep":computed[-1]["npv_including_year_zero"],
                              "high_target":high or "","high_shortfall_if_any":max(0,high-r["us_active_end"]) if high else ""})
    return {"operators_2036":summaries,"cash_and_cohorts":annual,"delivery_capacity":capacity,"markets":markets}


def distinct_coverage(high,financials):
    for scenario, expected in (("any",high["any_exact_households"]),("strict",high["strict_fleet_households"])):
        field="modeled_"+scenario+"_verified_households_pre_overlap"
        imp=[r[field] for r in financials if r["case"]=="high" and r[field]!=""]
        biggest=max(imp)
        for duplicates in (0.,.15,.35):
            coverage=biggest+round((sum(imp)-biggest)*(1-duplicates))
            yield {"scope":scenario,"high_national_original_households":expected,"additional_offers_assumed_fraction_duplicate":duplicates,
                   "distinct_households_across_modeled_offers":coverage,"unique_households_to_supply_from_other_offers":max(0,expected-coverage)}


def main():
    denominators=list(households())
    plans, by_age=national(denominators[1]["u_s_eligible_households_2036"])
    financing=operators()
    output={**fixtures(),**financing,**survey(plans),"national_household_denominator":denominators,"national_adoption":plans,"adoption_by_age":by_age,
            "original_source_forecast":list(source_forecast()),"first_attempt_reliability":list(reliability()),
            "shared_failure_stress":list(independent_routes()),"series_high_backcast":list(high_backcast(plans[-1])),
            "market_diversification":list(distinct_coverage(plans[-1],financing["operators_2036"])),
            "sample_sizing":list(size()),"study_budget":list(study_budget())}
    for name,rows in output.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
