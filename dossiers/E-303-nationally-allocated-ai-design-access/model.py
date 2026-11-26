"""Replay E-303 purchased capacity, program appropriation and private supplier cash."""

import argparse
import json
from math import ceil
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows


def funded_program(cfg):
    terms = cfg["term"]
    program = cfg["public_program"]
    for case, plan in program["active_firm_targets"].items():
        prior = 0
        operating_year = 0
        discounted_need = 0
        for year, target in enumerate(plan, 1):
            new_firms = max(0, target - round(prior * (1 - program["annual_churn"])))
            startup = program["initial_launch_cost"] if target and operating_year == 0 else 0
            if target:
                overhead = program["first_active_year_fixed_opex"] * (
                    1 + program["fixed_opex_growth"]
                ) ** operating_year
                operating_year += 1
            else:
                overhead = program["prelaunch_annual_admin"]
            reservation_cost = target * program["capacity_cost_per_firm"]
            delivery_cost = (
                target * program["admin_and_independent_review_per_firm"]
                + new_firms * program["new_firm_onboarding"]
            )
            cost = startup + overhead + reservation_cost + delivery_cost
            copay = target * program["firm_copay"]
            gap = cost - copay
            discounted_need += gap / (1 + terms["discount_rate"])**year
            hours = target * program["reserved_model_service_hours_per_firm"]
            yield {
                "case": case, "calendar_year": terms["first_year"] + year - 1,
                "funded_lessees": target, "new_lessees_after_churn": new_firms,
                "reserved_service_hours": hours, "expected_used_service_hours": round(hours * program["utilization"]),
                "program_cost": round(cost), "firm_copay": round(copay),
                "required_public_or_sponsor_funding": round(gap), "cumulative_discounted_funding": round(discounted_need),
            }
            prior = target


def cap_program_sales(requested, program_size, churn):
    active = 0
    accepted = []
    for planned, cap in zip(requested, program_size, strict=True):
        retained = round(active * (1 - churn))
        if retained > cap:
            raise ValueError("Program scope contracts faster than the modeled supplier cohort.")
        new = min(planned, cap - retained)
        active = retained + new
        accepted.append(new)
    return accepted


def summarize(cfg, program_rows, groups):
    frame = cfg["us_ready_hardware_firms"]
    bridge = cfg["project_price_bridge"]
    crossover = bridge["annual_reservation"] / bridge["on_demand_equivalent_bundle"]
    lines = [
        "# E-303 adoption, capacity and ten-year projections", "",
        f"The eligible U.S. frame is {frame:,} hardware design firms. This is a planning assumption.", "",
        "| Case | Qualified private use | U.S. private firms | Active public firms | 2036 public gross cost / company co-pay, $m |",
        "|---|---:|---:|---:|---:|",
    ]
    for case, share in cfg["private_qualified_use"].items():
        row = next(r for r in program_rows if r["case"] == case and r["calendar_year"] == cfg["target_year"])
        lines.append(
            f"| {case} | {share:.0%} | {round(frame * share):,} | {row['funded_lessees']:,} | "
            f"{row['program_cost'] / 1e6:.2f} / {row['firm_copay'] / 1e6:.2f} |"
        )
    lines.extend([
        "",
        f"At equal quality and further costs, capacity reservation and on-demand costs match at {crossover:.0f} "
        "accepted project bundles per buyer-year. Compare actual queue, cost, allowed model and acceptance.",
        "",
        "| Offer | Case | 2036 U.S. accounts | Y10 U.S. / non-U.S. | Y10 revenue, $m | Y10 variable / fixed cost, $m | Peak deficit, $m | NPV, $m |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for (offer, name), group in groups.items():
        at_target = next(row for row in group if row["calendar_year"] == cfg["target_year"])
        last = group[-1]
        revenue = last["revenue_us"] + last["revenue_non_us"]
        lines.append(
            f"| {offer} | {name} | {at_target['us_active_end']:,} | "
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
    year = cfg["target_year"] - term["first_year"] + 1
    public = cfg["public_program"]["active_firm_targets"]
    high_public = public["depicted_high"][year - 1]
    private = cfg["us_ready_hardware_firms"] * cfg["private_qualified_use"]["depicted_high"]
    if high_public < cfg["us_ready_hardware_firms"] * cfg["depicted_public_lessee_floor"]:
        raise ValueError("The high case misses the depicted procurement scale.")
    groups = {}
    for label, offer in cfg["offers"].items():
        for name, case in cfg["enterprise_cases"].items():
            target = None
            if name == "depicted_high":
                scope = high_public if label == "public_operator" else private
                target = ceil(scope * offer["high_footprint_share"])
            plan = plan_account_sales(
                offer, case, year, active_target=target, robotics_delay=name == "robotics_delay",
            )
            if label == "public_operator":
                scope_case = {"downside": "base", "robotics_delay": "central"}.get(name, name)
                us, international = plan
                plan = (cap_program_sales(us, public[scope_case], case["churn"]), international)
            group = list(simulate(term, offer, case, *plan))
            if target is not None and group[year - 1]["us_active_end"] < target:
                raise ValueError(f"{label} misses its modeled high contract floor.")
            if label == "public_operator" and name in public:
                national = public[name][year - 1]
                if group[year - 1]["us_active_end"] > national:
                    raise ValueError(f"{label} exceeds the national program's enrolled buyers in {name}.")
            groups[(label, name)] = group
    rows = [{"offer": label, "case": case, **row} for (label, case), group in groups.items() for row in group]
    program_rows = list(funded_program(cfg))
    write_rows(args.output / "annual.csv", rows)
    write_rows(args.output / "public-funding.csv", program_rows)
    (args.output / "summary.md").write_text(summarize(cfg, program_rows, groups))


if __name__ == "__main__":
    main()
