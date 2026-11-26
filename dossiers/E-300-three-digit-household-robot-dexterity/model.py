"""Replay end-effector force, human comparison and capacity-constrained cash."""

import csv
import json
from math import ceil, log2, sqrt
from pathlib import Path
from random import Random
from statistics import NormalDist, median
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())


def contact_grid():
    for mass in (0.15, 0.40, 0.65):
        for friction in (0.25, 0.40, 0.55):
            for palm_fraction in (0, 0.35):
                for pad_area_mm2 in (260, 525):
                    normal = 2 * 9.81 * mass * (1 - palm_fraction) / friction
                    yield {
                        "mass_kg": mass, "assumed_friction": friction, "palm_static_load_fraction": palm_fraction,
                        "assumed_effective_combined_area_mm2": pad_area_mm2,
                        "total_normal_force_n": round(normal, 3),
                        "mean_pressure_kpa": round(1000 * normal / pad_area_mm2, 3),
                    }


def geometry_grid():
    for width_mm in (12, 20, 28):
        for opening_mm in (15, 23, 32, 44):
            minimum = width_mm + 2 * (1.5 + 1.0)
            yield {
                "candidate_finger_width_mm": width_mm, "fixture_opening_mm": opening_mm,
                "required_side_uncertainty_and_clearance_mm": 2.5, "minimum_opening_mm": minimum,
                "straight_single_finger_feasible_in_proxy": opening_mm >= minimum,
            }


def test_fixture():
    rng = Random(300)
    names = list(CONFIG["synthetic_performance"])
    for home in range(1, 51):
        difficulty = rng.uniform(-0.10, 0.10)
        for j, family in enumerate(CONFIG["tasks"]):
            for trial in range(1, 11):
                object_effect = rng.uniform(-0.06, 0.06)
                common = rng.random()
                for name in names:
                    options = CONFIG["synthetic_performance"][name]
                    chance = max(0, min(0.995, options["rates"][j] + difficulty + object_effect))
                    draw = common if rng.random() < 0.42 else rng.random()
                    accepted = draw < chance
                    time = options["median_times"][j] * rng.uniform(0.79, 1.22)
                    failure = ("slip", "pose", "timeout", "stop", "rescue")[(home + trial) % 5]
                    yield {
                        "variant": name, "layout": home, "family": family, "attempt": trial,
                        "stratum": "palm_allowed" if trial % 2 else "fingertip_only",
                        "result": "accepted" if accepted else failure,
                        "elapsed_s": round(time, 2) if accepted else 60 if failure == "timeout" else round(time + 6, 2),
                        "unassisted_acceptance": accepted,
                    }


def comparison_stats(trials):
    by_variant_family = {}
    for row in trials:
        by_variant_family.setdefault((row["variant"], row["family"]), []).append(row)
    replicates = 1800
    layouts = 50
    rng = Random(300_050)
    bootstrap_index = [[rng.randrange(layouts) for _ in range(layouts)] for _ in range(replicates)]
    for (name, family), observed in by_variant_family.items():
        if name == "human":
            continue
        reference = by_variant_family[("human", family)]
        for stratum in ("all", "palm_allowed", "fingertip_only"):
            robot = [r for r in observed if stratum in ("all", r["stratum"])]
            human = [r for r in reference if stratum in ("all", r["stratum"])]
            robot_count = sum(r["unassisted_acceptance"] for r in robot)
            human_count = sum(r["unassisted_acceptance"] for r in human)
            trial_n = len(robot)
            nominal_rate = robot_count / trial_n
            attempts_per_layout = trial_n / layouts
            paired_net = [0] * layouts
            for bot, person in zip(robot, human, strict=True):
                paired_net[bot["layout"] - 1] += bot["unassisted_acceptance"] - person["unassisted_acceptance"]
            resamples = sorted(sum(paired_net[i] for i in draw) / trial_n for draw in bootstrap_index)
            lower95 = resamples[int(replicates * 0.05)]
            family_lower = resamples[int(replicates * 0.0125)]
            robot_time = median(r["elapsed_s"] for r in robot if r["unassisted_acceptance"])
            human_time = median(r["elapsed_s"] for r in human if r["unassisted_acceptance"])
            ratio = robot_time / human_time
            yield {
                "variant": name, "family": family, "stratum": stratum, "layouts": layouts,
                "attempts_per_layout": int(attempts_per_layout), "robot_success": round(nominal_rate, 6),
                "human_success": round(human_count / trial_n, 6),
                "difference": round((robot_count - human_count) / trial_n, 6),
                "layout_bootstrap_lower_95": round(lower95, 6), "familywise_lower_98_75": round(family_lower, 6),
                "robot_median_success_seconds": round(robot_time, 3), "human_median_success_seconds": round(human_time, 3),
                "time_ratio": round(ratio, 6),
                "simulated_point_and_strict_interval_and_time": nominal_rate >= 0.9 and family_lower >= -0.1 and ratio <= 1.5,
            }


