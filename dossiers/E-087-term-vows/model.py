#!/usr/bin/env python3
"""Resolve conditional term-vow adoption and replay provider and evaluator cash."""

import json
from math import sqrt
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows


def venue_years(config, plan):
    return [round(initial * plan["provider_multiple"]) for initial in config["central_provider_years"]]


def sessions(providers, plan):
    all_sessions = providers * plan["provider_productivity"]
    terms = round(all_sessions * plan["term_share"])
    reaffirm = all_sessions - terms
    return {
        "provider_equivalents": providers,
        "completed_term_sessions": terms,
        "completed_reaffirm_sessions": reaffirm,
        "qualifying_term_sessions": round(terms * plan["term_valid_share"]),
        "qualifying_reaffirm_sessions": round(reaffirm * plan["reaffirm_valid_share"]),
        "unique_first_term_couples": round(terms * plan["term_valid_share"] * plan["term_first_unique_share"]),
        "unique_first_reaffirm_couples": round(reaffirm * plan["reaffirm_valid_share"] * plan["reaffirm_first_unique_share"]),
    }


def window_count(config, plan, field):
    return sum(sessions(n, plan)[field] for i, n in enumerate(venue_years(config, plan))
               if config["first_year"] + i in config["designation_years"])


def target_network(config, plan):
    for i in range(1, 1001):
        multiplier = i / 100
        if window_count(config, {**plan, "provider_multiple": multiplier}, "unique_first_term_couples") >= config["depicted_target"]:
            return multiplier
    raise ValueError("The provider funnel cannot reach the series adoption target")


def motive_bounds(plan, practice, eligible):
    sample = min(plan["motive_sample"], eligible)
    responses = round(sample * plan["paired_response"])
    positive = round(responses * plan[f"{practice}_paired_yes"])
    coverage = plan[f"{practice}_audit_coverage"]
    if responses == 0:
        return sample, responses, positive, 0, 1
    effective_n = responses / plan["audit_design_effect"]
    z = 1.95996398454
    q = positive / responses
    adjustment = z * z / effective_n
    center = (q + adjustment / 2) / (1 + adjustment)
    half_width = z * sqrt(q * (1 - q) / effective_n + adjustment / (4 * effective_n)) / (1 + adjustment)
    observed_population_share = coverage * responses / sample
    lower = observed_population_share * max(0, center - half_width)
    upper = 1 - observed_population_share + observed_population_share * min(1, center + half_width)
    return sample, responses, positive, lower, upper


def evidence(config, plan, practice):
    eligible = window_count(config, plan, f"unique_first_{practice}_couples")
    sample, responses, positive, lower, upper = motive_bounds(plan, practice, eligible)
    motive_threshold = config["minimum_motive"]
    motive = "passes" if lower >= motive_threshold else "below" if upper < motive_threshold else "unresolved"
    states = plan["states"]
    count = "passes" if eligible >= config["source_count"] and states >= config["minimum_states"] else "below"
    combined = motive if count == "passes" else "below"
    return {
        "practice": practice, "distinct_couples": eligible, "residence_states": states, "count_gate": count,
        "couples_100_and_geography": eligible >= 100 and states >= config["minimum_states"],
        "couples_10000_and_geography": eligible >= 10000 and states >= config["minimum_states"],
        "probability_sample_invitations": sample, "complete_independent_pairs": responses, "both_motive_yes_and_ten_years": positive,
        "lower_national_motive_bound": round(lower, 6), "upper_national_motive_bound": round(upper, 6),
        "motive_gate": motive, "combined_private_gate": combined,
        "separate_civil_law_in_force": plan["civil_law"], "claimed_civil_or_license_records": plan["civil_register"],
        "qualifying_civil_registrations": plan["civil_register"] if plan["civil_law"] else 0,
        "civil_gate": "passes" if plan["civil_law"] and plan["civil_register"] >= 100 else "below",
    }


