"""Replay E-045 claims, public ascertainment costs and adjacent commercial services."""

import json
import sys
from math import ceil
from pathlib import Path

from adjudication import fixtures
from monitoring import REGIONS, assessment_examples, coverage_replay

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE/"assumptions.json").read_text())
START, YEAR = P["start_calendar_year"], P["snapshot_year"]


def source_chances():
    for case, positive in (("restricted",.000875),("central",.06),("rapid",1.0368)):
        yield {"source_scenario":case,"positive_counterexample_probability_percent":positive,
               "complement_absence_probability_percent":round(100-positive,6),"canon_target_qualifying_verified_uploads":0}


def funded_budget(p, case, year, share, positions=None, reviews=None):
    human_fixed = p["human_technical_fte"] * p["salary_per_fte"]
    physical = p["secure_equipment_and_handling_per_year"]
    robotic = year >= case["robotic_ready"]
    if robotic:
        physical *= 1 - p["max_automation_fraction"]
    desired = round(case["target_partners"] * p["partner_fraction"] * share)
    subscribed = desired if positions is None else positions
    incoming = ceil(p["issue_intensity"] * subscribed + 35 * share)
    requested = ceil(case["dossiers_full_review"] * p["partner_fraction"] * share)
    maximum = round(p["potential_full_cases"] * min(1.4, .38+.72*share))
    paid_reviews = min(requested,maximum) if reviews is None else reviews
    verification = p["trigger_emergency_reserve"] if case["independent_replication_review"] and year==YEAR else 0
    components = {"qualified_current_partners":subscribed,"screened_inquiries":incoming,"target_full_technical_reviews":requested,
                  "funded_full_technical_review_capacity":paid_reviews,"labor_cost":round(human_fixed*case["cost"]),
                  "other_fixed_operating_cost":round(p["fixed_core"]*case["cost"]),
                  "cost_physical_equipment_and_custody":round(physical*case["cost"]),
                  "variable_partner_reporting_cost":round(subscribed*p["cost_per_partner"]*case["cost"]),
                  "variable_screening_cost":round(incoming*p["cost_per_screen"]*case["cost"]),
                  "variable_independent_review_cost":round(paid_reviews*p["cost_per_full_case"]*case["cost"]),
                  "extra_independent_audit_and_replication_budget":round(verification*case["cost"])}
    return desired, sum(v for k,v in components.items() if "cost" in k or k.endswith("budget")), components


def institutions():
    annual, summary = [], []
    for offer, p in P["institutions"].items():
        for key, case in P["institution_cases"].items():
            initial = round(p["first_year_capex"] * case["cost"])
            cumulative = npv = -initial
            peak = initial
            for y in range(1,P["operating_years"]+1):
                yr = p["first_year"] + y - 1
                fraction = min(1.20,(y/(1+YEAR-p["first_year"])) ** 1.36)
                desired, planned, plan = funded_budget(p,case,yr,fraction)
                reserve = plan["extra_independent_audit_and_replication_budget"] if case.get("reserve_fully_separately_funded") else 0
                budget = round((planned-reserve)*case["fundable_fraction"])+reserve
                floor = sum(plan[k] for k in ("labor_cost","other_fixed_operating_cost","cost_physical_equipment_and_custody",
                                             "extra_independent_audit_and_replication_budget"))
                repair = max(0,budget-floor)
                selected = min(plan["funded_full_technical_review_capacity"],int(repair/(p["cost_per_full_case"]*case["cost"])))
                repair -= round(selected*p["cost_per_full_case"]*case["cost"])
                repair -= round(ceil(35 * fraction) * p["cost_per_screen"]*case["cost"])
                delivered = min(desired, int(max(0,repair)/((p["cost_per_partner"]+p["issue_intensity"]*p["cost_per_screen"])*case["cost"])))
                _, spend, delivered_plan = funded_budget(p,case,yr,fraction,delivered,selected)
                # Preserve all scheduled coverage when the entire funding requirement is met.
                if budget >= planned:
                    spend, delivered_plan = planned, plan
                cash = budget-spend
                cumulative += cash
                npv += cash/(1+P["discount_rate"])**y
                peak = max(peak,-cumulative)
                public_funds, philanthropy, members = p["share_funders"]
                regional_scenario_index = {170:1, 440:2, 790:3}[case["target_partners"]]
                wealth = {"case":key,"implementation":offer,"calendar_year":yr,"qualified_operating_year":y,
                          "global_eligible_opportunity_frame":sum(r[0] for r in REGIONS.values()),"planned_active_partner_cap":desired,
                          "approx_u_s_reporting_partners":round(delivered_plan["qualified_current_partners"]*REGIONS["US"][regional_scenario_index]/case["target_partners"]),
                          **delivered_plan,"available_funding":budget,"actual_cost":spend,"funding_requirement_full_planned_capacity":planned,
                          "government_grants":round(budget*public_funds),"philanthropy_grants":round(budget*philanthropy),
                          "member_fee_commitments":round(budget*members),"costs_not_funded_at_desired_capacity":max(0,planned-budget),
                          "cash_after_preparation":round(cumulative),"discounted_cash_with_preparation":round(npv),"maximum_funding_deficit":round(peak)}
                annual.append(wealth)
                if yr==YEAR:
                    at=wealth
            summary.append({**at,"preparation":initial,"ten_year_discounted_net_cash":wealth["discounted_cash_with_preparation"],
                            "ten_year_maximum_cash_deficit":wealth["maximum_funding_deficit"],"total_public_recognition_or_certification_sales":0})
    return {"funded_institution_years":annual,"funded_institution_2036":summary}


