"""Replay a weighted demographic cohort and complete fiscal counterfactuals."""

from calendar import monthrange
from dataclasses import asdict, dataclass
from datetime import date
from itertools import permutations
from statistics import mean


@dataclass(frozen=True)
class Cell:
    age: int
    stock: float
    hazard: float
    assets: float
    policy_rate: float


def gross(cells):
    return sum(c.stock * c.hazard * c.assets for c in cells)


def net(cells):
    return sum(c.stock * c.hazard * c.assets * (1 - c.policy_rate) for c in cells)


def weighted_death_age(cells):
    half = sum(c.stock * c.hazard for c in cells) / 2
    cumulative = 0
    for c in sorted(cells, key=lambda item: item.age):
        cumulative += c.stock * c.hazard
        if cumulative >= half:
            return c.age
    raise ValueError("The original cohort has no deaths.")


def shapley(base, future, metrics, new_measure):
    contributions = dict.fromkeys(metrics, 0.0)
    orders = list(permutations(metrics))
    for order in orders:
        updated = set()
        previous = new_measure(base)
        for field in order:
            updated.add(field)
            recomputed = [
                Cell(**{key: (getattr(f, key) if key in updated else value) for key, value in asdict(b).items()})
                for b, f in zip(base, future)
            ]
            current = new_measure(recomputed)
            contributions[field] += (current - previous) / len(orders)
            previous = current
    return contributions


def old_fiscal(cells, baseline_policy):
    return [Cell(c.age, c.stock, c.hazard, c.assets, baseline_policy) for c in cells]


