#!/usr/bin/env python3
"""Replay original firm-year decisions, population scenarios and paid contracts."""

import json
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil, prod, sqrt
from pathlib import Path
from statistics import NormalDist
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

DIVISIONS = {"D1": 40, "D2": 28, "D3": 19, "D4": 13}
CORE = frozenset(("D1", "D2", "D3"))
CASE_NAMES = (
    "binding", "all_divisions_visible", "material_omission", "survives_exclusion",
    "timely_correction", "late_correction",
    "advisory", "one_allowed_action", "auto_sign", "authority_lapsed", "quarter_only",
    "large_override", "missing_override_record", "ineffective_reversal", "narrow_visibility",
)


@dataclass(frozen=True)
class Choice:
    identity: str
    division: str
    issued: date
    eligible_dollars: int
    allowed_alternatives: int
    deciding_actor: str
    final_actor: str
    booked_actor: str
    obligated_on: date | None
    authority_active: bool
    affected_dollars: int
    correction_on: date | None
    verification: bool
    override_time: date | None
    override_authority: str
    override_reason: str
    initial_disposition: str
    final_disposition: str


def fixture(case):
    for month in range(1, 13):
        for slot in range(2):
            i = 2 * (month - 1) + slot
            issued = date(2036, month, 5 + 10 * slot)
            dollars = 75_000_000 if case == "large_override" and i == 0 else 3_000_000
            override = case in ("large_override", "missing_override_record") and i == 0
            deciding_actor = {
                "advisory": "human_acceptance",
                "one_allowed_action": "rule",
                "auto_sign": "human_preapproved",
            }.get(case, "machine")
            if case == "quarter_only" and month > 3:
                deciding_actor = "human"
            has_authority = case != "authority_lapsed" or month != 7
            affected = dollars if case in ("material_omission", "timely_correction", "late_correction") and i < 15 else 0
            if case == "survives_exclusion" and i < 3:
                affected = dollars
            correction_on = {
                "timely_correction": issued + timedelta(days=1),
                "late_correction": issued + timedelta(days=4),
            }.get(case) if affected else None
            yield Choice(
                f"{case}-{i + 1:02}", tuple(DIVISIONS)[i % 3], issued, dollars,
                1 if case == "one_allowed_action" else 3, deciding_actor,
                "human_override" if override else deciding_actor,
                "e_sign_service" if case == "auto_sign" else "treasury_erp", issued + timedelta(days=3),
                has_authority, affected, correction_on, correction_on is not None,
                issued + timedelta(days=2) if override else None,
                "CFO" if override else "", "strategic emergency" if override and case != "missing_override_record" else "",
                "project-A", "project-B" if override else "project-A",
            )
        if month in (3, 6, 9, 12):
            yield Choice(
                f"{case}-unfilled-{month:02}", "D4", date(2036, month, 25), 1_000_000, 2,
                "none", "none", "unfilled", None, True, 0, None, False, None, "", "", "original-Q-review", "unfilled",
            )


def score(choices, visible, charter_months, witnessed_reversal, min_count, min_months, required_authority_months):
    denominator = sum(c.eligible_dollars for c in choices)
    impacted = sum(c.affected_dollars for c in choices)
    material_impact = impacted * 10 >= denominator
    attribution = []
    overrides = []
    for choice in choices:
        if choice.final_actor == "human_override":
            overrides.append(choice)
        if (
            choice.deciding_actor == choice.final_actor == "machine"
            and choice.allowed_alternatives >= 2 and choice.authority_active
            and choice.obligated_on and choice.division in visible
        ):
            corrected = (
                choice.verification and choice.correction_on is not None
                and choice.correction_on < choice.obligated_on
            )
            tainted = choice.affected_dollars if material_impact and not corrected else 0
            clean_value = choice.eligible_dollars - tainted
            if clean_value:
                attribution.append((choice, clean_value))
    clean_value = sum(value for _, value in attribution)
    actual_months = len({choice.issued.month for choice, _ in attribution})
    actual_divisions = len({choice.division for choice, _ in attribution})
    covered_exposure = sum(DIVISIONS[d] for d in visible)
    effective_override = all(
        c.override_time and c.override_time < c.obligated_on and c.override_authority
        and c.override_reason and c.initial_disposition != c.final_disposition
        for c in overrides
    ) if overrides else witnessed_reversal
    coverage = len(visible) >= 3 and covered_exposure >= 80
    passes = (
        coverage and len(attribution) >= min_count and clean_value * 2 >= denominator
        and actual_divisions >= 3 and actual_months >= min_months
        and required_authority_months <= charter_months and effective_override
    )
    return {
        "eligible_original": denominator,
        "unfilled_eligible": sum(c.eligible_dollars for c in choices if c.obligated_on is None),
        "clean_machine_dollars": clean_value, "clean_machine_share": round(clean_value / denominator, 6),
        "credited_decisions": len(attribution), "credited_divisions": actual_divisions,
        "covered_exposure_pct": covered_exposure, "actual_decision_months": actual_months,
        "authority_active_months": len(charter_months & required_authority_months),
        "affected_dollars": impacted, "material_impact": material_impact,
        "recorded_or_tested_override": effective_override, "passed": passes,
        "passed_every_material_division": passes and visible == DIVISIONS.keys(),
    }


def score_fixtures():
    ledger = []
    results = []
    for name in CASE_NAMES:
        choices = list(fixture(name))
        charter = set(range(1, 13))
        if name == "authority_lapsed":
            charter.remove(7)
        visible = CORE
        if name == "narrow_visibility":
            visible = frozenset(("D1", "D2"))
        if name == "all_divisions_visible":
            visible = frozenset(DIVISIONS)
        reversal = name != "ineffective_reversal"
        ledger.extend({"case": name, **vars(c)} for c in choices)
        results.append({"case": name, "window": "annual", **score(choices, visible, charter, reversal, 20, 9, set(range(1, 13)))})
        for quarter in range(1, 5):
            months = set(range(quarter * 3 - 2, quarter * 3 + 1))
            subset = [c for c in choices if c.issued.month in months]
            results.append({"case": name, "window": f"Q{quarter}", **score(subset, visible, charter, reversal, 5, 0, months)})
    return ledger, results


