"""Replay E-138 sector coverage, field evidence sizing and supplier cash."""

import argparse
import json
from math import ceil, expm1, log
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def summarize(cfg, groups):
    lines = [
        "# E-138 sector coverage, assurance and ten-year projections", "",
        "| Sector | Case | Active scoped U.S. stock | Qualified share | Qualified units |",
        "|---|---|---:|---:|---:|",
    ]
    for sector, cases in cfg["sector_cases"].items():
        for name, case in cases.items():
            units = case["active_units"]
            coverage = case["coverage"]
            lines.append(f"| {sector} | {name} | {units:,} | {coverage:.1%} | {round(units * coverage):,} |")
    sectors = len(cfg["sector_cases"])
    trial_unit_days = sectors * cfg["required_sector_units"] * cfg["field_days"]
    minimum_trials = sectors * cfg["required_sector_demands"]
    alpha = cfg["uncorrelated_alpha"]
    independent_limit = -expm1(log(alpha) / cfg["required_sector_demands"])
    cluster_limit = -expm1(log(alpha) / 30)
    lines.extend([
        "",
        f"The core field floor implies {trial_unit_days:,} unit-days and {minimum_trials:,} "
        "prespecified evaluations across three sectors.",
        f"An idealized one-sided upper bound after zero failures in one independent {cfg['required_sector_demands']:,}-demand "
        f"sector trial is {independent_limit:.3%} per covered demand. Thirty independent zero-failure "
        f"clusters would instead support an upper limit of {cluster_limit:.2%} per cluster.",
        "",
        "| Sector offer | Case | 2036 U.S. paid units | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak cash deficit, $m | NPV, $m |",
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
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                sector = cfg["sector_cases"][label][name]
                if sector["coverage"] < cfg["depicted_coverage_floor"]:
                    raise ValueError(f"{label} does not meet the depicted sector coverage floor.")
                qualified = sector["active_units"] * sector["coverage"]
                target = ceil(qualified * offer["high_footprint_share"])
            if name == "base":
                account_multiplier = case["new_account_multiplier"] * offer.get("base_relative_sales", 1)
                case = {**case, "new_account_multiplier": account_multiplier}
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            if target is not None and group[target_year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} does not supply the required high-case paid unit coverage.")
            if name in cfg["sector_cases"][label]:
                sector = cfg["sector_cases"][label][name]
                if group[target_year - 1]["us_active_end"] > round(sector["active_units"] * sector["coverage"]):
                    raise ValueError(f"{label} {name} qualifies more paid units than the sector can support.")
            groups[(label, name)] = group
    rows = [
        {"offer": label, "case": case, **row}
        for (label, case), group in groups.items()
        for row in group
    ]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
