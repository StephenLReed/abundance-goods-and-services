"""Replay E-038 operating permission scope, review queues and funding."""

import argparse
import json
from math import ceil
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def public_budget(cfg):
    term = cfg["term"]
    program = cfg["public_program"]
    for label, case in program["funding_cases"].items():
        previous_entities = backlog = 0
        present_cost = program["startup"]
        for year, (entities, teams) in enumerate(zip(case["scoped_entities"], case["teams"], strict=True), 1):
            new = max(0, entities - previous_entities)
            changes = round(entities * case["changes_per_operator"])
            intake = new + changes
            processed = min(backlog + intake, teams * program["capacity_per_team"])
            backlog += intake - processed
            overhead = program["first_year_shared"] * (1 + program["fixed_growth"])**(year - 1)
            cost = overhead + teams * program["cost_per_team"] + processed * program["ordinary_cost_per_case"]
            present_cost += cost / (1 + term["discount_rate"])**year
            yield {
                "case": label, "calendar_year": term["first_year"] + year - 1,
                "entities": entities, "intake": intake, "teams": teams, "processed": processed,
                "pending_end": backlog, "direct_case_hours": processed * program["hours_per_review_case"],
                "appropriation_required": round(cost), "discounted_with_startup": round(present_cost),
            }
            previous_entities = entities


def summarize(cfg, public, groups):
    high = cfg["depicted"]
    total = high["independent_covered_class_operators"]
    lower = high["confirmed_reached"] / total
    upper = (high["confirmed_reached"] + high["unresolved_reach"]) / total
    lines = [
        "# E-038 reach, staffing and ten-year projections", "",
        f"Illustrative national lower and upper reach are {lower:.2%} and {upper:.2%}, "
        f"using {total} independent civilian operators and one unknown reach status.",
        f"The depicted evidence additionally requires an active qualified grant, with {high['confirmed_active_grants']} planned.", "",
        "| Program case | 2036 entities | Intake / processed / remaining | Appropriation, $m | Ten-year discounted cost with setup, $m |",
        "|---|---:|---:|---:|---:|",
    ]
    for label in cfg["public_program"]["funding_cases"]:
        rows = [row for row in public if row["case"] == label]
        row = next(r for r in rows if r["calendar_year"] == cfg["target_year"])
        lines.append(f"| {label} | {row['entities']} | {row['intake']} / {row['processed']} / {row['pending_end']} | "
                     f"{row['appropriation_required'] / 1e6:.2f} | {rows[-1]['discounted_with_startup'] / 1e6:.2f} |")
    lines.extend([
        "",
        "| Offer | Case | 2036 U.S. accounts | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak deficit, $m | NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for (offer, case), rows in groups.items():
        target = next(r for r in rows if r["calendar_year"] == cfg["target_year"])
        last = rows[-1]
        rev = last["revenue_us"] + last["revenue_non_us"]
        lines.append(
            f"| {offer} | {case} | {target['us_active_end']:,} | {last['us_active_end']:,} / {last['non_us_active_end']:,} | "
            f"{rev / 1e6:.2f} | {last['variable_cash_cost'] / 1e6:.2f} / {last['fixed_cash_opex'] / 1e6:.2f} | "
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
    high = cfg["depicted"]
    scope = high["independent_covered_class_operators"]
    if high["confirmed_reached"] / scope < 0.9 or high["confirmed_active_grants"] < 1:
        raise ValueError("The depicted scope must clear both independently verified approval gates.")
    public = list(public_budget(cfg))
    groups = {}
    for label, offer in cfg["offers"].items():
        for case_name, case in cfg["enterprise_cases"].items():
            target = None
            if case_name == "depicted_high":
                target = offer["high_active_additional_accounts"] + ceil(scope * offer["high_independent_operator_share"])
                target += int(offer.get("includes_national_workflow", False))
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=case_name == "robotics_delay",
            )
            rows = list(simulate(term, offer, case, *plan))
            if target is not None and rows[target_year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} misses its depicted contract target.")
            groups[(label, case_name)] = rows
    write_rows(args.output / "annual.csv", [
        {"offer": label, "case": case, **row} for (label, case), rows in groups.items() for row in rows
    ])
    write_rows(args.output / "public-funding.csv", public)
    (args.output / "summary.md").write_text(summarize(cfg, public, groups))


if __name__ == "__main__":
    main()