def trial_sizing():
    normal = NormalDist()
    alpha = 0.05 / 4
    limit = normal.inv_cdf(1 - alpha)
    for sd in (0.12, 0.20, 0.28):
        for real_difference in (-0.06, -0.04, -0.02, 0.0):
            for layouts in (30, 60, 120, 160):
                se = sd / sqrt(layouts)
                chance = normal.cdf((real_difference + 0.10) / se - limit)
                yield {
                    "assumed_layout_paired_sd": sd, "true_robot_minus_human": real_difference, "layouts": layouts,
                    "assumed_per_family_alpha": alpha,
                    "margin_only_power_approx": round(chance, 6),
                    "layouts_needed_for_80pct_margin_power": ceil((sd * (limit + normal.inv_cdf(0.80)) / (real_difference + 0.10)) ** 2),
                }


def upstream():
    with (ROOT / CONFIG["e133_reference_path"]).open(newline="") as stream:
        return {int(r["calendar_year"]): (int(r["us_active_households"]), int(r["us_households_with_two_active_units"]))
                for r in csv.DictReader(stream) if r["prices"] == "reference"}


def learning_parts(offer, cumulative_good):
    learning = max(offer["min_parts_fraction"], (max(10000, cumulative_good) / 10000) ** log2(offer["progress_ratio"]))
    return sum(offer["parts"].values()) * learning


def matched_volume():
    for name, offer in CONFIG["embodiments"].items():
        for volume in (10000, 100000, 1000000, 20000000, 50000000, 100000000):
            for automated in (False, True):
                parts = learning_parts(offer, volume)
                labor = offer["labor_after" if automated else "labor_before"]
                yield_gate = offer["yield_after" if automated else "yield_before"]
                direct = (parts + labor) / yield_gate
                yield {
                    "embodiment": name, "cumulative_good_units": volume, "automated": automated,
                    "parts_cash_per_start": round(parts, 2), "first_pass_yield": yield_gate,
                    "conversion_and_parts_per_good": round(direct, 2),
                    "conversion_parts_and_delivery_per_good": round(direct + offer["delivery_reserve_per_new"], 2),
                }


def market(case_name, offer, index, high):
    if case_name.startswith("depicted_high"):
        installed, two = high
        return (installed, round(installed * offer["high_attach"] * CONFIG["depicted_attach_ramp"][index]),
                two / installed * offer["outdoor_eligibility_high"])
    anchor = "base" if case_name in ("base", "downside") else "central"
    reachable = round(offer[anchor + "_channel"] * CONFIG["standard_channel_growth"][index])
    stress = 0.63 if case_name == "downside" else 1
    return reachable, round(reachable * offer[anchor + "_attach"] * stress), 0.025


def annual(high):
    for name, offer in CONFIG["embodiments"].items():
        for case_name, case in CONFIG["cases"].items():
            yield from replay(name, offer, case_name, case, high)


