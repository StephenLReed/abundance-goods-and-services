"""Model synthetic quarter averaging and reproduce original-scope appraisal gates."""

import calendar
from collections import Counter
from datetime import date, timedelta
from fractions import Fraction
from math import ceil
from random import Random

YEARS = (2035, 2036)
CASES = (
    "complete", "compact_wealth_route", "private_error", "blocked_references", "owner_duplicate",
    "owner_unverified", "shared_reviewer", "qa_without_appeals", "second_cycle_late", "nonbinding",
    "disclosure_failure",
)


def daily_example(year):
    """Keep different exposures on effective days, with an auditable daily ledger."""
    explicit_july_private = 400_000_000
    explicit_september_private = 460_000_000
    last_market_quote = Fraction(104)
    dividend_ex_day = 65
    while (date(year, 7, 1) + timedelta(days=dividend_ex_day)).weekday() >= calendar.SATURDAY:
        dividend_ex_day += 1
    for i in range(92):
        day = date(year, 7, 1) + timedelta(days=i)
        if day.weekday() < calendar.SATURDAY:
            market_quote = Fraction(104 + i // 8)
            if i >= dividend_ex_day:
                market_quote -= Fraction(3, 25)
            last_market_quote = market_quote
        else:
            market_quote = None
        split = 2 if i >= 55 else 1
        share_price = Fraction(last_market_quote, split)
        dividend_cash = 120_000 if i >= dividend_ex_day else 0
        shares = 1_000_000 * split
        parent_share = Fraction(3, 5) if i < 62 else Fraction(7, 10)
        person_share = Fraction(7, 20)
        private_reference = explicit_july_private + Fraction(i, 91) * (
            explicit_september_private - explicit_july_private
        )
        yield {
            "date": day, "exchange_quote_on_market_day_normalized": "" if market_quote is None else float(market_quote),
            "carried_quote_in_actual_share_units": float(share_price), "equity_shares": shares,
            "quoted_position": round(shares * share_price), "related_dividend_cash": dividend_cash,
            "private_root_value": round(private_reference), "person_share_of_parent": float(person_share),
            "parent_share_of_private_interest": float(parent_share),
            "private_terminal_person_right": round(private_reference * parent_share * person_share),
        }


def audit_fixture(case, year):
    rng = Random(year + 19)
    for i in range(120):
        private = i >= 60
        owner = f"owner-{i % 38:02}"
        reviewer = f"reviewer-{(i * 5 + i // 19) % 13:02}"
        multiplier = 1 + rng.randrange(6)
        original = (3_000_000 if private else 2_000_000) * multiplier
        sampling_weight = 1.25 if private else 2.0
        error = rng.choice((-1, 1)) * rng.uniform(0.02, 0.08 if private else 0.05)
        if case == "private_error" and private:
            error = rng.uniform(0.15, 0.23) * (-1 if i % 2 else 1)
        unavailable = case == "blocked_references" and 67 <= i < 91
        contested = case == "owner_unverified" and 73 <= i < 94
        duplicate = original if case == "owner_duplicate" and 71 <= i < 78 else 0
        yield {
            "case": case, "year": year, "position": f"{year}-position-{i + 1:03}", "owner": owner,
            "primary_reviewer": reviewer, "layer_count": 1 + i % 3, "claim": "minority" if i % 3 else "control",
            "unquoted": private, "sampling_weight": sampling_weight, "original_value": original,
            "benchmark": "" if unavailable else original,
            "relative_reference_band": "" if unavailable else (0.065 if private else 0.005),
            "estimate": round(original * (1 + error)), "attribution_complete": not contested,
            "excess_duplicated": duplicate,
        }


def usable(row):
    return row["benchmark"] != "" and row["benchmark"] >= 1_000_000 and row["relative_reference_band"] < 0.10


def ratios(rows):
    """Calculate coverage plus the reference-weighted absolute and signed errors."""
    original = sum(r["sampling_weight"] * r["original_value"] for r in rows)
    reference = sum(r["sampling_weight"] * r["benchmark"] for r in rows if usable(r))
    covered = sum(r["sampling_weight"] * r["original_value"] for r in rows if usable(r))
    absolute = sum(r["sampling_weight"] * abs(r["estimate"] - r["benchmark"]) for r in rows if usable(r))
    signed = sum(r["sampling_weight"] * (r["estimate"] - r["benchmark"]) for r in rows if usable(r))
    return covered / original, absolute / reference, signed / reference


def upper_limit(rows, *, draws=500):
    """Crossed owner/reviewer cluster resampling for illustration on the fixture."""
    owners = sorted({r["owner"] for r in rows})
    reviewers = sorted({r["primary_reviewer"] for r in rows})
    rng = Random(65031)
    values = []
    for _ in range(draws):
        owner_weights = Counter(rng.choices(owners, k=len(owners)))
        reviewer_weights = Counter(rng.choices(reviewers, k=len(reviewers)))
        outcome = base = missing = 0
        for row in rows:
            weight = row["sampling_weight"] * owner_weights[row["owner"]] * reviewer_weights[row["primary_reviewer"]]
            if usable(row):
                outcome += weight * abs(row["estimate"] - row["benchmark"])
                base += weight * row["benchmark"]
            else:
                missing += weight * row["original_value"]
        if base:
            values.append((outcome / base, (outcome + 0.45 * missing) / (base + missing)))
    limit_index = ceil(len(values) * .95) - 1
    return sorted(v[0] for v in values)[limit_index], sorted(v[1] for v in values)[limit_index]


def review_fixture(case, year):
    for i in range(12):
        genuine = i < 3 and case != "qa_without_appeals"
        original_value = 80_000_000 + i * 1_000_000
        revised = i % 3 == 0
        yield {
            "case": case, "year": year,
            "review": f"{case}-{year}-review-{i + 1:02}",
            "kind": "taxpayer" if genuine else "authorized_QA",
            "blind_independent_estimator": case != "shared_reviewer",
            "human_panel_can_correct": True, "reasoned_human_decision": True,
            "opened": date(year, 10, 9) + timedelta(days=i),
            "closed": date(year, 12, 16) + timedelta(days=i),
            "initial_assessed": original_value,
            "separate_review_estimate": original_value - (5_000_000 if revised else 1_000_000),
            "final_assessed": original_value - (5_000_000 if revised else 0),
            "reason": "correct disputed rights tier" if revised else "documented rights sustained",
        }


def score(case, year, rows, reviews):
    private = [r for r in rows if r["unquoted"]]
    coverage, error, bias = ratios(rows)
    private_coverage, private_error, private_bias = ratios(private)
    upper, adverse = upper_limit(rows)
    private_upper, private_adverse = upper_limit(private)
    eligible = sum(r["sampling_weight"] * r["original_value"] for r in rows)
    attribution = sum(r["sampling_weight"] * r["original_value"] for r in rows if r["attribution_complete"]) / eligible
    duplicate = sum(r["sampling_weight"] * r["excess_duplicated"] for r in rows) / eligible
    count, wealth = (52, 104_000_000_000) if case == "compact_wealth_route" else (520, 1_040_000_000_000)
    effective_date = date(year, 10, 2 if case == "second_cycle_late" and year == 2036 else 1)
    closed = [r for r in reviews if r["closed"] <= date(2038, 9, 30) and r["reasoned_human_decision"]]
    genuine = sum(r["kind"] == "taxpayer" for r in closed)
    review_count = len(closed)
    independent = all(r["blind_independent_estimator"] and r["human_panel_can_correct"] for r in closed)
    disclosure_ok = case != "disclosure_failure"
    public_obligation = case != "nonbinding"
    appraisal_pass = (
        len(rows) >= 100 and len(private) >= 40
        and attribution >= .95 and duplicate <= .01 and coverage >= .90 and private_coverage >= .80
        and max(upper, adverse) <= .10 and max(private_upper, private_adverse) <= .15
    )
    passes = (
        appraisal_pass and (count >= 500 or count >= 50 and wealth >= 100_000_000_000)
        and effective_date == date(year, 10, 1) and public_obligation
        and disclosure_ok and independent and review_count >= 10 and genuine >= 2
    )
    return {
        "case": case, "year": year, "date": effective_date, "owner_count": count,
        "unique_cohort_asset_value": wealth, "binding_public_assessment": public_obligation,
        "sample_positions": len(rows), "sample_private_positions": len(private),
        "reference_coverage": round(coverage, 6), "private_reference_coverage": round(private_coverage, 6),
        "attribution_value_share": round(attribution, 6), "duplicated_value_share": round(duplicate, 6),
        "weighted_absolute_error": round(error, 6), "signed_bias": round(bias, 6),
        "private_absolute_error": round(private_error, 6), "private_signed_bias": round(private_bias, 6),
        "upper95_error": round(upper, 6), "upper95_private_error": round(private_upper, 6),
        "upper95_adverse_error": round(adverse, 6), "upper95_private_adverse_error": round(private_adverse, 6),
        "disclosure_and_owner_access_verified": disclosure_ok,
        "independent_reviewer": independent, "closed_review_count": review_count, "genuine_closed_appeals": genuine,
        "corrected_reviews": sum(r["initial_assessed"] != r["final_assessed"] for r in closed),
        "mean_elapsed_days": round(sum((r["closed"] - r["opened"]).days for r in closed) / review_count, 2),
        "valuation_gates_passed": appraisal_pass, "cycle_passed": passes,
    }


def run_audits():
    ledger, review_ledger, cycles, qualified = [], [], [], []
    for case in CASES:
        scores = []
        for year in YEARS:
            sample = list(audit_fixture(case, year))
            reviews = list(review_fixture(case, year))
            ledger.extend(sample)
            review_ledger.extend(reviews)
            scores.append(score(case, year, sample, reviews))
        cycles.extend(scores)
        qualified.append({
            "case": case, "october_2035_passed": scores[0]["cycle_passed"],
            "october_2036_passed": scores[1]["cycle_passed"],
            "both_original_cycles_passed": all(s["cycle_passed"] for s in scores),
        })
    return ledger, review_ledger, cycles, qualified
