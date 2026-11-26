"""Replay E-139 cross-supplier coverage, recognition planning and supplier cash."""

import argparse
import json
from math import atan, ceil, degrees
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def summarize(cfg, sectors, groups):
    lines = [
        "# E-139 coverage, visual sizing and ten-year projections", "",
        "| Sector | Case | Active scoped U.S. stock | Common validated share | Qualified units |",
        "|---|---|---:|---:|---:|",
    ]
    for sector, cases in cfg["class_coverage"].items():
        for name, share in cases.items():
            units = sectors[sector][name]["active_units"]
            lines.append(f"| {sector} | {name} | {units:,} | {share:.1%} | {round(units * share):,} |")
    small = degrees(2 * atan(0.003 / 20)) * 60
    wide = degrees(2 * atan(0.015 / 20)) * 60
    lines.extend([
        "",
        f"At 10m, 3mm and 15mm visible features span {small:.2f} and {wide:.2f} arcminutes "
        "respectively in the normal viewing geometry. Recognition depends on independent observer evidence.",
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
    safety = HERE.parent / "E-138-robot-safety-kernel" / "assumptions.json"
    sectors = json.loads(safety.read_text())["sector_cases"]
    term = cfg["term"]
    target_year = cfg["target_year"] - term["first_year"] + 1
    qualifying_units = {}
    for sector, cases in cfg["class_coverage"].items():
        for name, share in cases.items():
            base_scope = sectors[sector][name]
            if share > base_scope["coverage"]:
                raise ValueError(f"{sector} {name} exceeds independently safeguarded coverage.")
            if name == "depicted_high" and share < cfg["depicted_common_coverage_floor"]:
                raise ValueError(f"{sector} misses the depicted common-coverage floor.")
            qualifying_units[sector, name] = round(share * base_scope["active_units"])
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            footprint = offer["high_footprint_shares"]
            if name == "depicted_high":
                attributed = sum(qualifying_units[sector, name] * share for sector, share in footprint.items())
                target = ceil(attributed / offer.get("high_covered_units_per_contract", 1))
            if name == "base":
                multiplier = case["new_account_multiplier"] * offer.get("base_relative_sales", 1)
                case = {**case, "new_account_multiplier": multiplier}
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            active_units = group[target_year - 1]["us_active_end"]
            if target is not None and active_units < target:
                raise ValueError(f"{label} cannot fund its share of depicted coverage.")
            if label != "conformance" and name in {"base", "central", "depicted_high"}:
                if active_units > sum(qualifying_units[sector, name] for sector in footprint):
                    raise ValueError(f"{label} {name} exceeds common qualified unit coverage.")
            groups[(label, name)] = group
    rows = [{"offer": offer, "case": case, **row} for (offer, case), group in groups.items() for row in group]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, sectors, groups))


if __name__ == "__main__":
    main()
