"""Replay E-034 qualifying reach, assurance sensitivities and supplier cash."""

import argparse
import json
from math import ceil, log, log1p, prod
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def zero_report_months(incidence, detection, alpha):
    return ceil(log(alpha) / log1p(-incidence * detection))


def summarize(cfg, groups):
    adults = cfg["us_adults"]
    coverage = {name: prod(case["stages"]) for name, case in cfg["national_cases"].items()}
    audit = cfg["audit"]
    high_adults = round(adults * coverage["depicted_high"])
    months = high_adults * audit["high_months_per_qualified_adult"]
    threshold = audit["target_incidence"]
    lines = [
        "# E-034 coverage, assurance and ten-year projections", "",
        f"The market uses {adults:,} U.S. adults from the Census 2036 main series projection.", "",
        "| Case | Qualified adult reach before independent incident clearance | Adults |",
        "|---|---:|---:|",
    ]
    for name, share in coverage.items():
        lines.append(f"| {name} | {share:.2%} | {round(adults * share):,} |")
    lines.extend([
        "",
        f"High case modeled exposure for qualifying adults alone is {months:,} adult-months. "
        f"At the threshold, {round(months * threshold):,} affected adult-months are a rate equivalent. "
        "Independent verification requires the upper confidence bound to clear the threshold.",
        f"A single shared incident affecting {audit['correlated_incident_adults']:,} "
        f"adults for one month contributes {audit['correlated_incident_adults'] / months * 100000:.2f} "
        "affected months per 100,000 on this exposure frame.",
        "",
    ])
    for detection in (1.0, audit["minimum_detection"]):
        n = zero_report_months(threshold, detection, audit["zero_report_alpha"])
        lines.append(f"Independent zero-report sensitivity at {detection:.0%} detection requires {n:,} adult-months.")
    lines.extend([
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
    high_share = prod(cfg["national_cases"]["depicted_high"]["stages"])
    if high_share < cfg["depicted_floor"]:
        raise ValueError("High case misses the depicted reach floor.")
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
