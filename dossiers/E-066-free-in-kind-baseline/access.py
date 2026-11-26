"""Synthetic observed cohort, marginals and all-module availability tests."""

from collections import Counter
from itertools import combinations

FULL = 0b1111
TWO_CORE = 0b0011
N = 1000
TWO_MISSES = tuple(sum(1 << i for i in pair) for pair in combinations(range(4), 2))


def original_months():
    return [f"2035-{m:02}" for m in (10, 11, 12)] + [f"2036-{m:02}" for m in range(1, 10)]


def persistent_mask(case, region_index, individual):
    territory = region_index >= 9
    if case == "excluded_territory" and region_index == 10:
        return 0
    if case.startswith("targeted"):
        sizes = (125, 72, 115) if case == "targeted_base" else (180, 110, 165)
        food, housing, care = sizes
        if individual < housing:
            return TWO_CORE
        if individual < food:
            return 0b0001
        return 0b1000 if individual < food + care else 0
    if case == "bounded_exact":
        if individual < (18 if territory else 140):
            return FULL
        if individual < 205:
            return 0b0001 | 0b1000
        return 0
    if case == "substitution_two_core":
        return TWO_CORE if individual < (400 if territory else 550) else 0
    if case == "substitution_all_four":
        if individual < (630 if territory else 870):
            return FULL
        return FULL ^ TWO_MISSES[individual % len(TWO_MISSES)]
    if case == "uneven_divisions" and region_index == 7:
        cutoff = 420
    elif case == "territorial_access_gap" and region_index == 13:
        cutoff = 340
    elif territory:
        cutoff = (820, 740, 700, 640, 560)[region_index - 9]
    else:
        cutoff = (895, 892, 872, 894, 880, 868, 881, 900, 888)[region_index]
    if individual < cutoff:
        return FULL
    return FULL ^ TWO_MISSES[individual % len(TWO_MISSES)]


def score_regions(config, case):
    ledger = []
    for index, (region, people) in enumerate(config["regions"].items()):
        continuity = Counter()
        monthly = [0] * 12
        for i in range(N):
            if case == "rotating_access":
                # An 8% outage in a different part of the original panel each month.
                masks = [FULL ^ 0b0100 if m * 80 <= i < (m + 1) * 80 else FULL for m in range(12)]
            else:
                masks = [persistent_mask(case, index, i)] * 12
            stable = FULL
            for j, mask in enumerate(masks):
                stable &= mask
                monthly[j] += mask == FULL
            continuity[stable] += 1
        capabilities = [sum(count for mask, count in continuity.items() if mask & (1 << p)) / N for p in range(4)]
        lower = max(0, sum(capabilities) - 3)
        joint = continuity[FULL] / N
        linked = case != "high_marginals_only"
        ledger.append({
            "case": case, "region": region, "territory": index >= 9, "original_population": people,
            **dict(zip(config["modules"], capabilities, strict=True)),
            "lowest_month_joint": min(monthly) / N if linked else "",
            "continuous_same_person_joint": joint if linked else "",
            "marginal_lower": round(lower, 8), "marginal_upper": min(capabilities),
            "two_exact_core_functions_linked": sum(count for m, count in continuity.items() if m & TWO_CORE == TWO_CORE) / N if linked else "",
        })
    return ledger


def weighted(records, field):
    return sum(r["original_population"] * r[field] for r in records) / sum(r["original_population"] for r in records)


