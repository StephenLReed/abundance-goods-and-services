#!/usr/bin/env python3
"""Replay sports eligibility, verification, participation and licensing cash."""

import json
from math import sqrt
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def validation_lower(positive, total):
    score = positive / total
    squared = 1.95996398454 ** 2
    center = score + squared / (2 * total)
    radius = sqrt(squared * (score * (1 - score) + squared / (4 * total)) / total)
    return (center - radius) / (1 + squared / total)


def tour_evidence(config, plan, case):
    for season, flags, review_count in zip(plan["calendar_cells"], plan["actionable_pro_flags"],
                                           plan["resolved_or_reasoned_pro_dispositions"], strict=True):
        tour, year, players = season
        scheduled = players * plan["eligibility_checks_per_athlete"]
        verified = round(scheduled * .97)
        yield {"case": case, "tour": tour, "season": year, "roster": players, "verification_workflow_attempts": scheduled,
               "completed_workflows": verified, "flagged_for_independent_review": flags,
               "reasoned_independent_dispositions": review_count, "rule_active": plan["shared_pro_rule"] and year >= plan["rule_year"],
               "us_nexus": plan["us_nexus"], "ordinary_dispute_and_appeal_available": plan["privacy_appeal_and_emergency"]}


def outcomes(config, plan, case, seasons):
    p_low = validation_lower(*plan["validation_exposed"])
    n_low = validation_lower(*plan["validation_unexposed"])
    validation = p_low >= .90 and n_low >= .99 and plan["coverage_effective_regimens"]
    dated_clinical = plan["qualified_regimen"] and plan["clinical_evidence_by_first_season"]
    care = dated_clinical and plan["ordinary_care_recipients"] >= config["minimum_us_ordinary_care_recipients"]
    expected = {(tour, year) for tour in ("ATP", "WTA")
                for year in range(config["first_competitive_season"], config["score_last_season"]+1)}
    enacted = {(row["tour"], row["season"]) for row in seasons if row["rule_active"] and row["us_nexus"]}
    both = expected.issubset(enacted) and plan["pro_prior_use_and_return"]
    enforcement = (validation and plan["privacy_appeal_and_emergency"] and plan["audited_outcomes"]
                   and all(row["flagged_for_independent_review"] == row["reasoned_independent_dispositions"] for row in seasons))
    pro = care and both and enforcement and plan["season_evidence_complete"]
    domestic = plan["domestic_rule"] == "ordinary" and plan["domestic_confirmed"] >= 1
    masters = plan["masters_rule"] == "ordinary" and plan["masters_confirmed"] >= 1 and plan["masters_same_regimen"]
    strict = pro and domestic and masters
    incumbent = (plan["method_specific_active"] and plan["tue"] and not plan["shared_pro_rule"]
                 and expected.issubset({(r["tour"],r["season"]) for r in seasons if r["us_nexus"]}))
    return {"case":case,"independent_ordinary_us_recipients":plan["ordinary_care_recipients"],
            "qualified_regimen_before_first_season": dated_clinical, "care_gate":care,"all_required_tour_seasons":both,
            "pro_positive_validation_lower95":round(p_low,6),"pro_negative_validation_lower95":round(n_low,6),
            "applicable_verification_fixture_passes":enforcement,"strict_pro":pro,
            "domestic_same_regimen_ordinary_finishers":plan["domestic_confirmed"] if domestic else 0,
            "masters_same_regimen_ordinary_finishers":plan["masters_confirmed"] if masters else 0,
            "strict_split":strict, "pro_and_open_adult_sensitivity":pro and plan["open_confirmed"]>0,
            "second_sport_extension":strict and plan["second_sport_strict"],
            "separate_policy_before_available_regimen":both and not care,
            "operating_method_specific_incumbent":incumbent,"separated_event_class_finishers":plan["separate_class_finishers"],
            "planned_workflows_two_seasons":sum(r["verification_workflow_attempts"] for r in seasons)}


