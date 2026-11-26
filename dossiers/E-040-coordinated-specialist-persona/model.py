"""Replay E-040 adoption, specialist organization capacity and supplier cash."""

import argparse
import json
from math import ceil, prod, sqrt
from pathlib import Path
from statistics import NormalDist
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def high_capacity(cfg):
    roster = cfg["national_cases"]["depicted_high"]["illustrative_largest_roster"]
    op = cfg["high_operation"]
    validated_fraction = op["role_qualification_fraction"] * op["retained_after_deduplication_fraction"]
    sample_se = sqrt(validated_fraction * (1 - validated_fraction) / op["illustrative_role_audit_sample"])
    simple_lower = roster * (validated_fraction - NormalDist().inv_cdf(0.95) * sample_se)
    activations = op["activations_per_day"]
    input_tokens = activations * op["input_tokens_per_activation"]
    output_tokens = activations * op["output_tokens_per_activation"]
    streams = output_tokens / (86400 * op["generation_tokens_per_second_per_stream"])
    review_hours = activations * op["human_review_fraction"] * op["human_review_minutes"] / 60
    daily_inference_cost = (
        input_tokens * op["input_cost_per_million"] + output_tokens * op["output_cost_per_million"]
    ) / 1e6
    annual_capacity_budget = (
        365 * (daily_inference_cost + review_hours * op["fully_loaded_review_hour"])
        + op["fixed_annual_funding_allowance"]
    ) * op["funding_contingency_multiplier"]
    org = cfg["offers"]["broad_institution"]
    case = cfg["enterprise_cases"]["depicted_high"]
    sponsor_contribution = org["annual_us_fee"] * case["price_multiplier"] - case["cost_multiplier"] * (
        org["annual_account_cost"] + org["ongoing_capex_per_active_account"]
    )
    return {
        "roster": roster, "qualified": round(roster * validated_fraction), "simple_lower": round(simple_lower),
        "contributions": round(activations * op["window_days"] * op["qualified_contribution_fraction"]),
        "input_tokens": input_tokens, "output_tokens": output_tokens, "streams": ceil(streams),
        "peak_streams": ceil(streams * op["peak_to_full_day_stream_ratio"]), "review_hours": review_hours,
        "daily_inference_cost": daily_inference_cost, "capacity_budget": annual_capacity_budget,
        "sponsor_contribution": sponsor_contribution,
        "min_sponsors": ceil(annual_capacity_budget / sponsor_contribution),
    }


def summarize(cfg, capacity, groups):
    frame = cfg["us_org_frame"]
    high = capacity
    lines = [
        "# E-040 adoption, operating capacity and ten-year projections", "",
        f"The {frame:,}-organization eligible U.S. frame is a sizing hypothesis.", "",
        "| Case | Share using a qualified operational form | Organizations | Illustrative largest single roster |",
        "|---|---:|---:|---:|",
    ]
    for name, case in cfg["national_cases"].items():
        share = prod(case["stages"])
        lines.append(f"| {name} | {share:.2%} | {round(share * frame):,} | {case['illustrative_largest_roster']:,} |")
    lines.extend([
        "",
        f"The high registry yields {high['qualified']:,} assumed unique qualifying roles, with an "
        f"illustrative unclustered one-sided audit lower bound of {high['simple_lower']:,} and "
        f"{high['contributions']:,} qualifying contributions modeled in 90 days. "
        "Allocation and actual substantive distinctness require observation.",
        f"Daily work uses {high['input_tokens']:,} input and {high['output_tokens']:,} output tokens, "
        f"{high['streams']:,} full-day average streams rounded up, {high['peak_streams']:,} provisioned "
        f"peak streams at the stipulated factor, and {high['review_hours']:,.1f} review hours.",
        f"Inference costs ${high['daily_inference_cost']:,.0f} daily. "
        f"The annual capacity funding target is ${high['capacity_budget'] / 1e6:.2f}m, requiring "
        f"{high['min_sponsors']} fully funded domestic-equivalent sponsors at "
        f"${high['sponsor_contribution']:,.0f} annual contribution each.",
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
    high = high_capacity(cfg)
    minimum = cfg["source_minimum_roles"]
    if (high["simple_lower"] < minimum
            or high["contributions"] < high["qualified"] * cfg["high_operation"]["contributions_per_role"]):
        raise ValueError("The high case does not support the depicted audited roster and contributions.")
    high_orgs = cfg["us_org_frame"] * prod(cfg["national_cases"]["depicted_high"]["stages"])
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                if label == "broad_institution":
                    target = high["min_sponsors"]
                else:
                    target = ceil(high_orgs * offer["high_footprint_share"])
            plan = plan_account_sales(
                offer, case, target_year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            if target is not None and group[target_year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} does not meet the depicted sponsor target.")
            if label == "broad_institution" and name == "depicted_high":
                fixed_cash = group[target_year - 1]["fixed_cash_opex"]
                if fixed_cash < high["capacity_budget"]:
                    raise ValueError("Fixed operating spend must cover the high-case capacity budget.")
            groups[(label, name)] = group
    rows = [{"offer": offer, "case": case, **row} for (offer, case), group in groups.items() for row in group]
    write_rows(args.output / "annual.csv", rows)
    (args.output / "summary.md").write_text(summarize(cfg, high, groups))


if __name__ == "__main__":
    main()