def operator_cash(config, case, plan, delay=False):
    market = config["commercial"]
    ending_working_capital = 0
    shared_network = case == "shared_provider_network"
    setup_key = "shared_network_initial_investment" if shared_network else "initial_investment"
    fixed_key = "shared_network_sixth_year_fixed_cash" if shared_network else "sixth_year_fixed_cash"
    cash_to_date = -market[setup_key]
    peak_funding = -cash_to_date
    npv = cash_to_date
    rows = []
    for i, providers in enumerate(venue_years(config, plan)):
        year = config["first_year"] + i
        counts = sessions(providers, plan)
        year_factor = min(1, 0.58 + i * 0.084)
        export_fraction = min(market["upper_export_share"], max(0, i - 3) * 0.035)
        fees = (counts["completed_term_sessions"] * market["terms_retail"]
                + counts["completed_reaffirm_sessions"] * market["reaffirm_retail"])
        membership = round(providers * market["membership_fee"] * year_factor)
        export = round((fees + membership) * export_fraction * market["export_price_fraction"])
        revenue = fees + membership + export
        payments = (counts["completed_term_sessions"] * market["terms_payment_to_provider"]
                    + counts["completed_reaffirm_sessions"] * market["reaffirm_payment_to_provider"])
        ancillary = (counts["completed_term_sessions"] * market["terms_other_variable_cost"]
                     + counts["completed_reaffirm_sessions"] * market["reaffirm_other_variable_cost"])
        robotics_qualified = i >= (9 if delay else 7)
        # The optional robot fleet handles packing and on-site setup for a subset of sessions.
        ancillary += round(counts["completed_term_sessions"] * (2 if robotics_qualified else 5))
        variable = round((payments + ancillary + providers * market["annual_provider_support"]) * (1 + export_fraction))
        fixed = round(market[fixed_key] * (0.72 + 0.056 * i))
        capex = 5800 + 35 * providers
        working_capital = round(revenue * market["working_capital_share"])
        cash = revenue - variable - fixed - capex - (working_capital - ending_working_capital)
        ending_working_capital = working_capital
        cash_to_date += cash
        peak_funding = max(peak_funding, -cash_to_date)
        npv += cash / (1 + market["discount"]) ** (i + 1)
        rows.append({"case": case, "year": year, **counts,
                     "domestic_consumer_service_revenue": fees, "domestic_provider_fees": membership, "export_revenue": export,
                     "revenue": revenue, "variable_cost": variable, "fixed_cost": fixed, "capex": capex,
                     "ending_working_capital": working_capital, "annual_cash": cash, "cumulative_cash": cash_to_date,
                     "peak_funding": peak_funding, "npv": round(npv), "robotics_qualified": robotics_qualified})
    return rows


def audit_cash(config, case, plan):
    settings = config["audit"]
    results = []
    for i in range(len(config["central_provider_years"])):
        year = config["first_year"] + i
        if year < 2033 or year > 2038:
            screening = 0
            quarters = int(year >= 2039)
        elif year in config["designation_years"]:
            index = config["designation_years"].index(year)
            per_year, extra = divmod(plan["motive_sample"], len(config["designation_years"]))
            screening = per_year + int(index < extra)
            quarters = 4
        else:
            screening = round(plan["motive_sample"] / 9)
            quarters = 2 if year == 2033 else 3
        late_followups = round(screening * (1 - plan["paired_response"]))
        setup = settings["first_setup_cost"] if year == 2033 else 0
        need = (quarters * settings["per_quarter_fixed"] + setup + screening * settings["per_invited_pair"]
                + late_followups * settings["extra_field_followup"])
        authority = settings["budget"][case] if year in config["designation_years"] else round(settings["budget"][case] * quarters / 4)
        results.append({"case": case, "year": year, "paired_audit_invitations": screening, "late_followups": late_followups,
                        "requirement": need, "indicative_funding": authority, "gap": need - authority,
                        "discounted_cost": round(need / (1 + settings["discount"]) ** (i + 1))})
    return results


def civil_cash(config):
    settings = config["civil_administration"]
    for year_index, registrations in enumerate(settings["enacted_registrations"]):
        legal_review = settings["legal_and_design_cost"] if year_index == 2 else 0
        launch = settings["implementation_cost"] if year_index == 3 else 0
        operations = settings["annual_operation"] if year_index >= 4 else 0
        processing = registrations * settings["cost_per_registration"]
        fees = registrations * settings["proposed_filing_fee"]
        yield {"year": config["first_year"] + year_index, "qualifying_registrations": registrations,
               "legal_review": legal_review, "infrastructure_and_training": launch,
               "operations": operations, "processing": processing, "fee_recovery": fees,
               "net_public_need": legal_review + launch + operations + processing - fees}


def main():
    config = json.loads((HERE / "assumptions.json").read_text())
    plans = {}
    for name, changes in config["cases"].items():
        changes = changes.copy()
        prior = plans[changes.pop("inherit")] if "inherit" in changes else config["base_pilot"]
        plan = {**prior, **changes}
        if plan["provider_multiple"] is None:
            plan["provider_multiple"] = target_network(config, plan)
        plans[name] = plan
    observations = [{"case": name, "network_multiple": plan["provider_multiple"], **evidence(config, plan, practice)}
                    for name, plan in plans.items() for practice in ("term", "reaffirm")]
    finance, audit, summary = [], [], []
    cases = {name: plans[name] for name in ("base", "central", "depicted_high")}
    for name, plan in {**cases, "lower_demand": {**cases["base"], "provider_multiple": 0.38},
                       "robotics_delay": cases["central"], "shared_provider_network": cases["central"]}.items():
        rows = operator_cash(config, name, plan, delay=name == "robotics_delay")
        finance.extend(rows)
        at = next(r for r in rows if r["year"] == 2036)
        summary.append({**at, "ten_year_npv": rows[-1]["npv"], "ten_year_peak_funding": rows[-1]["peak_funding"]})
    for name, plan in cases.items():
        audit.extend(audit_cash(config, name, plan))
    for stem, rows in {"adoption_evidence": observations, "operator_annual": finance,
                       "operator_summary": summary, "audit_annual": audit,
                       "civil_administration_annual": list(civil_cash(config))}.items():
        write_rows(HERE / "projections" / f"{stem}.csv", rows)
    for r in observations:
        if r["practice"] == "term":
            print(r["case"], r["distinct_couples"], r["count_gate"], r["motive_gate"], r["combined_private_gate"], r["civil_gate"])


if __name__ == "__main__":
    main()
