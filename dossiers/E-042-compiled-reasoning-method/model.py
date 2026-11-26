"""Replay E-042 qualifying device reach, job economics and supplier cash."""

import argparse
import json
from math import ceil, prod
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def summarize(cfg, groups):
    frame = cfg["us_device_frame"]
    job = cfg["job_comparison"]
    speed_reduction = job["optimized_runtime_share"] * (1 - 1 / job["optimized_runtime_speedup"])
    local_threshold = round(job["local_incremental_fixed"] / (job["hosted_cost"] - job["local_cost"]))
    lines = [
        "# E-042 adoption and ten-year projections", "",
        f"The {frame:,}-device U.S. eligible-job denominator is a planning assumption.", "",
        "| Case | Qualified active device share | Devices |",
        "|---|---:|---:|",
    ]
    for name, case in cfg["national_cases"].items():
        share = prod(case["stages"])
        lines.append(f"| {name} | {share:.2%} | {round(share * frame):,} |")
    lines.extend([
        "",
        f"At matched quality the local path recovers incremental verification and installation cost "
        f"after {local_threshold:,} accepted jobs under the illustrative cost inputs.",
        f"The illustrative kernel improvement reduces whole-task compute time by {speed_reduction:.1%} "
        "at unchanged overhead.",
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
        raise ValueError("High case misses the depicted device adoption target.")
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                device_share = cfg["us_device_frame"] * high_share * offer["high_footprint_share"]
                target = ceil(device_share / offer["high_devices_per_account"])
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            if target is not None and group[target_year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} cannot meet the required high-case device reach.")
            groups[(label, name)] = group
    rows = [{"offer": offer, "case": case, **row} for (offer, case), group in groups.items() for row in group]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, groups))


if __name__ == "__main__":
    main()
