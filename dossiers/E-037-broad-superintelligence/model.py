"""Replay E-037 adoption, independent test budgets and supplier finances."""

import argparse
import json
from math import ceil, comb
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def two_round_win_sensitivity(probability, total_wins, cfg):
    ordinary = cfg["standard_tasks_per_cell"]
    sustained = cfg["sustained_tasks_per_cell"]

    def exact(trials, wins):
        return comb(trials, wins) * probability**wins * (1 - probability)**(trials - wins)

    cell = sum(
        exact(sustained, long_wins) * exact(ordinary, short_wins)
        for long_wins in range(3, sustained + 1)
        for short_wins in range(max(0, total_wins - long_wins), ordinary + 1)
    )
    return cell**(cfg["families"] * cfg["rounds"])


def verification_sizing(spec):
    cells = spec["rounds"] * spec["families"]
    long_tasks = cells * spec["sustained_tasks_per_cell"]
    ordinary_tasks = cells * spec["standard_tasks_per_cell"]
    tasks = long_tasks + ordinary_tasks
    attempts = tasks * spec["human_attempts_per_task"]
    expert_hours = spec["human_attempts_per_task"] * (
        long_tasks * spec["assumed_sustained_hours"] + ordinary_tasks * spec["assumed_standard_hours"]
    )
    baseline = expert_hours * spec["loaded_expert_hour"] + attempts * spec["tools_per_human_attempt"]
    task_build = tasks * spec["author_hours_per_task"] * spec["author_hour_cost"]
    grading = tasks * spec["graders_per_task"] * spec["grader_hours_each"] * spec["loaded_expert_hour"]
    assessment = (baseline + task_build + grading + spec["custody_and_infrastructure"]
                  + spec["shared_benign_experiments"]) * (1 + spec["contingency_fraction"])
    matched_expert_sum = baseline / spec["human_attempts_per_task"]
    return {
        "tasks": tasks, "long_tasks": long_tasks, "human_attempts": attempts,
        "expert_hours": expert_hours, "baseline_cost": baseline, "assessment_cost": assessment,
        "illustrative_candidate_cost": matched_expert_sum * spec["candidate_inference_multiple"],
        "illustrative_candidate_cap_sum": matched_expert_sum * spec["candidate_primary_inference_cap"],
    }


def program_replay(cfg, assessment):
    term = cfg["term"]
    program = cfg["program"]
    for name, plan in program["annual_full_protocols"].items():
        prior_npv = program["startup"]
        for year, (n, sponsors) in enumerate(zip(plan, program["sponsors"], strict=True), 1):
            cost = program["first_year_fixed"] * (1 + program["fixed_growth"])**(year - 1) + n * assessment
            sponsor_funds = n * program["planned_sponsor_pay_per_test"] + sponsors * program["assumed_annual_sponsor_fee"]
            gap = max(0, cost - sponsor_funds)
            prior_npv += gap / (1 + term["discount_rate"])**year
            yield {
                "case": name, "calendar_year": term["first_year"] + year - 1, "completed_protocols_capacity": n,
                "sponsors": sponsors, "program_cost": round(cost), "assumed_private_contributions": round(sponsor_funds),
                "required_additional_funding": round(gap), "discounted_funding_with_startup": round(prior_npv),
            }


def summarize(cfg, study, program_rows, groups):
    lines = [
        "# E-037 adoption, verification funding and ten-year projections", "",
        f"U.S. eligible organizational workload frame is {cfg['eligible_us_organizations']:,}, a planning assumption.", "",
        "| Case | Qualified adoption | U.S. organizations | Independently verified broad systems specified |",
        "|---|---:|---:|---:|",
    ]
    for name, case in cfg["market_cases"].items():
        share = case["qualified_use_share"]
        lines.append(f"| {name} | {share:.0%} | {round(share * cfg['eligible_us_organizations']):,} | "
                     f"{case['illustrative_independently_verified_broad_systems']} |")
    lines.extend([
        "",
        f"A full protocol includes {study['tasks']} tasks, {study['long_tasks']} sustained tasks, "
        f"{study['human_attempts']} matched expert attempts and about {study['expert_hours']:,} expert attempt hours.",
        f"Direct cost is ${study['assessment_cost']:,.0f} per two-round protocol. Candidate incremental inference "
        f"is illustratively ${study['illustrative_candidate_cost']:,.0f}, with a planning sum of per-task caps "
        f"of ${study['illustrative_candidate_cap_sum']:,.0f}. Apply scope and cap to each actual task.",
        "",
        "| Hypothetical independent strict win probability | All eight cell win gates, assuming all absolute passes |",
        "|---|---:|",
    ])
    for p in (0.8, 0.9, 0.95):
        lines.append(f"| {p:.0%} | {two_round_win_sensitivity(p, 9, cfg['verification']):.2%} |")
    lines.extend([
        "",
        "| Institute case | 2036 protocols | 2036 cost / assumed private contribution, $m | Ten-year discounted gap incl. setup, $m |",
        "|---|---:|---:|---:|",
    ])
    for name in cfg["program"]["annual_full_protocols"]:
        rows = [r for r in program_rows if r["case"] == name]
        year = next(r for r in rows if r["calendar_year"] == cfg["target_year"])
        lines.append(
            f"| {name} | {year['completed_protocols_capacity']} | {year['program_cost'] / 1e6:.2f} / "
            f"{year['assumed_private_contributions'] / 1e6:.2f} | {rows[-1]['discounted_funding_with_startup'] / 1e6:.2f} |"
        )
    lines.extend([
        "",
        "| Offer | Case | 2036 U.S. accounts | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak deficit, $m | NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for (offer, label), group in groups.items():
        at_target = next(row for row in group if row["calendar_year"] == cfg["target_year"])
        last = group[-1]
        revenue = last["revenue_us"] + last["revenue_non_us"]
        lines.append(
            f"| {offer} | {label} | {at_target['us_active_end']:,} | "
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
    study = verification_sizing(cfg["verification"])
    term = cfg["term"]
    year = cfg["target_year"] - term["first_year"] + 1
    high = cfg["market_cases"]["depicted_high"]
    if high["illustrative_independently_verified_broad_systems"] < 1:
        raise ValueError("The depicted case requires an independent broad-capability pass.")
    groups = {}
    for label, raw_offer in cfg["offers"].items():
        offer = raw_offer
        if label == "independent_evaluation":
            offer = {**raw_offer, "annual_account_cost": study["assessment_cost"]}
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                if label == "independent_evaluation":
                    target = offer["high_full_protocols_per_year"]
                else:
                    target = ceil(cfg["eligible_us_organizations"] * high["qualified_use_share"] * offer["high_market_share"])
            plan = plan_account_sales(
                offer, case, year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            group = list(simulate(term, offer, case, *plan))
            if target is not None and group[year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} fails the modeled financing target.")
            groups[(label, name)] = group
    rows = [{"offer": label, "case": case, **row} for (label, case), group in groups.items() for row in group]
    program_rows = list(program_replay(cfg, study["assessment_cost"]))
    write_rows(args.output / "annual.csv", rows)
    write_rows(args.output / "public-funding.csv", program_rows)
    (args.output / "summary.md").write_text(summarize(cfg, study, program_rows, groups))


if __name__ == "__main__":
    main()
