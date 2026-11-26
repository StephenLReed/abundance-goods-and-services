"""Replay national prevalence and ten-year offer economics for E-060."""

import argparse
import json
from math import ceil, prod
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def summarize(config, groups):
    population = config["planning_exact_us_firm_frame"]
    out = [
        "# E-060 adoption and financial replay",
        "",
        "All amounts are constant 2026 U.S. dollars. Company accounts extend beyond the original E-059 frame.",
        "",
        "| National case | Qualified firm share | Qualified firms at assumed frame size | Machine count and value shares at qualifying firms |",
        "|---|---:|---:|---:|",
    ]
    for label, case in config["national_cases"].items():
        share = prod(case["stage_rates"])
        count = case["qualified_firm_machine_share_count"]
        spend = case["qualified_firm_machine_share_value"]
        out.append(f"| {label} | {share:.2%} | {population * share:,.0f} | {count:.0%} and {spend:.0%} |")
    out.extend([
        "",
        "| Offer | Case | Y6 U.S. accounts | Y10 U.S. / non-U.S. accounts | Y10 revenue, $m | Y10 variable / fixed cash costs, $m | Peak deficit, $m | NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for (offer, label), group in groups.items():
        y6 = next(row for row in group if row["calendar_year"] == config["target_year"])
        y10 = group[-1]
        revenue = y10["revenue_us"] + y10["revenue_non_us"]
        out.append(
            f"| {offer} | {label} | {y6['us_active_end']:,} | "
            f"{y10['us_active_end']:,} / {y10['non_us_active_end']:,} | {revenue/1e6:.2f} | "
            f"{y10['variable_cash_cost']/1e6:.2f} / {y10['fixed_cash_opex']/1e6:.2f} | "
            f"{y10['peak_cash_deficit']/1e6:.2f} | {y10['npv_including_year_zero']/1e6:.2f} |"
        )
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    config = json.loads((HERE / "assumptions.json").read_text())
    term = config["term"]
    y6 = config["target_year"] - term["first_year"] + 1
    national_high = prod(config["national_cases"]["depicted_high"]["stage_rates"]) * config["planning_exact_us_firm_frame"]
    groups = {}
    for label, offer in config["offers"].items():
        for name, case in config["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                target = ceil(national_high * offer["depicted_high_seller_share_of_qualified_us"])
                target += offer["high_other_2036_us_clients"]
            us, abroad = plan_account_sales(
                offer, case, y6, active_target=target, robotics_delay=name == "robotics_delay",
            )
            groups[(label, name)] = list(simulate(term, offer, case, us, abroad))
    rows = [{"offer": label, "case": case, **row}
            for (label, case), group in groups.items() for row in group]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(config, groups))


if __name__ == "__main__":
    main()