def scored_rows(settings):
    b = settings["baseline"]
    baseline = [
        Cell(age, stock, (b["ages_sex_mix_male"] * male + (1 - b["ages_sex_mix_male"]) * female)
                        * b["hazard_relative_to_ssa"], assets, b["policy_rate"])
        for age, male, female, stock, assets in settings["age_profile"]
    ]
    original_national = net(baseline) + b["other_family_bequests"]
    daily, states, decomposed, rollup = [], {}, [], []
    for name, values in settings["scenario"].items():
        s = {**states.get(values.get("inherit"), {}), **values}
        states[name] = s
        before_scaling = [
            Cell(c.age, c.stock * pop, c.hazard * hazard, c.assets * s["assets"], s["policy_rate"])
            for c, pop, hazard in zip(baseline, s["stock"], s["hazards"])
        ]
        scale = 1
        if "target_national_bequest_decline" in s:
            target_wealthy_net = original_national * (1 - s["target_national_bequest_decline"]) - s["other_family_bequests"]
            if target_wealthy_net <= 0:
                raise ValueError("The assumed other-family receipts exceed the depicted target.")
            scale = target_wealthy_net / net(before_scaling)
        future = [Cell(c.age, c.stock, c.hazard * scale, c.assets, c.policy_rate) for c in before_scaling]
        wealthy_gross_drop = gross(baseline) - gross(future)
        wealthy_net_drop = net(baseline) - net(future)
        mortality_contribution = gross(future) - gross([
            Cell(f.age, f.stock, c.hazard, f.assets, f.policy_rate) for c, f in zip(baseline, future)
        ])
        fixed_fiscal_contribution = net(old_fiscal(future, b["policy_rate"])) - net(future)
        mortality_share = -mortality_contribution / wealthy_gross_drop if wealthy_gross_drop > 0 else 0
        fiscal_share = fixed_fiscal_contribution / wealthy_net_drop if wealthy_net_drop > 0 else 0
        sensitivity = settings["sensitivity"]
        uncertainty = sensitivity["hazard_and_coverage_margin"] * gross(future)
        mortality_lower = max(0, -mortality_contribution - uncertainty) / (wealthy_gross_drop + uncertainty) if wealthy_gross_drop > 0 else 0
        fiscal_lower = fiscal_share * (1 - sensitivity["policy_attribution_haircut"]) if fiscal_share > 0 else 0
        for metric, items in (
            ("gross", shapley(baseline, future, ("stock", "hazard", "assets"), gross)),
            ("net", shapley(baseline, future, ("stock", "hazard", "assets", "policy_rate"), net)),
        ):
            decomposed.extend({"scenario": name, "series": metric, "factor": factor, "contribution": round(value)}
                              for factor, value in items.items())
        maturity = []
        for label, years, cells, spec in (
            ("original", (2024, 2025, 2026), baseline, b),
            ("future", (2034, 2035, 2036), future, s),
        ):
            bucket = []
            for year, velocity, value in zip(years, (0.98, 1.0, 1.02), (0.97, 1.0, 1.04)):
                bequests = (net(cells) + spec["other_family_bequests"]) * velocity
                gifts = spec["lifetime_gifts"] * velocity
                assets = spec["national_household_wealth"] * value
                row = {
                    "scenario": name, "window": label, "year": year,
                    "wealthy_expected_weighted_deaths": round(sum(c.stock * c.hazard for c in cells) * velocity),
                    "wealthy_median_age_at_death": weighted_death_age(cells), "receipt_median_age": spec["recipient_median_age"],
                    "wealthy_gross_receipts": round(gross(cells) * velocity), "wealthy_net_receipts": round(net(cells) * velocity),
                    "national_bequests": round(bequests), "national_gifts": round(gifts),
                    "national_combined": round(bequests + gifts), "national_household_wealth": round(assets),
                    "bequests_as_wealth_share": round(bequests / assets, 10),
                    "weighted_missing_value_band": spec["missing_weighted_value_band"],
                }
                daily.append(row)
                bucket.append(row)
            maturity.append(bucket)
        orig, later = maturity
        old_band, new_band = b["missing_weighted_value_band"], s["missing_weighted_value_band"]
        def remaining(field):
            return mean(r[field] for r in later) / mean(r[field] for r in orig)

        bequests_index = remaining("national_bequests")
        ratio_index = remaining("bequests_as_wealth_share")
        combined = remaining("national_combined")
        adverse = (1 + new_band) / (1 - old_band)
        age_delta = weighted_death_age(future) - weighted_death_age(baseline)
        bequest_pass = max(bequests_index, ratio_index) * adverse <= .8
        combined_pass = combined * adverse < .90
        gross_and_survival = wealthy_gross_drop > uncertainty and age_delta >= 3 and mortality_lower >= .20
        fiscal_pass = wealthy_net_drop > 0 and fiscal_lower >= .20
        overall = bequest_pass and combined_pass and gross_and_survival and fiscal_pass
        gift_ceiling = ""
        if "target_combined_decline" in s:
            gift_ceiling = round(
                mean(r["national_combined"] for r in orig) * (1 - s["target_combined_decline"])
                - mean(r["national_bequests"] for r in later)
            )
        rollup.append({
            "scenario": name, "mortality_backsolve_multiplier_on_shaped_hazards": round(scale, 6),
            "baseline_real_bequest": round(mean(r["national_bequests"] for r in orig)),
            "future_real_bequest": round(mean(r["national_bequests"] for r in later)),
            "bequest_change": round(bequests_index - 1, 6), "bequest_to_wealth_change": round(ratio_index - 1, 6),
            "combined_change": round(combined - 1, 6),
            "gift_ceiling_for_depicted_combined_target": gift_ceiling,
            "least_favorable_bequest_change": round(bequests_index * adverse - 1, 6),
            "least_favorable_combined_change": round(combined * adverse - 1, 6),
            "wealthy_median_death_age_change": age_delta, "national_median_receipt_age_change": s["recipient_median_age"] - b["recipient_median_age"],
            "wealthy_gross_decline": round(wealthy_gross_drop), "wealthy_net_decline": round(wealthy_net_drop),
            "age_standardized_lower_hazard_effect": round(-mortality_contribution), "mortality_share_gross_decline": round(mortality_share, 6),
            "illustrative_mortality_share_lower": round(mortality_lower, 6),
            "higher_tax_holding_future_assets_fixed": round(fixed_fiscal_contribution), "fiscal_share_net_decline": round(fiscal_share, 6),
            "illustrative_fiscal_share_lower": round(fiscal_lower, 6),
            "e061_share_of_fiscal_effect": s["e061_fraction_of_incremental_burden"],
            "bequest_bounds_pass": bequest_pass, "combined_bounds_pass": combined_pass,
            "mortality_and_age_pass": gross_and_survival, "fiscal_pass": fiscal_pass,
            "full_synthetic_gate": overall,
            "exact_e061_gate": overall and s["e061_live"] and s["e061_fraction_of_incremental_burden"] >= .50,
            "stable_combined_point_case": combined >= .90,
            "later_recipient_age_point_case": s["recipient_median_age"] - b["recipient_median_age"] >= 3,
        })
    return daily, decomposed, rollup


