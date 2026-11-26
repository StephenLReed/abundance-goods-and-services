"""Replay E-302 qualified manufacturer adoption, production demand and ten-year cash."""

import argparse
import json
from math import ceil, isclose
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def product_target(cfg, case, offer, operating_year):
    company = cfg["reference_company"]
    survival = 1 - case["churn"]
    ramp = offer["central_us_new"]
    prior_active = sum(n * survival**(operating_year - year - 1) for year, n in enumerate(ramp[:operating_year - 1], 1))
    current_active = prior_active * survival + ramp[operating_year - 1]
    placement_rate = company["units_per_buyer_year"]
    target = company["minimum_us_placements"] * 2 / (1 + prior_active / current_active) / placement_rate
    return ceil(target)


def summarize(cfg, groups):
    company = cfg["reference_company"]
    original_months = company["prototype_months"] + company["tooling_months"] + company["qualification_months"]
    accelerated_months = original_months - company["prototype_months"] * (1 - company["ai_design_time_factor"])
    lines = [
        "# E-302 market, physical delivery and ten-year projections", "",
        "| Case | Share of eligible manufacturers with retained subsystem practice | Manufacturers | Independently qualifying AI-led manufacturers |",
        "|---|---:|---:|---:|",
    ]
    for label, case in cfg["market_cases"].items():
        share = case["retained_subsystem_practice"]
        lines.append(
            f"| {label} | {share:.0%} | {round(share * cfg['us_manufacturer_frame']):,} | "
            f"{case['illustrative_qualified_ai_led_manufacturers']} |"
        )
    design_savings = (
        company["annual_avoided_hours_per_family"] * company["loaded_engineering_hour"]
        - company["annual_added_verification_per_family"]
    ) * len(company["families"])
    lines.extend([
        "",
        f"Halving the assumed serial design stage changes {original_months} months to {accelerated_months:.0f}. "
        f"Added verification makes the net schedule {accelerated_months + company['additional_verification_months']:.0f} months.",
        f"The trial's illustrative annual incremental savings across three families are ${design_savings:,.0f} "
        "before compute, platform, warranty and capital effects.",
        "",
        "| Offer | Case | 2036 U.S. buyer accounts | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak cash deficit, $m | NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for (offer, label), group in groups.items():
        target = next(row for row in group if row["calendar_year"] == cfg["target_year"])
        last = group[-1]
        revenue = last["revenue_us"] + last["revenue_non_us"]
        lines.append(
            f"| {offer} | {label} | {target['us_active_end']:,} | "
            f"{last['us_active_end']:,} / {last['non_us_active_end']:,} | {revenue / 1e6:.2f} | "
            f"{last['variable_cash_cost'] / 1e6:.2f} / {last['fixed_cash_opex'] / 1e6:.2f} | "
            f"{last['peak_cash_deficit'] / 1e6:.2f} | {last['npv_including_year_zero'] / 1e6:.2f} |"
        )
    return "\n".join(lines) + "\n"


def validate_product_inputs(company, offer):
    families = company["families"].values()
    if len(families) < 3 or not isclose(sum(family["share"] for family in families), 1):
        raise ValueError("The high case needs three distinct priced product families.")
    for family in families:
        if family["illustrative_weighted_AI_share"] < 0.80 or family["illustrative_architecture_AI_share"] <= 0.50:
            raise ValueError("A planned high-case family misses the design authority thresholds.")
    for basis, fixed_key, offer_key in (
        ("price", "service_revenue_per_buyer_year", "annual_us_fee"),
        ("yield_adjusted_variable_cost", "service_cost_per_buyer_year", "annual_account_cost"),
    ):
        unit_average = sum(family["share"] * family[basis] for family in families)
        blended = unit_average * company["units_per_buyer_year"] + company[fixed_key]
        if not isclose(blended, offer[offer_key]):
            raise ValueError(f"{offer_key} must match the modeled family and service mix.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    term = cfg["term"]
    operating_year = cfg["target_year"] - term["first_year"] + 1
    high_market = cfg["market_cases"]["depicted_high"]
    high_subsystems = high_market["retained_subsystem_practice"] * cfg["us_manufacturer_frame"]
    validate_product_inputs(cfg["reference_company"], cfg["offers"]["product_company"])
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                if label == "product_company":
                    target = product_target(cfg, case, offer, operating_year)
                else:
                    target = ceil(high_subsystems * offer["high_subsystem_practice_share"])
            plan = plan_account_sales(
                offer, case, operating_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            if target is not None and group[operating_year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} misses the funded 2036 target.")
            if name == "depicted_high" and label == "product_company":
                prior = group[operating_year - 2]["us_active_end"]
                current = group[operating_year - 1]["us_active_end"]
                company = cfg["reference_company"]
                annual_units = (prior + current) * company["units_per_buyer_year"] / 2
                if annual_units < company["minimum_us_placements"]:
                    raise ValueError("High product volume misses the planned U.S. placements.")
            groups[(label, name)] = group
    rows = [{"offer": offer, "case": case, **row} for (offer, case), group in groups.items() for row in group]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