def national_rows(data):
    n = data["original_us_groups"]
    rows = []
    for name in ("base", "central", "depicted_high"):
        case = data[name]
        early_funnel = prod(case[key] for key in ("planning_use", "verified_data", "binding_mandate"))
        conditional_durability = case.get("full_year_attribution")
        if conditional_durability is None:
            conditional_durability = case["target_prevalence"] / early_funnel
        if not 0 <= conditional_durability <= 1:
            raise ValueError("The depicted adoption target exceeds the prequalified mandate pool.")
        prevalence = early_funnel * conditional_durability
        companies = round(n * prevalence)
        rows.append({
            "case": name,
            "frame_assumption": n, "planning_users_by_start": round(n * case["planning_use"]),
            "verified_data_by_start": round(n * case["planning_use"] * case["verified_data"]),
            "mandates_by_start": round(n * early_funnel),
            "conditional_durability": round(conditional_durability, 6),
            "modeled_prevalence": round(prevalence, 6), "qualified_groups": companies,
            "qualified_machine_capital": round(
                companies * data["original_commitments_per_group"]
                * data["eligible_discretionary_fraction"] * case["qualified_value_share"]
            ),
        })
    return rows


def wilson(successes, total):
    z = NormalDist().inv_cdf(0.95)
    p = successes / total
    return (p + z*z / (2*total) - z*sqrt((p*(1-p) + z*z / (4*total)) / total)) / (1 + z*z/total)


def sample_examples():
    for total, positives, missing in ((200, 19, 16), (200, 27, 16), (200, 52, 18), (200, 61, 18), (400, 40, 35)):
        lower = wilson(positives, total)
        yield {
            "original_equal_weight_sample": total, "confirmed": positives,
            "unknown_in_original_sample": missing, "observed_conservative_rate": positives / total,
            "all_unknown_positive_rate": (positives + missing) / total,
            "confirmed_wilson_lower": round(lower, 6), "clears_tenth": lower >= .10,
            "clears_quarter": lower >= .25,
        }


def business_rows(settings, national):
    term = settings["term"]
    target = settings["target_year"] - term["first_year"] + 1
    annual, business, readiness = [], [], []
    for name, offer in settings["offers"].items():
        for case_name, case in settings["enterprise_cases"].items():
            target_by_2035 = None
            all_year_required = 0
            if case_name == "depicted_high":
                high = national[-1]
                all_year_required = ceil(high["qualified_groups"] * offer["depicted_high_seller_share"])
                # Allow estimated ordinary churn during the following full year.
                target_by_2035 = ceil(all_year_required / (1 - case["churn"])) + offer["high_prepared_adjacent_us"]
            us, exports = plan_account_sales(
                offer, case, target - 1 if target_by_2035 else target,
                active_target=target_by_2035, robotics_delay=case_name == "robotics_delay",
            )
            if case_name == "capability_delay":
                if name == "binding_hq":
                    for yr in range(target - 2, target + 1):
                        us[yr - 1] = round(us[yr - 1] * 0.45)
                        exports[yr - 1] = round(exports[yr - 1] * 0.45)
            rows = list(simulate(term, offer, case, us, exports))
            prefixes = {"offer": name, "scenario": case_name}
            annual.extend({**prefixes, **row} for row in rows)
            score_year, last = rows[target - 1], rows[-1]
            business.append({
                **prefixes, "us_active_2035": rows[target-2]["us_active_end"],
                "us_active_2036": score_year["us_active_end"], "export_active_2036": score_year["non_us_active_end"],
                "revenue_2036": score_year["revenue_us"] + score_year["revenue_non_us"],
                "cash_2036": score_year["cash_flow_before_tax_debt"], "npv_10y": last["npv_including_year_zero"],
                "peak_cash_deficit": last["peak_cash_deficit"],
            })
            if target_by_2035:
                start = rows[target-2]["us_active_end"]
                estimated_ready = max(0, round((start - offer["high_prepared_adjacent_us"]) * (1 - case["churn"])))
                readiness.append({
                    "offer": name, "seller_required_full_year_firms": all_year_required,
                    "modeled_paid_2035": start, "adjacent_prepared_2035": offer["high_prepared_adjacent_us"],
                    "modeled_contracts_retained_2036": estimated_ready if all_year_required else 0,
                    "new_2036_not_counted": score_year["new_us_accounts"],
                    "additional_2035_slots_needed": max(0, target_by_2035 - start),
                })
    return annual, business, readiness


def main():
    settings = json.loads((HERE / "assumptions.json").read_text())
    ledger, rules = score_fixtures()
    national = national_rows(settings["national"])
    annual, business, readiness = business_rows(settings, national)
    for file, rows in {
        "fixture_original_ledger": ledger, "authority_scores": rules, "national_uptake": national,
        "sample_examples": list(sample_examples()), "annual_business": annual,
        "business_summary": business, "depicted_supplier_readiness": readiness,
    }.items():
        write_rows(HERE / "projections" / f"{file}.csv", rows)
    counts = Counter(r["window"] for r in rules if r["passed"])
    print(f"Synthetic authority passes: {dict(counts)}")
    for row in national:
        print(f"{row['case']}: {row['qualified_groups']} original groups ({row['modeled_prevalence']:.2%})")


if __name__ == "__main__":
    main()