def program_cash(config, setting_name, finances, plan):
    constants = config["program"]
    funded_category = finances["new_policy"]
    hire_cost = constants["category_workflow_cost"] if funded_category else constants["incumbent_workflow_cost"]
    for i in range(10):
        year = config["start_year"] + i
        if setting_name == "open_class":
            checks = 0
        elif year < config["first_competitive_season"]:
            checks = round((195 + 58 * i) * (1.0 if funded_category else .48))
        elif year <= config["score_last_season"]:
            checks = sum(players * plan["eligibility_checks_per_athlete"] for _, season, players in plan["calendar_cells"] if season==year)
        else:
            checks = round(2116 * (1.037 ** (year - config["score_last_season"])))
        if funded_category and year >= config["first_competitive_season"]:
            flags = sum(flags for cell, flags in zip(plan["calendar_cells"], plan["actionable_pro_flags"], strict=True) if cell[1]==year)
            flags = flags or round(checks * .029)
        else:
            flags = round(checks * .02)
        setup = round(finances["qualification"] * (.38, .36, .26)[i]) if i < 3 else 0
        handling = constants["qualified_machine_handling"] if year >= finances["automated_from"] else constants["human_handling"]
        operations = round(finances["annual_fixed"] * (.63 + min(5,i) * .074) * 1.018 ** max(0,i-5))
        panel = constants["reference_review_panel"] if funded_category and year >= config["first_competitive_season"] else 0
        requalify = constants["validation_requalification"] if funded_category and year in (2035,2036,2038,2040) else 0
        workflow = checks * hire_cost
        handling_cost = checks * handling
        appeal = flags * constants["independent_flag_review"]
        amateur = round((plan["domestic_confirmed"] + (plan["masters_confirmed"] if plan["masters_rule"]=="ordinary" else 0))
                        * constants["ordinary_record_unit_cost"] * (0.5 if year==2035 else 1.0)) if year >= 2035 else 0
        event = plan["separate_class_finishers"] * constants["event_class_peer_cost"] if year>=2035 else 0
        cash = setup + operations + panel + requalify + workflow + handling_cost + appeal + amateur + event
        support = round(finances["funds_2036"] * min(1.14, .40 + .12*i))
        yield {"program":setting_name,"year":year,"workflows":checks,"flag_reviews":flags,"setup":setup,
               "fixed_operations":operations,"independent_panel":panel,"requalification":requalify,"workflow_cost":workflow,
               "field_handling_cost":handling_cost,"appeal_and_review":appeal,"amateur_attestations":amateur,
               "separate_class_activity":event,"cash_need":cash,"indicative_funding":support,"gap":cash-support,
               "discounted_cash_need":round(cash/(1+constants["discount"])**(i+1))}


def commercial(config):
    term, offer = config["term"], config["offer"]
    at = 2036-term["first_year"]+1
    annual, summary = [], []
    for case, plan in config["cases"].items():
        us, export = plan_account_sales(offer, plan, at, robotics_delay=case=="robotics_delay")
        rows = list(simulate(term,offer,plan,us,export))
        annual.extend({"case":case,**r} for r in rows)
        summary.append({"case":case,**rows[at-1],"ten_year_npv":rows[-1]["npv_including_year_zero"],
                        "ten_year_peak_cash":rows[-1]["peak_cash_deficit"]})
    return annual, summary


def main():
    config = json.loads((HERE/"assumptions.json").read_text())
    plans = {}
    for name, changes in config["cases"].items():
        changes = changes.copy()
        inherited = plans[changes.pop("inherit")] if "inherit" in changes else config["core"]
        if name == "depicted_high":
            targets = config["depicted_targets"]
            changes.update(ordinary_care_recipients=targets["ordinary_care_recipients"],
                           domestic_confirmed=targets["domestic_verified_finishers"],
                           masters_confirmed=targets["masters_verified_finishers"])
        plans[name] = {**inherited,**changes}
    gates, evidence = [], []
    for name, plan in plans.items():
        season = list(tour_evidence(config,plan,name))
        evidence.extend(season)
        gates.append(outcomes(config,plan,name,season))
    funding = [r for name,p in config["program"]["programs"].items() for r in program_cash(config,name,p,plans[p["case"]])]
    vendor, summary = commercial(config["vendor"])
    for kind, rows in {"gates":gates,"tour_evidence":evidence,"program_annual":funding,"vendor_annual":vendor,"vendor_summary":summary}.items():
        write_rows(HERE/"projections"/f"{kind}.csv",rows)
    for row in gates:
        print(row["case"],row["care_gate"],row["strict_pro"],row["strict_split"])


if __name__=="__main__":
    main()
