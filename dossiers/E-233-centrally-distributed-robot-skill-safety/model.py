"""Replay E-233 coverage, benign containment sizing and supplier cash."""

import argparse
import json
from math import ceil, floor, prod
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def coverage(cfg):
    catalogs = HERE.parent / "E-155-validated-household-robot-skills" / "assumptions.json"
    homes = json.loads(catalogs.read_text())["national_cases"]
    return {
        label: {
            "catalog_homes": round(homes[label]["robot_homes"] * prod(homes[label]["stages"])),
            "units_per_home": case["units_per_catalog_home"],
            "coverage": case["covered_fraction"],
        }
        for label, case in cfg["national_cases"].items()
    }


def covered_units(case):
    return round(case["catalog_homes"] * case["units_per_home"] * case["coverage"])


def summarize(cfg, cases, groups):
    lines = [
        "# E-233 release coverage, containment planning and ten-year projections", "",
        "| Market case | Qualified catalog homes | Eligible installations | Independent control share | Covered installations |",
        "|---|---:|---:|---:|---:|",
    ]
    for name, case in cases.items():
        lines.append(
            f"| {name} | {case['catalog_homes']:,} | {round(case['catalog_homes'] * case['units_per_home']):,} | "
            f"{case['coverage']:.0%} | {covered_units(case):,} |"
        )
    incident = cfg["containment"]
    lines.extend([
        "",
        "| Benign exercise installations | Strict maximum affected before hold | Illustrative first cohort cap |",
        "|---|---:|---:|",
    ])
    for n in [*incident["exercise_fleets"], covered_units(cases["depicted_high"])]:
        pct = incident["source_unit_percent_ceiling"]
        limit = min((n * pct - 1) // 100, incident["source_absolute_unit_ceiling"] - 1)
        initial = floor(limit * incident["initial_fraction_of_strict_ceiling"])
        lines.append(f"| {n:,} | {limit:,} | {initial:,} |")
    homes = incident["fictional_stress_homes"]
    cost = homes * (
        incident["support_hours_per_home"] * incident["support_hour_cost"]
        + incident["visit_fraction"] * incident["cost_per_visit"]
        + incident["continuity_per_home"]
    ) + incident["independent_fixed_response"]
    lines.extend([
        "",
        f"The {homes:,}-household inert response exercise uses a ${cost:,.0f} stress allowance. "
        "This is a one-case operating estimate with no actuarial frequency or liability claim.",
        "",
        "| Offer | Case | 2036 U.S. units or contracts | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak cash deficit, $m | NPV, $m |",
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
    cases = coverage(cfg)
    term = cfg["term"]
    target_year = cfg["target_year"] - term["first_year"] + 1
    high = cases["depicted_high"]
    if high["coverage"] < cfg["depicted_control_floor"]:
        raise ValueError("High case misses the depicted control coverage floor.")
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                target = ceil(covered_units(high) * offer["high_footprint_share"] / offer["high_units_per_account"])
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            active = group[target_year - 1]["us_active_end"]
            if target is not None and active < target:
                raise ValueError(f"{label} does not meet its depicted funded coverage floor.")
            if label == "embedded_release_guard" and name in cases and active > covered_units(cases[name]):
                raise ValueError(f"{label} {name} exceeds covered active installations.")
            groups[(label, name)] = group
    rows = [{"offer": offer, "case": case, **row} for (offer, case), group in groups.items() for row in group]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, cases, groups))


if __name__ == "__main__":
    main()