def replay(name, offer, case_name, case, high):
    us = abroad = second = built = prior_wc = prior_channel_active = 0
    cumulative = npv = -offer["initial_cash"] * case["parts_cost"]
    peak = -cumulative
    retention = 1 - case["attrition"]
    for index in range(CONFIG["years"]):
        year = CONFIG["first_year"] + index
        reach, channel, second_share = market(case_name, offer, index, high[year])
        target_us = round(channel * offer["seller_share"])
        target_abroad = round(target_us * offer["foreign"]) if year >= 2033 else 0
        keep_us, keep_abroad, keep_second = (round(n * retention) for n in (us, abroad, second))
        need_us, need_abroad = max(0, target_us - keep_us), max(0, target_abroad - keep_abroad)
        need_second = max(0, round((target_us + target_abroad) * second_share) - keep_second)
        warranty = round((us + abroad + second) * offer["warranty_replacement"])
        automated = year >= case["automation_calendar"]
        production_yield = offer["yield_after" if automated else "yield_before"] + case["yield_delta"]
        starts_cap = offer["standard_starts_before"]
        if automated:
            ramp = offer["first_automated_starts"] * offer["automated_growth"] ** (year - case["automation_calendar"])
            starts_cap = min(round(ramp), offer["maximum_standard_starts"])
        demand_units = need_us + need_abroad + need_second + warranty
        new_starts = max(0, ceil(demand_units / production_yield) - starts_cap) if case.get("extra_factory") else 0
        starts = min(starts_cap + new_starts, ceil(demand_units / production_yield))
        good = min(demand_units, int(starts * production_yield))
        # Service replacements precede new households, then abroad, then second units.
        served_warranty = min(warranty, good)
        new_us = min(need_us, good - served_warranty)
        new_abroad = min(need_abroad, good - served_warranty - new_us)
        actual_second_need = max(0, round((keep_us + keep_abroad + new_us + new_abroad) * second_share) - keep_second)
        new_second = min(actual_second_need, good - served_warranty - new_us - new_abroad)
        end_us, end_abroad, end_second = keep_us + new_us, keep_abroad + new_abroad, keep_second + new_second
        bill_us, bill_abroad = (us + end_us) / 2, (abroad + end_abroad) / 2
        discounted_foreign = 0.86
        paid_modules = new_us + new_abroad + new_second
        second_price_factor = 1 - (1 - discounted_foreign) * end_abroad / max(1, end_us + end_abroad)
        hardware = case["price"] * offer["module_price"] * (new_us + new_abroad * discounted_foreign + new_second * second_price_factor)
        support = case["price"] * offer["annual_support_price"] * (bill_us + bill_abroad * discounted_foreign)
        revenue = hardware + support
        parts_per_start = learning_parts(offer, built + good / 2) * case["parts_cost"]
        labor_per_start = offer["labor_after" if automated else "labor_before"] * case["parts_cost"]
        variable = ((parts_per_start + labor_per_start) * starts
                    + case["parts_cost"] * (offer["delivery_reserve_per_new"] * (paid_modules + served_warranty)
                                            + offer["yearly_support"] * (bill_us + bill_abroad)))
        fixed = offer["fixed_year_one"] * (1 + offer["fixed_growth"]) ** index * case["parts_cost"]
        growth_capex = (starts * offer["normal_growth_capex_per_start"]
                        + new_starts * offer["cash_per_new_start_capacity"]) * case["parts_cost"]
        wc = revenue * CONFIG["working_capital_rate"]
        cash = revenue - variable - fixed - growth_capex - (wc - prior_wc)
        cumulative += cash
        npv += cash / (1 + CONFIG["discount"]) ** (index + 1)
        peak = max(peak, -cumulative)
        yield {
            "embodiment": name, "case": case_name, "year": year, "us_compatible_homes": reach,
            "national_paid_household_target": channel, "national_first_or_churn_activations": channel - round(prior_channel_active * retention),
            "seller_us_target": target_us, "seller_us_active": end_us, "seller_foreign_active": end_abroad,
            "seller_second_modules_active": end_second, "seller_new_us_homes": new_us, "seller_new_foreign_homes": new_abroad,
            "seller_new_second_modules": new_second, "seller_warranty_replacements": served_warranty,
            "warranty_unfilled": warranty - served_warranty, "ends_below_target_us": target_us - end_us,
            "planned_standard_starts": starts_cap, "extra_start_capacity": new_starts, "starts": starts,
            "factory_good": good, "unused_good_supply": good - (paid_modules + served_warranty), "assembly_gate_assumed": automated,
            "first_pass_yield": round(production_yield, 4),
            "parts_cost_per_start": round(parts_per_start, 2), "production_cost_per_good": round((parts_per_start + labor_per_start) * starts / good, 2) if good else 0,
            "revenue": round(revenue), "hardware_revenue": round(hardware), "recurring_revenue": round(support),
            "variable_cash_cost": round(variable), "fixed_opex": round(fixed), "growth_cash_capex": round(growth_capex),
            "working_capital": round(wc), "cash": round(cash), "cumulative": round(cumulative), "npv": round(npv), "peak_deficit": round(peak),
        }
        us, abroad, second = end_us, end_abroad, end_second
        built, prior_wc, prior_channel_active = built + good, wc, channel


def main():
    fixture = list(test_fixture())
    for name, records in (
        ("annual", annual(upstream())), ("contact", contact_grid()), ("clearance", geometry_grid()),
        ("matched_volume", matched_volume()),
        ("synthetic_trials", fixture), ("synthetic_comparator", comparison_stats(fixture)), ("sample_sizing", trial_sizing()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(records))


if __name__ == "__main__":
    main()
