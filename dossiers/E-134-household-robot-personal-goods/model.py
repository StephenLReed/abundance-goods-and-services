"""Replay timed service, household outcomes and cash in constant 2026 dollars."""

import csv
import json
from math import ceil, log, prod, sqrt
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())
CLASSES = ("neither", "cross_only", "untagged_only", "both")


def service_rows():
    for case, tasks in CONFIG["task_rates"].items():
        outcomes = {task: prod(rates) for task, rates in tasks.items()}
        for task, rates in tasks.items():
            yield {
                "case": case,
                "task": task,
                **dict(zip(CONFIG["task_stages"], rates)),
                "whole_task": round(outcomes[task], 6),
            }
        overall = sum(outcomes[task] for task in CLASSES) / 4
        untagged = (outcomes["untagged_only"] + outcomes["both"]) / 2
        for task, rate in (("core_equal_strata", overall), ("core_untagged", untagged)):
            yield {
                "case": case,
                "task": task,
                **dict.fromkeys(CONFIG["task_stages"], ""),
                "whole_task": round(rate, 6),
            }


def example_audit(service):
    rates = {(row["case"], row["task"]): row["whole_task"] for row in service}
    rng = Random(134)
    for case, supplier in (("depicted_high", "A"), ("central", "B")):
        for home in range(1, 51):
            # Synthetic shared home effect. Actual resampling must use observed home identifiers.
            home_effect = rng.uniform(-0.15, 0.15)
            for trial in range(20):
                task = CLASSES[trial % 4]
                probability = min(1, rates[case, task] + home_effect)
                passed = rng.random() < probability
                failure = ("wrong_item", "late", "took_over", "missed", "stop")[(trial + home) % 5]
                yield {
                    "supplier": supplier, "home": f"{supplier}{home:02d}", "scheduled_trial": trial + 1,
                    "multi_floor_home": home <= 10,
                    "cross_room": task in ("cross_only", "both"),
                    "untagged_natural": task in ("untagged_only", "both"),
                    "elapsed_s": 70 + trial if passed else 132 if failure == "late" else "",
                    "outcome": "received" if passed else failure,
                    "whole_task_success": passed,
                }


def audit_example_results(trials):
    for supplier in sorted({row["supplier"] for row in trials}):
        scheduled = [row for row in trials if row["supplier"] == supplier]
        untagged = [row for row in scheduled if row["untagged_natural"]]
        overall = sum(row["whole_task_success"] for row in scheduled) / len(scheduled)
        natural = sum(row["whole_task_success"] for row in untagged) / len(untagged)
        yield {
            "supplier": supplier,
            "homes": len({row["home"] for row in scheduled}),
            "multi_floor_homes": len({row["home"] for row in scheduled if row["multi_floor_home"]}),
            "all_scheduled": len(scheduled), "natural_scheduled": len(untagged),
            "cross_room_scheduled": sum(row["cross_room"] for row in scheduled),
            "both_scheduled": sum(row["cross_room"] and row["untagged_natural"] for row in scheduled),
            "missed_scheduled": sum(row["outcome"] == "missed" for row in scheduled),
            "human_takeover": sum(row["outcome"] == "took_over" for row in scheduled),
            "whole_task_rate": overall, "natural_rate": natural,
            "observed_point_gates": overall >= 0.80 and natural >= 0.70,
        }


def audit_rows():
    for homes in (30, 50, 100):
        for sample, trials, reference in (("all", 20, 0.8), ("untagged", 10, 0.7)):
            n = homes * trials
            for correlation in (0, 0.10, 0.20):
                multiplier = 1 + (trials - 1) * correlation
                half_width = 1.96 * sqrt(reference * (1 - reference) * multiplier / n)
                yield {
                    "homes": homes,
                    "sample": sample,
                    "trials_per_home": trials,
                    "reference_rate": reference,
                    "within_home_correlation": correlation,
                    "nominal_trials": n,
                    "approx_effective_trials": round(n / multiplier, 2),
                    "approx_95_half_width_pp": round(100 * half_width, 3),
                }