def dynasty_example(settings):
    example = settings["dynastic_example"]
    baseline_retention = 1 - settings["baseline"]["policy_rate"]
    asset_and_policy = example["asset_factor"] * example["new_tax_retention"] / baseline_retention
    fallback_limit = (1 - example["target_bequest_decline"]) / asset_and_policy
    return {
        **example, "required_hazard_factor_maximum": round(fallback_limit, 6),
        "net_bequest_decline_if_chosen_factor": round(1 - asset_and_policy * example["chosen_hazard_factor"], 6),
    }


def end_36_months(death):
    return date(death.year + 3, death.month, min(death.day, monthrange(death.year + 3, death.month)[1]))


def transfer_fixture():
    """Dated test events with one fixture ledger shared across both original cohorts."""
    return [
        ("B1", "D1", date(2024, 2, 29), date(2027, 2, 28), "descendant", 30, "right", "T1", 850_000, 26_000, 15_000),
        ("B2", "D1", date(2024, 2, 29), date(2027, 3, 1), "descendant", 30, "settlement", "T2", 100_000, 0, 0),
        ("B3", "D1", date(2024, 2, 29), date(2026, 3, 1), "spouse", 20, "settlement", "T3", 600_000, 0, 0),
        ("B4", "D1", date(2024, 2, 29), date(2025, 3, 1), "charity", 0, "settlement", "T4", 250_000, 0, 0),
        ("B5", "D2", date(2036, 12, 31), date(2039, 12, 31), "other_family", 15, "right", "T5", 475_000, 5_000, 10_000),
        ("B6", "D2", date(2036, 12, 31), date(2040, 1, 1), "descendant", 40, "settlement", "T6", 235_000, 0, 0),
        ("B7", "D2", date(2036, 12, 31), date(2037, 1, 1), "other_family", 14, "settlement", "T7", 200_000, 0, 0),
        ("B8", "D2", date(2036, 12, 31), date(2039, 4, 15), "descendant", 34, "right", "T8", 800_000, 40_000, 30_000),
        ("B9", "D2", date(2036, 12, 31), date(2039, 6, 15), "descendant", 34, "same_right_distribution", "T8", 250_000, 0, 0),
        ("G1", "D2", date(2036, 12, 31), date(2036, 5, 1), "descendant", 34, "lifetime", "T9", 700_000, 0, 0),
        ("G2", "D3", None, date(2035, 6, 30), "descendant", 21, "unfunded", "T10", 420_000, 0, 0),
        ("G3", "D3", None, date(2034, 8, 1), "other_family", 22, "education", "T11", 75_000, 0, 0),
        ("G4", "D3", None, date(2035, 8, 1), "descendant", 28, "housing_increment", "T12", 130_000, 0, 0),
        ("B10", "D4", date(2037, 1, 1), date(2037, 1, 2), "descendant", 44, "settlement", "T13", 135_000, 0, 0),
        ("B11", "D2", date(2036, 12, 31), date(2037, 1, 2), "unknown", 0, "settlement", "T14", 300_000, 0, 0),
    ]


def score_transfers(events):
    valid_windows = set(range(2024, 2027)) | set(range(2034, 2037))
    recognized = set()
    pending = []
    for key, donor, death, posted, relation, age_gap, kind, claim, gross_amount, tax, costs in sorted(events, key=lambda r: r[3]):
        relative = relation == "descendant" or (relation == "other_family" and age_gap >= 15)
        in_death_window = bool(death and death.year in valid_windows and death <= posted <= end_36_months(death))
        status = "excluded"
        alternate = baseline = unresolved = 0
        value = gross_amount - tax - costs
        if relation == "unknown" and in_death_window:
            status = "unresolved_recipient"
            unresolved = value
        elif relative and claim not in recognized:
            if kind in ("lifetime", "education", "housing_increment") and posted.year in valid_windows:
                if death is None or posted < death:
                    status = "lifetime"
                    alternate = value
                    baseline = value if kind == "lifetime" else 0
            elif kind in ("right", "settlement") and in_death_window:
                status = "bequest"
                baseline = alternate = value
        elif claim in recognized:
            status = "already_counted_right"
        if status in ("bequest", "lifetime"):
            recognized.add(claim)
        pending.append({
            "event": key, "donor": donor, "death": death, "receipt": posted,
            "relation": relation, "age_gap": age_gap, "kind": kind, "economic_right": claim,
            "gross_amount": gross_amount, "incremental_transfer_tax": tax, "administrative_deduction": costs,
            "status": status, "original_value": baseline, "education_and_housing_variant": alternate,
            "unresolved_original_value": unresolved,
        })
    return pending
