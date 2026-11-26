"""Synthetic paid comparison panel and independent prestige trials."""

from collections import defaultdict
from math import sqrt
from random import Random
from statistics import mean, variance


def weighted_median(offers, equal_platform=False):
    if not offers:
        return 0.0
    platform_orders = defaultdict(int)
    for row in offers:
        platform_orders[row["supplier_group"]] += row["paid_human_orders"]
    ordered = sorted(offers, key=lambda row: row["ratio"])
    weights = [
        row["paid_human_orders"] / platform_orders[row["supplier_group"]]
        if equal_platform else row["paid_human_orders"] for row in ordered
    ]
    stop = sum(weights) / 2
    accumulated = 0
    for row, weight in zip(ordered, weights, strict=True):
        accumulated += weight
        if accumulated >= stop - 1e-12:
            return row["ratio"]
    return ordered[-1]["ratio"]


def interval(offers, rng):
    if not offers:
        return 0.0, 0.0
    groups = defaultdict(list)
    for r in offers:
        groups[r["supplier_group"]].append(r)
    draws = []
    for _ in range(480):
        sample = [
            rng.choice(group) for group in groups.values() for _ in group
        ]
        draws.append(weighted_median(sample))
    draws.sort()
    return draws[12], draws[467]


def trial(rng, method, design_effect):
    sample_n = 1600 if method == "public_private_choice" else 850
    if method == "public_private_choice":
        control = [int(rng.random() < .38) for _ in range(sample_n)]
        treatment = [int(rng.random() < .38 + design_effect) for _ in range(sample_n)]
        effect = mean(treatment) - mean(control)
        standard_error = sqrt((variance(control) + variance(treatment)) / sample_n)
        gate = .10
    else:
        control = [rng.gauss(0, 1) for _ in range(sample_n)]
        treatment = [rng.gauss(design_effect, 1) for _ in range(sample_n)]
        pooled_sd = sqrt((variance(control) + variance(treatment)) / 2)
        effect = (mean(treatment) - mean(control)) / pooled_sd
        standard_error = sqrt(2 / sample_n + effect**2 / (4*sample_n-4))
        gate = .25
    lower, upper = effect - 1.96 * standard_error, effect + 1.96 * standard_error
    return sample_n, effect, lower, upper, effect >= gate and lower > 0


def generate_pairs(name, spec, case, slot):
    rng = Random(74120 + slot)
    n = case["pairs"][slot]
    count = case["panel_human_orders"][slot]
    ratio = case["price_ratio"][slot]
    free = case.get("free_fraction", [.12,.12,.12])[slot]
    audit_failure = case.get("audit_failure", [.06,.06,.06])[slot]
    for index in range(n+12):
        group = index % 4
        niche = index % 5 in (0, 1)
        category_adjustment = .18 if niche else -.08
        denominator = round(spec["comparator_ticket"] * rng.uniform(.65, 1.36), 2)
        bundle_only = index >= n + 6
        has_paid_comparator = rng.random() >= free
        verified = rng.random() >= audit_failure
        quality_matched = index < n + 6
        noise = rng.gauss(0,.061)
        human = round(denominator * (ratio + category_adjustment + noise + .014 * (group-1.5)
                                    + (.26 if bundle_only else 0)), 2)
        scale = denominator if has_paid_comparator else 0
        order_weight = (1.62,1.09,.93,.75)[group] * rng.uniform(.66,1.32)
        orders = round(count / n * order_weight)
        yield {
            "class": name, "pair": f"{slot+1}-{index+1:03}", "supplier_group": f"{name}-{group+1}",
            "niche": niche,"authenticated": verified,"quality_and_mode_matched": quality_matched,
            "bundle_only": bundle_only,"human_paid_price": human,"scalable_paid_price": scale,
            "paid_human_orders":orders,"paid_scalable_orders":round(orders * rng.uniform(.24,1.19)) if scale else 0,
            "ratio":round(human/scale,7) if scale else "","human_minus_scalable":round(human-scale,2),
        }