def cue_rows():
    for prevalence in (0.02, 0.05, 0.10, 0.20):
        for recall, false_rate in ((0.70, 0.05), (0.80, 0.003), (0.90, 0.05)):
            precision = recall * prevalence / (recall * prevalence + false_rate * (1 - prevalence))
            limit = recall * prevalence * (1 - 0.90) / (0.90 * (1 - prevalence))
            yield {
                "prevalence": prevalence,
                "recall": recall,
                "false_positive_rate": false_rate,
                "weighted_precision": round(precision, 6),
                "max_fpr_at_target_precision": round(limit, 6),
                "zero_false_windows_for_95_upper_bound": ceil(log(0.05) / log(1 - limit)),
                "conditional_point_gate": recall >= 0.70 and precision >= 0.90,
            }


def route_rows():
    routes = (
        ("remembered_nearby", 12, 0.60, 30, 0, 0),
        ("two_room_unblocked", 24, 0.45, 54, 0, 0),
        ("two_room_queued", 24, 0.45, 54, 15, 0),
        ("difficult_floor_transition", 27, 0.45, 54, 12, 60),
    )
    for name, meters, speed, handling, wait, floor in routes:
        time = meters / speed + handling + wait + floor
        yield {
            "route": name, "total_distance_m": meters, "effective_speed_m_s": speed,
            "search_pick_handoff_s": handling, "wait_s": wait, "floor_transition_s": floor,
            "total_s": round(time, 2), "slack_s": round(120 - time, 2), "within_120_seconds": time <= 120,
        }


def load_upstream_path():
    with (ROOT / CONFIG["e133_high_path"]).open(newline="") as stream:
        return {
            int(row["calendar_year"]): int(row["us_active_households"])
            for row in csv.DictReader(stream)
            if row["prices"] == "reference"
        }


def market_targets(case_name, offer, year, index, e133_high):
    if case_name.startswith("depicted_high"):
        channel = e133_high[year]
        active = channel * offer["depicted_active_per_e133_home"] * CONFIG["high_activation_ramp"][index]
    else:
        anchor = offer["base" if case_name in ("base", "downside") else "central"]
        channel = round(anchor["channel_us_homes_2036"] * CONFIG["ordinary_channel_ramp"][index])
        demand_fraction = 0.65 if case_name == "downside" else 1
        active = channel * anchor["service_active_fraction"] * demand_fraction
    return channel, round(active)


def annual_rows(e133_high):
    for name, offer in CONFIG["offers"].items():
        for case_name, case in CONFIG["cases"].items():
            active = foreign = 0
            cumulative = npv = -offer["first_investment"] * case["cost"]
            peak_deficit = -cumulative
            prior_capital = 0
            for i in range(CONFIG["operating_years"]):
                year = CONFIG["first_year"] + i
                channel, national_active = market_targets(case_name, offer, year, i, e133_high)
                us_target = round(national_active * offer["seller_share"])
                foreign_target = round(us_target * offer["foreign_fraction"]) if year >= 2033 else 0
                retained = round(active * (1 - case["churn"]))
                foreign_retained = round(foreign * (1 - case["churn"]))
                desired = max(0, us_target - retained)
                foreign_desired = max(0, foreign_target - foreign_retained)
                automation_years = year - case["automation_year"]
                automated = automation_years >= 0
                capacity = offer["pre_automation_capacity"]
                if automated:
                    capacity = min(
                        round(
                            offer["post_automation_capacity_start"]
                            * offer["post_automation_capacity_growth"] ** automation_years
                        ),
                        offer["maximum_standard_annual_capacity"],
                    )
                contracted_capacity = 0
                if case.get("fund_high_capacity", False):
                    contracted_capacity = max(0, desired + foreign_desired - capacity)
                capacity += contracted_capacity
                new = min(capacity, desired)
                foreign_new = min(capacity - new, foreign_desired)
                start_active, start_foreign = active, foreign
                active, foreign = retained + new, foreign_retained + foreign_new
                billable = 0.5 * (start_active + active)
                foreign_billable = 0.5 * (start_foreign + foreign)
                foreign_price = offer["effective_us_price_fraction_foreign"]
                recurring = case["price"] * offer["annual_fee"] * (billable + foreign_price * foreign_billable)
                activation = case["price"] * offer["activation_fee"] * (new + foreign_price * foreign_new)
                revenue = recurring + activation
                unit_cost = offer["activation_automated" if automated else "activation_manual"]
                variable = case["cost"] * (
                    unit_cost * (new + foreign_new)
                    + offer["support_per_active_year"] * (billable + foreign_billable)
                )
                fixed = case["cost"] * offer["fixed_year_one"] * (1 + offer["fixed_growth"]) ** i
                capex = case["cost"] * (
                    offer["support_capex_per_new"] * (new + foreign_new)
                    + offer["incremental_capacity_cost_per_activation"] * contracted_capacity
                )
                capital = revenue * CONFIG["working_capital_fraction"]
                cash = revenue - variable - fixed - capex - (capital - prior_capital)
                prior_capital = capital
                cumulative += cash
                npv += cash / (1 + CONFIG["discount_rate"]) ** (i + 1)
                peak_deficit = max(peak_deficit, -cumulative)
                yield {
                    "embodiment": name, "case": case_name, "year": year,
                    "us_channel_homes": channel, "us_national_active_target": national_active,
                    "seller_us_target": us_target, "seller_us_new": new, "seller_us_active": active,
                    "seller_non_us_active": foreign, "seller_non_us_new": foreign_new,
                    "new_activations_capacity": capacity, "contracted_extra_activation_slots": contracted_capacity,
                    "unfilled_us": desired - new,
                    "unfilled_non_us": foreign_desired - foreign_new, "automation_gate_assumed": automated,
                    "recurring_revenue": round(recurring), "activation_revenue": round(activation),
                    "revenue": round(revenue), "variable_cash_cost": round(variable),
                    "fixed_cash_opex": round(fixed), "growth_cash_capex": round(capex),
                    "working_capital": round(capital), "cash_flow": round(cash),
                    "cumulative_cash": round(cumulative), "npv": round(npv),
                    "peak_cash_deficit": round(peak_deficit),
                }


