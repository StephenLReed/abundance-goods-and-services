#!/usr/bin/env python3
"""Replay access, deliberate refusal, population recognition and funded operations."""

from datetime import date
import json
from math import sqrt
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def wilson(fraction, effective_n):
    """Return a nominal two-sided 95% Wilson interval for a survey approximation."""
    squared = 1.95996398454 ** 2
    adjust = squared / effective_n
    center = (fraction + adjust / 2) / (1 + adjust)
    radius = sqrt(adjust * (fraction * (1 - fraction) + adjust / 4)) / (1 + adjust)
    return max(0.0, center - radius), min(1.0, center + radius)


def cost_screen(income, dollars, subsidy_share):
    cap = min(max(income, 0) * 0.01, 1000)
    if dollars <= cap:
        return 1, 0
    return subsidy_share, dollars - cap


def allocate_quarters(total, fractions):
    subset = [round(total * fraction) for fraction in fractions[:-1]]
    return [*subset, total - sum(subset)]


def clinical_rows(config, plan, only_window=False):
    evidence_date = date.fromisoformat(plan["clinical_ready"])
    cost_screen_by_income = [
        (weight, *cost_screen(income, plan["unsubsidized_cost"], plan["subsidy_reach"]))
        for income, weight in config["income_strata"]
    ]
    for index, slots in enumerate(config["annual_candidate_slots"]):
        year = config["first_year"] + index
        if only_window and not config["first_window_year"] <= year <= config["last_window_year"]:
            continue
        multiplier = plan.get("end_loaded_multiple") if year == config["last_window_year"] else None
        candidate_slots = round(slots * plan["slot_multiple"] * (multiplier or 1))
        allocation = [0, 0, 0.49, 0.51] if multiplier else config["quarter_weights"]
        for quarter, candidates in enumerate(allocate_quarters(candidate_slots, allocation), 1):
            reference_day = date(year, (quarter - 1) * 3 + 2, 15)
            evidence_available = plan["clinical_gate"] and reference_day >= evidence_date
            timely_documented = round(candidates * plan["clear_slot_share"] * plan["complete_unique_share"])
            qualified_before_cost = timely_documented if evidence_available else 0
            affordable = round(qualified_before_cost * sum(weight * qualified for weight, qualified, _ in cost_screen_by_income))
            subsidy_liability = round(qualified_before_cost *
                                      sum(weight * qualified * increment for weight, qualified, increment in cost_screen_by_income))
            initial = round(affordable * plan["initial_values_decline"])
            qualifies_for_confirmation = reference_day <= date(config["last_window_year"], 6, 30)
            confirmed = round(initial * plan["verified_independent_after_six_months"]) if qualifies_for_confirmation else 0
            yield {"year": year, "quarter": quarter, "candidate_offer_slots": candidates,
                   "quality_evidence_available_at_offer": evidence_available, "timely_unique_confirmed": timely_documented,
                   "before_affordability_screen": qualified_before_cost, "verified_accessible_offers": affordable,
                   "maximum_subsidy_at_offer": subsidy_liability, "qualified_initial_values_refusals": initial,
                   "durable_in_time_for_dossier": confirmed,
                   "expected_ordinary_care_starts": round((affordable - initial) * plan["accepted_and_starts"])}


def find_high(config, plan):
    for step in range(1, 1001):
        trial = {**plan, "slot_multiple": step / 100}
        if sum(row["verified_accessible_offers"] for row in clinical_rows(config, trial, only_window=True)) >= config["high_targets"]["offers"]:
            return step / 100
    raise ValueError("Accessible treatment capacity cannot meet the planning target")


def collect_outcomes(config, name, plan, rows):
    limits = config["thresholds"]
    period = [row for row in rows if config["first_window_year"] <= row["year"] <= config["last_window_year"]]
    offers = sum(row["verified_accessible_offers"] for row in period)
    confirmed = sum(row["durable_in_time_for_dossier"] for row in period)
    offer_divisions = plan["offer_divisions"] if offers else 0
    offers_pass = offers >= limits["offers"] and offer_divisions >= limits["divisions"]
    participants = min(plan["overlap_audit_n"], confirmed)
    replies = round(participants * plan["overlap_response"])
    yes = round(replies * plan["overlap_yes_among_respondents"])
    low, high = 0, 1
    if replies:
        low, high = wilson(yes / replies, replies / 1.22)
        observed = plan["overlap_population_coverage"] * replies / participants
        low, high = low * observed, high * observed + 1 - observed
    overlap = "passes" if low >= limits["motive_overlap"] else "below" if high < limits["motive_overlap"] else "unresolved"
    intervals = [wilson(rate, info["n"] / info["design_effect"])
                 for rate, info in zip(plan["poll_rates"], config["polls"], strict=True)]
    poll_lower, poll_upper = zip(*intervals, strict=True)
    geography = plan["community_divisions"] >= limits["divisions"]
    valid_public = plan["independent_unprompted"] and geography
    recognition = "below"
    if geography:
        if not valid_public:
            recognition = "unresolved"
        elif min(poll_lower) > limits["recognition"]:
            recognition = "passes"
        elif min(poll_upper) > limits["recognition"]:
            recognition = "unresolved"
    full = "below"
    if offers_pass and confirmed >= limits["confirmed"] and "below" not in (recognition, overlap):
        full = "unresolved" if "unresolved" in (recognition, overlap) else "passes"
    return {"case": name, "candidate_capacity_multiple": plan["slot_multiple"], "verified_accessible_offers": offers,
            "offer_divisions": offer_divisions, "access_gate": offers_pass,
            "initial_values_refusals": sum(row["qualified_initial_values_refusals"] for row in period),
            "confirmed_unique_refusals": confirmed, "refusal_count_gate": confirmed >= limits["confirmed"],
            "community_divisions": plan["community_divisions"], "first_poll": plan["poll_rates"][0],
            "first_poll_lower95": round(poll_lower[0],6), "second_poll": plan["poll_rates"][1],
            "second_poll_lower95": round(poll_lower[1],6), "independent_unprompted": plan["independent_unprompted"],
            "recognition": recognition, "recognition_at_one_percent": valid_public and min(poll_lower) > .01,
            "recognition_at_ten_percent": valid_public and min(poll_lower) > .10,
            "overlap_audit_invites":participants,"overlap_audit_replies":replies,"overlap_audit_yes":yes,
            "national_overlap_lower":round(low,6),"national_overlap_upper":round(high,6),"overlap_gate":overlap,
            "full_event": full,"recognized_movement_without_access_gate": recognition == "passes" and not offers_pass}