def resolutions(config):
    regional, summary = [], []
    population = sum(config["regions"].values())
    for case in config["rollout_cases"]:
        ledger = score_regions(config, case)
        regional.extend(ledger)
        divisions = [r for r in ledger if not r["territory"]]
        territories = [r for r in ledger if r["territory"]]
        linked = case != "high_marginals_only"
        universal_law = case not in ("targeted_base", "targeted_central", "bounded_exact", "excluded_territory")
        funded = case != "lapsed_funding"
        substitutes = case == "substitution_all_four"
        repeated_use = case != "high_marginals_only"
        as_lower = "continuous_same_person_joint" if linked else "marginal_lower"
        as_upper = "continuous_same_person_joint" if linked else "marginal_upper"
        uncertain = False
        lower, upper = (weighted(ledger, key) for key in (as_lower, as_upper))
        division_low, division_high = (min(r[key] for r in divisions) for key in (as_lower, as_upper))
        territory_low = min(r[as_lower] for r in territories)
        if universal_law and funded and not substitutes:
            uncertain = lower < .80 <= upper and division_high >= .50
        full = universal_law and funded and not substitutes and lower >= .80 and division_low >= .50
        proved_bounded = funded and not substitutes and linked and repeated_use and lower >= .10
        two_exact = weighted(ledger, "two_exact_core_functions_linked") if linked else None
        partial = funded and ((two_exact is not None and two_exact >= .50)
                              or (substitutes and universal_law and lower >= .80 and division_low >= .50))
        outcome = ("national_exact" if full else "national_unresolved" if uncertain else
                   "bounded_exact" if proved_bounded else "partial_or_substituted" if partial else "targeted_or_residual")
        summary.append({
            "case": case, "legal_universal_eligibility": universal_law,
            "continuing_funding": funded, "record_linked": linked, "substituted_ground_and_clinician": substitutes,
            "repeated_operating_use_fixture": repeated_use,
            "residents": population, "joint_lower": round(lower, 8), "joint_upper": round(upper, 8),
            "minimum_division_lower": round(division_low, 8), "minimum_division_upper": round(division_high, 8),
            "minimum_territory_lower": round(territory_low, 8),
            "weighted_two_exact_core": "" if two_exact is None else round(two_exact, 8),
            "national_exact_pass": full, "national_territorial_50pct_variant": full and territory_low >= .50,
            "bounded_exact_eligible_to_score": proved_bounded,
            "partial_or_substituted_eligible_to_score": partial,
            "most_advanced_resolved_branch": outcome,
            **{f"national_{name}_scope": round(weighted(ledger, name), 8) for name in config["modules"]},
            **{f"individual_{name}_pass": (
                universal_law and funded and not (substitutes and name in ("mobility", "primary_care"))
                and weighted(ledger, name) >= .80 and min(r[name] for r in divisions) >= .50
            ) for name in config["modules"]},
        })
    return regional, summary


def service_examples():
    """Illustrative observed requests. Test availability facts independently of funding."""
    examples = {
        "food": [
            ("basket_available", 0, True, True, 100, 100),
            ("mandatory_handling_charge", 7, True, True, 100, 100),
            ("stockout_restricts_quantity", 0, True, True, 74, 100),
        ],
        "housing": [
            ("suitable_move_offer_day_90", 0, True, True, 90, 90),
            ("suitable_move_offer_day_91", 0, True, True, 91, 90),
            ("voucher_with_no_available_dwelling", 0, False, True, 84, 90),
            ("existing_home_paid_privately", 640, True, True, 0, 90),
        ],
        "mobility": [
            ("useful_round_trip_with_connection", 0, True, True, 49, 50),
            ("round_trip_exceeds_distance_limit", 0, True, True, 51, 50),
            ("expired_weather_cancellation_no_recovery", 0, False, True, 36, 50),
            ("aircraft_capacity_privately_reserved", 0, False, True, 42, 50),
        ],
        "primary_care": [
            ("machine_assesses_and_licensed_escalation", 0, True, True, 4, 7),
            ("software_books_only", 0, True, False, 2, 7),
            ("required_point_of_care_fee", 20, True, True, 1, 7),
            ("no_timely_routine_followup", 0, True, True, 15, 7),
        ],
    }
    for module, entries in examples.items():
        for name, fee, ready, function, observed, comparison in entries:
            passes_threshold = observed >= comparison if module == "food" else observed <= comparison
            yield {
                "module": module, "fixture": name, "mandatory_charge_dollars": fee,
                "real_actionable_offer": ready, "correct_service_function": function,
                "observed_quantity_distance_or_days": observed, "illustrative_compare_threshold": comparison,
                "qualifies": fee == 0 and ready and function and passes_threshold,
            }
