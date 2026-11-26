"""Replay E-032 adult reach, response capacity and ten-year cash projections."""

import argparse
import json
from math import ceil, prod
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def timely_action_rate(case):
    return prod(case[key] for key in ("delivery", "read_given_delivery", "action_given_read"))


def summarize(cfg, groups):
    adults = cfg["us_adults"]
    national = cfg["national_cases"]
    high = national["depicted_high"]
    affected = round(adults * prod(high["stages"]))
    action_rate = timely_action_rate(high)
    unique_completed_pairs = ceil(affected / 2)
    eligible_offers = ceil(unique_completed_pairs / action_rate)
    passive = cfg["passive"]
    true_offer_rate = passive["prevalence"] * passive["sensitivity"]
    false_offer_rate = (1 - passive["prevalence"]) * passive["illustrative_false_trigger_rate"]
    max_false_rate = true_offer_rate * (1 - passive["minimum_precision"]) / (
        passive["minimum_precision"] * (1 - passive["prevalence"])
    )
    lines = [
        "# E-032 coverage, human throughput and ten-year projections", "",
        f"U.S. adult sizing denominator is {adults:,} from the Census 2036 main series projection.", "",
        "| Case | 90-day qualified adult reach | Adults | Timely delivery / action / correct restraint |",
        "|---|---:|---:|---:|",
    ]
    for name, case in national.items():
        coverage = prod(case["stages"])
        lines.append(
            f"| {name} | {coverage:.2%} | {round(adults * coverage):,} | "
            f"{case['delivery']:.1%} / {timely_action_rate(case):.2%} / {case['restraint']:.1%} |"
        )
    lines.extend([
        "",
        f"Optimistic two previously uncounted adults per completed pair require {unique_completed_pairs:,} "
        f"distinct completed pair outcomes and approximately {eligible_offers:,} original eligible "
        "offers per 90 days. Repeated pairs and incomplete independently verified participation raise the requirement.",
        f"At the modeled prevalence and sensitivity, the illustrative false-trigger rate yields "
        f"{true_offer_rate / (true_offer_rate + false_offer_rate):.2%} precision. Achieving "
        f"{passive['minimum_precision']:.0%} precision requires a false-trigger rate no higher than {max_false_rate:.4%}.",
        "",
        "| Offer | Case | 2036 U.S. accounts | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak cash deficit, $m | NPV, $m |",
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    term = cfg["term"]
    target_year = cfg["target_year"] - term["first_year"] + 1
    high = cfg["national_cases"]["depicted_high"]
    high_share = prod(high["stages"])
    floor = cfg["high_context_minimums"]
    if (high_share < cfg["depicted_floor"] or high["delivery"] < floor["delivery"]
            or timely_action_rate(high) < floor["action"] or high["restraint"] < floor["restraint"]):
        raise ValueError("High case misses a depicted scale or service target.")
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                adult_share = cfg["us_adults"] * high_share * offer["high_footprint_share"]
                target = ceil(adult_share / offer["qualifying_adults_per_high_account"])
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            if target is not None and group[target_year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} cannot meet the high-case sponsor target.")
            groups[(label, name)] = group
    rows = [{"offer": offer, "case": case, **row} for (offer, case), group in groups.items() for row in group]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
