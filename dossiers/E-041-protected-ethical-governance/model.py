"""Replay E-041 coverage conditions, trial sizing and ten-year operating cash."""

import argparse
import json
from math import ceil, prod
from pathlib import Path
from statistics import NormalDist
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def paired_planning_size(discordance, margin):
    normal = NormalDist()
    z = normal.inv_cdf(0.95) + normal.inv_cdf(0.80)
    return ceil(z**2 * discordance / margin**2)


def summarize(cfg, groups):
    frame = cfg["us_advanced_deployments_sizing_frame"]
    lines = [
        "# E-041 coverage and ten-year projections",
        "",
        f"The {frame:,}-deployment U.S. denominator is a planning hypothesis.",
        "",
        "| Coverage case | Protected share given its existence | Strict share given its existence | Mix-weighted protected share | Mix-weighted strict share |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, n in cfg["national_cases"].items():
        gates = n["conditional_coverage_stages"]
        protected, strict = prod(gates[:2]), prod(gates)
        lines.append(
            f"| {label} | {protected:.2%} | {strict:.2%} | "
            f"{protected * n['probability_any_protected']:.2%} | {strict * n['probability_any_strict']:.2%} |"
        )
    issue_size = paired_planning_size(0.20, 0.05)
    deferral_size = paired_planning_size(0.08, 0.02)
    lines.extend([
        "",
        f"Illustrative paired normal-approximation sizes are {issue_size} relevant-issue pairs at 20% "
        f"discordance for five points and {deferral_size} at 8% for a two-point deferral limit.",
        "Preregister observed or assumed discordance and clusters before setting the actual sample.",
        "",
        "| Offer | Case | Y6 U.S. | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak cash deficit, $m | NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for (offer, label), group in groups.items():
        at_target = next(row for row in group if row["calendar_year"] == cfg["target_year"])
        last = group[-1]
        revenue = last["revenue_us"] + last["revenue_non_us"]
        lines.append(
            f"| {offer} | {label} | {at_target['us_active_end']} | "
            f"{last['us_active_end']} / {last['non_us_active_end']} | {revenue/1e6:.2f} | "
            f"{last['variable_cash_cost']/1e6:.2f} / {last['fixed_cash_opex']/1e6:.2f} | "
            f"{last['peak_cash_deficit']/1e6:.2f} | {last['npv_including_year_zero']/1e6:.2f} |"
        )
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    term = cfg["term"]
    target_year = cfg["target_year"] - term["first_year"] + 1
    depicted = prod(cfg["national_cases"]["depicted_high"]["conditional_coverage_stages"])
    high_coverage = depicted * cfg["us_advanced_deployments_sizing_frame"]
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                target = ceil(high_coverage * offer["high_footprint_share"]) + offer["high_other_2036_clients"]
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            groups[(label, name)] = list(simulate(term, offer, case, *plan))
    rows = [{"offer": label, "case": case, **r} for (label, case), g in groups.items() for r in g]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
