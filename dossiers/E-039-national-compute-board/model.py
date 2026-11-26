"""Replay E-039 workload-equivalent allocations, public costs and service finances."""

import argparse
import json
from math import ceil
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def proportional(request, pool):
    total = sum(request.values())
    scale = min(1, pool / total) if total else 0
    return {label: amount * scale for label, amount in request.items()}


def priority_allocation(spec, capacity, demand_scale=1):
    request = {label: round(hours * demand_scale) for label, hours in spec["requests_hours"].items()}
    ordinary = proportional(request, capacity)
    reserved = {
        label: min(amount, capacity * spec["priority_reserve_fraction"] * spec["shares_of_reserve"].get(label, 0))
        for label, amount in request.items()
    }
    surplus = proportional({label: request[label] - allotted for label, allotted in reserved.items()},
                           capacity - sum(reserved.values()))
    for label, amount in request.items():
        priority = reserved[label] + surplus[label]
        yield {
            "portfolio": label, "requested_hours": amount, "proportional_hours": round(ordinary[label]),
            "reserved_hours": round(reserved[label]), "priority_total_hours": round(priority),
            "difference_hours": round(priority - ordinary[label]),
        }


def budget_replay(cfg, central_capacity, high_capacity):
    term = cfg["term"]
    program = cfg["program"]
    references = {"base_grants": 0, "central_partner": central_capacity, "depicted_compulsory": high_capacity}
    for case, spec in program["cases"].items():
        discounted = spec["initial_setup"]
        yearly = zip(spec["annual_active_projects"], spec["hour_factors_from_reference"], strict=True)
        for year, (projects, factor) in enumerate(yearly, 1):
            hours = round(references[case] * factor)
            fixed = spec["annual_fixed_start"] * (1 + program["fixed_growth"])**(year - 1)
            compute = hours * program["modeled_cost_per_reserved_hour"]
            partner = compute * spec["external_capacity_funding_share"]
            grants = projects * program["base_grant_per_project"] if case == "base_grants" else 0
            gross = fixed + compute + grants + projects * program["assessment_cost_per_project"]
            net = gross - partner
            discounted += net / (1 + term["discount_rate"])**year
            yield {
                "case": case, "calendar_year": term["first_year"] + year - 1, "projects": projects,
                "reservable_benchmarked_hours": hours, "modeled_used_hours": round(hours * program["accepted_used_fraction"]),
                "program_gross_annual": round(gross), "external_capacity_value_or_funding": round(partner),
                "public_appropriation": round(net), "discounted_public_funding_with_setup": round(discounted),
            }


def summarize(cfg, coverage, high_hours, allocated, public, groups):
    gains = {}
    reserves = {}
    for row in allocated:
        case = row["case"]
        reserves[case] = reserves.get(case, 0) + row["reserved_hours"]
        if row["portfolio"].startswith("disease_"):
            gains[case] = gains.get(case, 0) + row["difference_hours"]
    lines = [
        "# E-039 national scope, budget and ten-year projections", "",
        f"Depicted verified legal reach covers {coverage:,} workload-equivalent hours. "
        f"Binding terms govern {high_hours:,} of those hours in the modeled high case.",
        f"The central comparison reserves {reserves['central_partner']:,} hours for priorities. "
        f"The two preferences add {gains['central_partner']:,} net award hours relative to proportional allocation.",
        f"At the depicted pool and equal demand pressure, the modeled net gain is {gains['depicted_compulsory']:,} hours.",
        "",
        "| Program case | 2036 projects | Reserved / modeled used hours | Gross / public, $m | Ten-year discounted public cost, $m |",
        "|---|---:|---:|---:|---:|",
    ]
    for case in cfg["program"]["cases"]:
        rows = [r for r in public if r["case"] == case]
        target = next(r for r in rows if r["calendar_year"] == cfg["target_year"])
        lines.append(
            f"| {case} | {target['projects']} | {target['reservable_benchmarked_hours']:,} / {target['modeled_used_hours']:,} "
            f"| {target['program_gross_annual'] / 1e6:.2f} / {target['public_appropriation'] / 1e6:.2f} "
            f"| {rows[-1]['discounted_public_funding_with_setup'] / 1e6:.2f} |"
        )
    lines.extend([
        "",
        "| Offer | Case | 2036 U.S. accounts | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak deficit, $m | NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for (offer, case), rows in groups.items():
        at_target = next(r for r in rows if r["calendar_year"] == cfg["target_year"])
        last = rows[-1]
        rev = last["revenue_us"] + last["revenue_non_us"]
        lines.append(
            f"| {offer} | {case} | {at_target['us_active_end']:,} | {last['us_active_end']:,} / {last['non_us_active_end']:,} | "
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
    year = cfg["target_year"] - term["first_year"] + 1
    high = cfg["depicted"]
    if (high["legal_reach"] < 0.5 or high["compulsory_term_share_of_reached"] < 0.1
            or high["independent_affected_private_operators"] < 2):
        raise ValueError("Depicted case misses a statutory reach or compulsory effect threshold.")
    national = high["national_schedulable_accelerator_equivalents"] * high["year_hours"] * high["availability"]
    covered_hours = round(national * high["legal_reach"])
    high_hours = round(covered_hours * high["compulsory_term_share_of_reached"])
    allocation = cfg["priority_replay"]
    central = (allocation["calibration_nodes"] * allocation["accelerators_per_node"]
               * high["year_hours"] * allocation["availability"] * allocation["committed_fraction"])
    allocations = [
        {"case": case, **row}
        for case, size in (("central_partner", central), ("depicted_compulsory", high_hours))
        for row in priority_allocation(allocation, size, size / central)
    ]
    program = list(budget_replay(cfg, central, high_hours))
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                target = offer["other_high_accounts"] + ceil(
                    high_hours * offer["high_footprint_share"] / offer["high_hours_per_account"]
                )
            plan = plan_account_sales(
                offer, case, year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            rows = list(simulate(term, offer, case, *plan))
            if target is not None and rows[year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} misses the depicted-site commercial target.")
            groups[(label, name)] = rows
    write_rows(args.output / "annual.csv", [
        {"offer": label, "case": case, **r} for (label, case), rows in groups.items() for r in rows
    ])
    write_rows(args.output / "public-funding.csv", program)
    write_rows(args.output / "priority-replay.csv", allocations)
    (args.output / "summary.md").write_text(summarize(cfg, covered_hours, high_hours, allocations, program, groups))


if __name__ == "__main__":
    main()