def admitted(offer, case, launch, expected):
    cur_us = cur_export = 0
    us,export,details = [],[],[]
    for i,(u,e) in enumerate(zip(*expected)):
        year=START+i
        opened=year>=launch
        robot=opened and year>=case["robotic_ready"]
        capacity=offer["annual_onboarding_cap_after_robotics" if robot else "annual_onboarding_cap_before_robotics"] if opened else 0
        retained_us=round(cur_us*(1-case["churn"]))
        retained_export=round(cur_export*(1-case["churn"]))
        n_u=min(u if opened else 0,capacity,offer["us_sam"]-retained_us)
        n_e=min(e if opened else 0,capacity-n_u,offer["export_sam"]-retained_export)
        cur_us,cur_export=retained_us+n_u,retained_export+n_e
        us.append(n_u)
        export.append(n_e)
        details.append({"year":year,"launched":opened,"verified_physical_setup":robot,"active_intake_cap":capacity,
                        "u_s_requested":u,"u_s_admitted":n_u,"export_requested":e,"export_admitted":n_e})
    return us,export,details


def paid_cash(term, offer, case, us, export, details, launch):
    cumulative=npv=-offer["initial_investment"]*case["cost_multiplier"]
    peak=-cumulative
    previous=0
    for r,d in zip(simulate(term,offer,case,us,export),details):
        intake=offer["u_s_fixed_onboarding_fee"]*case["price_multiplier"]*(r["new_us_accounts"]+offer["export_price_fraction"]*r["new_non_us_accounts"])
        saving=(case["cost_multiplier"]*offer["acquisition_and_onboarding_cost"]*offer["physical_portion_of_onboarding_cost"]
                *offer["savings_fraction_of_physical_cost"]*(r["new_us_accounts"]+r["new_non_us_accounts"])) if d["verified_physical_setup"] else 0
        before_open_reduction=r["fixed_cash_opex"]*(1-P["pre_open_burn_share"]) if not d["launched"] else 0
        working_capital=P["working_capital_fraction_of_revenue"]*intake
        cash=r["cash_flow_before_tax_debt"]+intake+saving+before_open_reduction-(working_capital-previous)
        cumulative+=cash
        npv+=cash/(1+P["discount_rate"])**r["operating_year"]
        peak=max(peak,-cumulative)
        previous=working_capital
        yield {**r,"qualified_year":r["calendar_year"]-launch+1 if d["launched"] else "",
               "intake_cash_receipts":round(intake),"qualified_physical_work_savings":round(saving),
               "fixed_cash_opex":round(r["fixed_cash_opex"]-before_open_reduction),
               "ending_working_capital":r["ending_working_capital"]+round(working_capital),
               "cash_flow_before_tax_debt":round(cash),"cumulative_cash_including_year_zero":round(cumulative),
               "peak_cash_deficit":round(peak),"npv_including_year_zero":round(npv)}


def commercial():
    cash, summ, capacity, markets = [], [], [], []
    for name,offer in P["offers"].items():
        markets.append({"offer":name,**{k:offer[k] for k in ("unit","us_tam","us_sam","export_sam","annual_us_fee","u_s_fixed_onboarding_fee","annual_account_cost","acquisition_and_onboarding_cost")},
                        "u_s_tam_annual_recurring_dollars_list":offer["us_tam"]*offer["annual_us_fee"]})
        for key,case in P["seller_cases"].items():
            launch=offer["first_qualified"]+case["launch_delay"]
            length=launch-START+P["operating_years"]
            ramp=[n if START+i>=launch else 0 for i,n in enumerate(offer["central_us_new"][:length])]
            assert len(ramp)==length
            planned={**offer,"central_us_new":ramp,"export_open_year":offer["export_open_year"]+launch-START}
            target=offer["high_u_s_accounts_2036"] if key=="high" else None
            expected=plan_account_sales(planned,case,YEAR-START+1,active_target=target)
            us,export,details=admitted(offer,case,launch,expected)
            term={"first_year":START,"operating_years":length,"discount_rate":P["discount_rate"],
                  "working_capital_fraction_of_revenue":P["working_capital_fraction_of_revenue"]}
            r=[{"offer":name,"case":key,**a} for a in paid_cash(term,offer,case,us,export,details,launch)]
            cash.extend(r)
            capacity.extend({"offer":name,"case":key,**a} for a in details)
            prev=r[YEAR-START]
            finish=r[-1]
            summ.append({"offer":name,"case":key,"first_qualified_year":launch,"u_s_active_2036":prev["us_active_end"],
                         "export_active_2036":prev["non_us_active_end"],
                         "global_2036_cash_receipts":sum(prev[k] for k in ("revenue_us","revenue_non_us","intake_cash_receipts")),
                         "global_2036_service_and_capital_cost":sum(prev[k] for k in ("variable_cash_cost","fixed_cash_opex","ongoing_cash_capex"))-prev["qualified_physical_work_savings"],
                         "global_2036_net_operating_cash":prev["cash_flow_before_tax_debt"],
                         "initial_capital":round(offer["initial_investment"]*case["cost_multiplier"]),
                         "peak_cash_required":finish["peak_cash_deficit"],"ten_year_npv":finish["npv_including_year_zero"],
                         "series_high_planned_u_s_accounts":target or "","high_seller_shortfall":max(0,target-prev["us_active_end"]) if target else ""})
    return {"commercial_cash_by_year":cash,"commercial_2036":summ,"commercial_capacity":capacity,"markets":markets}


def main():
    data={"source_chances":list(source_chances()),**coverage_replay(),"public_reports":list(assessment_examples()),
          **fixtures(),**institutions(),**commercial()}
    for label,rows in data.items():
        write_rows(HERE/"projections"/(label+".csv"),rows)


if __name__=="__main__":
    main()
