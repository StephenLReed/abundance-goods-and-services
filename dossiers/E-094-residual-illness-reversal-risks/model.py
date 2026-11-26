#!/usr/bin/env python3
"""Replay residual clinical score, surveillance financing and cash requirements."""

import json
from pathlib import Path
import sys

from evidence_model import acute_receipts, inherit, matched, national, power_grid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def worlds(national_results, repeat_results):
    scenarios = [
        ("base", "base", "no_reversal"),
        ("central", "central", "early_limited_research"),
        ("rare_without_qualifying_harm", "depicted_high", "no_reversal"),
        ("matched_reversal_without_detectable_signal", "depicted_high", "narrow_effect"),
        ("depicted_high", "depicted_high", "depicted_high"),
        ("acute_boundary_uncertain", "acute_boundary_uncertain", "depicted_high"),
        ("acute_incompatible_records", "acute_incompatible_records", "depicted_high"),
        ("too_few_neurological", "too_few_neurological", "depicted_high"),
        ("hidden_events", "hidden_events", "depicted_high"),
    ]
    exclusions = {"no_reversal", "early_limited_research", "depicted_high", "narrow_effect"}
    scenarios.extend((name, "depicted_high", name) for name in repeat_results if name not in exclusions)
    for name, acute, repeated in scenarios:
        national = national_results[acute]
        repeat = repeat_results[repeated]
        gates = [national["neuro_gate"], national["rare_acute_gate"], repeat["repeat_harm_gate"]]
        combined = "below" if "below" in gates else "unresolved" if "unresolved" in gates else "passes"
        yield {"world": name, "national_case": acute, "repeat_cohort_case": repeated,
               "neuro_patients": national["independent_and_in_ongoing_care"],
               "acute_rate_lcb":national["acute_lcb_with_uncertainty"],"acute_rate_ucb":national["acute_ucb_with_uncertainty"],
               "neurology": gates[0], "rare_acute":gates[1], "repeat_harm":gates[2],
               "broader_residual_families":national["acute_persistence"] and gates[0]=="passes",
               "same_rare_and_neuro_without_verified_harm":gates[0]==gates[1]=="passes" and gates[2]!="passes",
               "strict_three":combined}


def public_ledger(config, name, plan, national, repeat):
    finance = config["public"]
    active_repeat = repeat["earlier_exposed"]
    comparators = repeat["eligible_comparators"]
    larger_early = name in {"depicted_high", "high_cofunded", "high_staffed", "high_safety_pause"}
    for i in range(finance["years"]):
        year = finance["first_year"] + i
        services = (.18, .34, .51, .67, .86, 1.0, 1.04, 1.07, 1.095, 1.115)[i]
        observation = (0, 0, .26, .77, .95, 1, .99, .95, .91, .88)[i]
        observed_acute = national["observed_distinct_acute_two_years"] / 2
        suspected = round(observed_acute * 2.8 * services * plan["acute_capture"])
        neurology = round(national["independent_and_in_ongoing_care"] * services * plan["neurology_capture"])
        participants = round(active_repeat * observation)
        controls = round(comparators * observation)
        case_reviews = round((neurology + suspected + .40 * (participants + controls)) * plan["review_fraction"])
        operations = round(plan["fixed"]*(.58 + min(i,5)*.084)*1.026**max(i-5,0))
        interfaces = round(plan["primary_networks"] * services)
        site_costs = interfaces * 37200
        acute_cost = suspected * finance["rate_per_acute_candidate"]
        neuro_cost = neurology * finance["neuro_followup_annual"]
        observation_cost = round((participants + controls*.55)*finance["trial_surveillance_annual"])
        adjudication = case_reviews * finance["adjudication_per_review"]
        automated = year >= plan["robot_year"]
        field = (suspected + neurology + participants + controls) * (24 if automated else 38)
        commissioning = round(plan["setup"]*(.46,.34,.20)[i]) if i<3 else 0
        total = round((operations+site_costs+acute_cost+neuro_cost+observation_cost+adjudication+field)*(1+finance["reserve"])) + commissioning
        authority = round(plan["authority2036"]*(.28 + .72 * services))
        courses = finance["early_course_count"].get(str(year),0) if larger_early else 0
        yield {"program":name,"year":year,"network_contracts":interfaces,"acute_candidate_reviews":suspected,"neurology_patients_followed":neurology,
               "repeat_patient_followup":participants,"comparator_followup":controls,"independent_case_reviews":case_reviews,
               "network_integration_cost":site_costs,"acute_casefinding_cost":acute_cost,"neurology_followup_cost":neuro_cost,
               "matched_registry_cost":observation_cost,"secondary_adjudication_cost":adjudication,"ancillary_field_cost":field,
               "fixed_operations":operations,"commissioning":commissioning,"incremental_surveillance_cash":total,
               "indicative_surveillance_funding":authority,"surveillance_gap":total-authority,
               "separately_funded_early_courses":courses,"conditional_early_course_cash_separate":courses*finance["early_clinical_cash_per_course"],
               "surveillance_discounted_cash":round(total/(1+finance["discount"])**(i+1))}


def vendor(finance):
    term, offer = finance["term"], finance["offer"]
    at = 2036-term["first_year"]+1
    ledger,summary = [],[]
    for name,case in finance["cases"].items():
        domestic, exports = plan_account_sales(offer, case, at, robotics_delay=name=="delayed_robotics")
        rows = list(simulate(term,offer,case,domestic,exports))
        ledger.extend({"case":name,**row} for row in rows)
        summary.append({"case":name,**rows[at-1],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                        "ten_year_peak_need":rows[-1]["peak_cash_deficit"]})
    return ledger,summary


def main():
    config = json.loads((HERE/"assumptions.json").read_text())
    domestic, ages, geography = national(config)
    harm, followup = matched(config)
    national_cases = {row["case"]:row for row in domestic}
    repeat_cases = {row["case"]:row for row in harm}
    results = list(worlds(national_cases,repeat_cases))
    public, summary = [], []
    for name, variants in inherit(config["public"]["variants"]).items():
        rows = list(public_ledger(config,name,variants,national_cases[variants["national"]],repeat_cases[variants["repeat"]]))
        public.extend(rows)
        shot = next(row for row in rows if row["year"]==2036)
        summary.append({**shot, "ten_year_surveillance_cash":sum(r["incremental_surveillance_cash"] for r in rows),
                        "ten_year_surveillance_present_cost":sum(r["surveillance_discounted_cash"] for r in rows),
                        "separate_total_early_course_cash":sum(r["conditional_early_course_cash_separate"] for r in rows)})
    commercial, snapshots = vendor(config["vendor"])
    for name, rows in {"worlds":results,"national_gates":domestic,"acute_age_rates":ages,"acute_regional_rates":geography,
                       "acute_receipt_fixture":list(acute_receipts()),"repeat_gates":harm,"repeat_monthly":followup,
                       "case_count_sampling":list(power_grid()),"public_annual":public,"public_summary":summary,
                       "vendor_annual":commercial,"vendor_summary":snapshots}.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)
    for row in results:
        print(row["world"],row["neurology"],row["rare_acute"],row["repeat_harm"],row["strict_three"])


if __name__ == "__main__":
    main()