def public_plan(config, plan, name, clinical):
    budget = config["public"]
    authority = budget["2036_authority"][name]
    if name in {"depicted_high", "high_cost"}:
        automation_year = budget["high_first_automated_year"]
    elif name == "high_staffed":
        automation_year = 2041
    else:
        automation_year = budget["first_automated_year"]
    for index in range(len(config["annual_candidate_slots"])):
        year = config["first_year"] + index
        quarters = [r for r in clinical if r["year"] == year]
        starts = sum(row["expected_ordinary_care_starts"] for row in quarters)
        offers = sum(row["verified_accessible_offers"] for row in quarters)
        potential = sum(row["maximum_subsidy_at_offer"] for row in quarters)
        if name == "high_cost":
            potential = round(potential * 1.38)
        payout = round(potential * starts / offers) if offers else 0
        ordinary_offer_delivery = sum(row["candidate_offer_slots"] for row in quarters) * budget["clinical_offer_cost"]
        followup = sum(row["qualified_initial_values_refusals"] for row in quarters) * budget["independent_followup_cost"]
        capacity = offers * budget["automated_per_eligible_offer" if year >= automation_year else "staffed_per_eligible_offer"]
        public_participation = round(plan["community_divisions"] * budget["community_cost_per_division"] * (0.40 + min(index, 5)*.12))
        survey_count = sum(p["n"] for p in config["polls"]) if year in (2036, 2039) else 0
        survey_cost = survey_count * budget["sample_interview_cost"]
        stewardship = round(budget["central_fixed"] * 1.03 ** index)
        startup = budget["startup"] if index == 0 else 0
        cost = payout + ordinary_offer_delivery + followup + capacity + public_participation + survey_cost + stewardship + startup
        funding = round(authority * (0.54 + .092 * min(index, 5)))
        yield {"plan": name,"year": year,"accessible_offers": offers,"ordinary_care_starts": starts,
               "maximum_subsidy_commitment":potential,"expected_subsidy_cash": payout,
               "offer_sessions":ordinary_offer_delivery,"independent_refusal_followup":followup,"ancillary_operations":capacity,
               "local_open_resources":public_participation,"independent_survey_sample":survey_count,"independent_survey_cost":survey_cost,
               "stewardship":stewardship,"commissioning":startup,"cash_need":cost,"indicative_authority":funding,
               "gap":cost-funding,"discounted_cash_need":round(cost/(1+budget["discount"])**(index+1))}


def private(config):
    term, market = config["term"], config["offer"]
    at = 2036 - term["first_year"] + 1
    annual, summary = [], []
    for name, case in config["cases"].items():
        dom, export = plan_account_sales(market, case, at, robotics_delay=name == "robotics_delay")
        rows = list(simulate(term, market, case, dom, export))
        annual.extend({"case": name, **r} for r in rows)
        summary.append({"case": name, **rows[at - 1], "ten_year_npv": rows[-1]["npv_including_year_zero"],
                        "ten_year_peak_deficit": rows[-1]["peak_cash_deficit"]})
    return annual, summary


def main():
    config = json.loads((HERE / "assumptions.json").read_text())
    plans = {}
    for name, changes in config["cases"].items():
        changes = changes.copy()
        shared = plans[changes.pop("inherit")] if "inherit" in changes else config["base_premise"]
        plan = {**shared, **changes}
        if plan["slot_multiple"] is None:
            plan["slot_multiple"] = find_high(config, plan)
            plan["poll_rates"] = config["high_targets"]["recognition"]
        plans[name] = plan
    quarters = {name: list(clinical_rows(config, plan)) for name, plan in plans.items()}
    results = [collect_outcomes(config, name, plan, quarters[name]) for name, plan in plans.items()]
    funding = []
    for name in config["public"]["2036_authority"]:
        if name == "advocacy_only":
            funding.extend(public_plan(config, plans["central"], name, []))
            continue
        case = "depicted_high" if name in {"high_staffed", "high_cost"} else name
        funding.extend(public_plan(config, plans[case], name, quarters[case]))
    vendor, commercial = private(config["vendor"])
    annual = [{"case": name, **row} for name, rows in quarters.items() for row in rows]
    for filename, rows in {"gates":results,"clinical_funnel":annual,"public_annual":funding,
                           "vendor_annual":vendor,"vendor_summary":commercial}.items():
        write_rows(HERE / "projections" / f"{filename}.csv", rows)
    for row in results:
        print(row["case"], row["verified_accessible_offers"], row["confirmed_unique_refusals"], row["full_event"])


if __name__ == "__main__":
    main()