def high_capacity_rows(annual):
    case = CONFIG["cases"]["depicted_high"]
    for name, offer in CONFIG["offers"].items():
        prior_national = prior_us = prior_foreign = 0
        for row in annual:
            if row["embodiment"] != name or row["case"] != "depicted_high":
                continue
            national = row["us_national_active_target"]
            us = row["seller_us_target"]
            foreign = round(us * offer["foreign_fraction"]) if row["year"] >= 2033 else 0
            retention = 1 - case["churn"]
            national_new = national - round(prior_national * retention)
            us_new = us - round(prior_us * retention)
            foreign_new = foreign - round(prior_foreign * retention)
            capacity = row["new_activations_capacity"]
            yield {
                "embodiment": name, "year": row["year"],
                "national_active_target": national,
                "minimum_national_new_including_churn": national_new,
                "seller_us_new_to_stay_on_target": us_new,
                "seller_non_us_new_to_stay_on_target": foreign_new,
                "seller_modeled_global_capacity": capacity,
                "seller_added_capacity_required_if_on_target": max(0, us_new + foreign_new - capacity),
                "seller_us_active_shortfall_with_current_capacity": us - row["seller_us_active"],
            }
            prior_national, prior_us, prior_foreign = national, us, foreign


def value_rows(service):
    rates = {(row["case"], row["task"]): row["whole_task"] for row in service}
    tasks = dict(zip(CONFIG["offers"], ("core_equal_strata", "organized", "preloaded")))
    for name, offer in CONFIG["offers"].items():
        for case in ("base", "central", "depicted_high"):
            reliability = rates[case, tasks[name]]
            weekly = offer["attempts_weekly"] * (
                reliability * offer["seconds_avoided_on_success"]
                - (1 - reliability) * offer["seconds_lost_on_failure"]
            ) - offer["seconds_weekly_setup"]
            annual_hours = weekly * 52 / 3600
            yield {
                "embodiment": name, "case": case, "rate": reliability,
                "attempts_per_week": offer["attempts_weekly"],
                "net_owner_minutes_per_week": round(weekly / 60, 2),
                "annual_time_value_at_25_usd_per_hour": round(annual_hours * 25, 2),
            }


def main():
    output = ROOT / "projections"
    service = list(service_rows())
    annual = list(annual_rows(load_upstream_path()))
    write_rows(output / "annual.csv", annual)
    write_rows(output / "depicted_capacity.csv", list(high_capacity_rows(annual)))
    write_rows(output / "service.csv", service)
    write_rows(output / "routes.csv", list(route_rows()))
    trials = list(example_audit(service))
    write_rows(output / "synthetic_trials.csv", trials)
    write_rows(output / "synthetic_audit.csv", list(audit_example_results(trials)))
    write_rows(output / "audit_precision.csv", list(audit_rows()))
    write_rows(output / "cue_precision.csv", list(cue_rows()))
    write_rows(output / "buyer_value.csv", list(value_rows(service)))


if __name__ == "__main__":
    main()
