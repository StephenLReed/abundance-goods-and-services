"""Replay E-155 catalog adoption, qualification workload and supplier cash."""

import argparse
import json
from math import ceil, expm1, log, prod
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def summarize(cfg, groups):
    lines = [
        "# E-155 adoption, testing and ten-year projections", "",
        "| Case | U.S. robot-equipped homes in scope | Any qualifying catalog share / homes | Cross-vendor share / homes |",
        "|---|---:|---:|---:|",
    ]
    for name, case in cfg["national_cases"].items():
        homes = case["robot_homes"]
        share = prod(case["stages"])
        cross_share = share * case["cross_vendor_fraction"]
        lines.append(f"| {name} | {homes:,} | {share:.2%} / {round(homes * share):,} | "
                     f"{cross_share:.2%} / {round(homes * cross_share):,} |")
    check = cfg["independent_eval"]
    trials = check["strict_joint_skills"] * check["body_designs"] * check["holdout_trials_per_pair"]
    hours = trials * check["minutes_per_trial"] / 60
    rate = -expm1(log(check["max_zero_failure_alpha"]) / check["holdout_trials_per_pair"])
    lines.extend([
        "",
        f"The strict skill–body matrix costs {trials:,} held-out trials, {hours:,.0f} evaluation hours "
        f"and ${hours * check['loaded_hour_cost']:,.0f} in direct trial labor under the planning inputs. "
        "Include field recruitment, equipment, incident review and additional catalog tests separately.",
        f"An independently observed zero-severity-failure run with {check['holdout_trials_per_pair']} "
        f"statistically independent trials in one pair supports a {rate:.2%} one-sided upper limit per represented attempt.",
        "",
        "| Offer | Case | 2036 U.S. paying homes | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak cash deficit, $m | NPV, $m |",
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


def scopes(case):
    share = prod(case["stages"])
    return {"all_catalog": share, "cross_vendor": share * case["cross_vendor_fraction"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "projections")
    args = parser.parse_args()
    cfg = json.loads((HERE / "assumptions.json").read_text())
    term = cfg["term"]
    target_year = cfg["target_year"] - term["first_year"] + 1
    high = cfg["national_cases"]["depicted_high"]
    for scope, share in scopes(high).items():
        if share < cfg["depicted_floors"][scope]:
            raise ValueError(f"{scope} misses the depicted adoption floor.")
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                market = high["robot_homes"] * scopes(high)[offer["scope"]]
                target = ceil(market * offer["high_footprint_share"])
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            if target is not None and group[target_year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} cannot fund its share of the depicted market.")
            if name in cfg["national_cases"]:
                market_case = cfg["national_cases"][name]
                market_homes = market_case["robot_homes"] * scopes(market_case)[offer["scope"]]
                if group[target_year - 1]["us_active_end"] > round(market_homes):
                    raise ValueError(f"{label} {name} serves more active homes than the category contains.")
            groups[(label, name)] = group
    rows = [{"offer": label, "case": case, **row} for (label, case), group in groups.items() for row in group]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