def audit_case(name, case, classes):
    tables, pairs, statuses = [], [], []
    for i, (market, design) in enumerate(classes.items()):
        generated = list(generate_pairs(market, design, case, i))
        pairs.extend({"case": name, **r} for r in generated)
        eligible = [r for r in generated if r["authenticated"] and r["quality_and_mode_matched"] and r["paid_scalable_orders"] > 0]
        niche = [r for r in eligible if r["niche"]]
        bundle = [r for r in generated if r["authenticated"] and r["bundle_only"] and r["paid_scalable_orders"] > 0]
        free = [r for r in generated if r["authenticated"] and r["quality_and_mode_matched"] and not r["paid_scalable_orders"]]
        groups = {r["supplier_group"] for r in eligible}
        human_orders = sum(r["paid_human_orders"] for r in eligible)
        scalable_orders = sum(r["paid_scalable_orders"] for r in eligible)
        largest_group_share = max(
            (sum(r["paid_human_orders"] for r in eligible if r["supplier_group"] == g) / human_orders for g in groups),
            default=0,
        )
        p = weighted_median(eligible)
        low, high = interval(eligible, Random(74210 + i))
        usable = len(eligible) >= 50 and len(groups) >= 2 and human_orders >= 10000 and scalable_orders >= 1000
        broad = usable and p >= 1.30 and low >= 1.30
        unresolved = usable and low < 1.30 <= high
        niche_p = weighted_median(niche)
        niche_lo, niche_hi = interval(niche, Random(74280 + i))
        qualified_niche = (len(niche) >= 20 and sum(r["paid_human_orders"] for r in niche) >= 1000
                           and len({r["supplier_group"] for r in niche}) >= 2
                           and niche_p >= 1.30 and niche_lo >= 1.30)
        n, effect, effect_low, effect_high, social = trial(Random(74356+i), design["status_test"], case["trial_effect"][i])
        statuses.append({
            "case": name,"class": market,"preregistered_measure":design["status_test"],"sample_per_arm":n,
            "estimate":round(effect,6),"lower_95":round(effect_low,6),"upper_95":round(effect_high,6),"meets_gate":social,
        })
        tables.append({
            "case": name, "class": market, "eligible_pairs": len(eligible),
            "supplier_groups":len(groups),"largest_group_human_order_share":round(largest_group_share,6),
            "weighted_human_orders":human_orders,"paid_scalable_orders":scalable_orders,
            "matched_price_ratio":round(p,6),"price_lower_95":round(low,6),"price_upper_95":round(high,6),
            "equal_platform_ratio":round(weighted_median(eligible,True),6),
            "positive_comparator_bundle_pairs":len(bundle),"separate_bundle_ratio":round(weighted_median(bundle),6),
            "free_comparator_pairs":len(free),"free_pair_mean_absolute_dollar_gap":round(mean(r["human_minus_scalable"] for r in free),2) if free else 0,
            "niche_pairs":len(niche),"niche_ratio":round(niche_p,6),"niche_lower_95":round(niche_lo,6),"niche_upper_95":round(niche_hi,6),
            "broad_price_gate":broad,"price_interval_straddles":unresolved,"niche_gate":broad or qualified_niche,
            "status_gate":social,"same_class_joint":broad and social,
        })
    return tables,pairs,statuses


def resolve(name, rows):
    broad = sum(r["broad_price_gate"] for r in rows)
    joint = sum(r["same_class_joint"] for r in rows)
    niche = sum(r["niche_gate"] for r in rows)
    possible_broad = broad + sum(r["price_interval_straddles"] for r in rows)
    possible_joint = joint + sum(r["price_interval_straddles"] and r["status_gate"] for r in rows)
    if joint >= 2:
        result = "broad_price_and_status"
    elif possible_joint >= 2:
        result = "joint_unresolved"
    elif broad >= 2:
        result = "broad_price_only"
    elif possible_broad >= 2:
        result = "broad_price_unresolved"
    elif niche:
        result = "niche"
    else:
        result = "insufficient_qualifying_evidence"
    return {"case":name,"broad_price_classes":broad,"verified_joint_classes":joint,"niche_classes":niche,
            "price_classes_with_intervals_crossing_1_30":possible_broad-broad,"result":result}
