#!/usr/bin/env python3
"""Replay service cohorts, buyer economics and a synthetic qualification exercise."""
import itertools
import json
import sys
from math import ceil
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, R, BUYER = (A[key] for key in ("term", "source_test", "readiness", "buyer"))
CASES = {name: A["cases"].get(case.get("inherit"), {}) | case for name, case in A["cases"].items()}


def simulate(offer_name, case_name):
    offer, case = A["offers"][offer_name], CASES[case_name]
    starts = offer["depicted_pilots" if case_name.startswith("depicted") else "central_pilots"]
    rows = []
    cohort = npv = cumulative = gap = receivables = peak_capacity = 0
    qualified_year = R["first_robot_support_year"] + (R["robotics_delay_years"] if case.get("delay") else 0)
    for step, intended in enumerate(starts):
        year = T["first_year"] + step
        delay_limited = R["first_robot_support_year"] <= year < qualified_year
        supported = year >= qualified_year
        new_pilots = round(intended * case["pilot_scale"] * (R["late_install_throughput_fraction"] if delay_limited else 1))
        accepted = round(new_pilots * min(1, offer["qualified_yield"] * case["yield_factor"]))
        carry = round(cohort * case["paid_retention"])
        cohort = carry + accepted
        active_equivalent = carry + 0.5 * accepted
        integration_hours = offer["integration_hours_robot_supported" if supported else "integration_hours_staffed"]
        total_paid_integration = new_pilots * integration_hours
        cash_revenue = case["price"] * (
            new_pilots * offer["pilot_fee"] + accepted * offer["acceptance_fee"]
            + active_equivalent * offer["annual_service_fee"]
        )
        cost = case["cost"] * (
            offer["base_annual_opex"] + total_paid_integration * R["staffed_full_loaded_specialist_hour"]
            + new_pilots * offer["attempt_equipment_and_qa"] + accepted * offer["successful_site_install_cost"]
            + active_equivalent * offer["annual_variable_support_cost"]
        )
        setup = (offer["startup_capital"] if not step else 0) + max(0, new_pilots - peak_capacity) * offer["lab_capital_per_new_pilot_capacity"]
        peak_capacity = max(peak_capacity, new_pilots)
        incremental_wc = cash_revenue * T["seller_receivables_fraction"] - receivables
        receivables += incremental_wc
        cash = cash_revenue - cost - setup - incremental_wc
        cumulative += cash
        gap = max(gap, -cumulative)
        npv += cash / (1 + T["discount_rate_real"]) ** (step + 1)
        buyer_close = case["price"] * (offer["pilot_fee"] + offer["acceptance_fee"]) + offer["buyer_site_work"] + offer["arm_labor_hours"] * R["demonstrator_loaded_hour"]
        plant_opex = BUYER["incremental_operating_cost"] * case["cost"] + case["price"] * offer["annual_service_fee"]
        paid_hours_shifted = offer["productive_hours_reallocated"] * case["shifts"] * BUYER["hours_per_full_shift_year"]
        gross_hours_value = paid_hours_shifted * R["demonstrator_loaded_hour"]
        cash_value = gross_hours_value * case["cash_fraction"] - plant_opex
        total_value = cash_value + gross_hours_value * (1 - case["cash_fraction"]) * BUYER["beneficial_redeployment_fraction"]
        payback = (buyer_close + BUYER["common_robot_ready_sunk_basis"]) / total_value if total_value > 0 else None
        greenfield = (buyer_close + BUYER["greenfield_incremental_robot_capital"]) / total_value if total_value > 0 else None
        rows.append({
            "offer": offer_name, "case": case_name, "year": year, "pilots": new_pilots, "accepted_task_cells": accepted,
            "active_paid_cells_end": cohort, "physical_robot_support_assumed": int(supported),
            "paid_specialist_hours": total_paid_integration, "specialist_fte_equivalent": ceil(total_paid_integration / R["staff_available_hours_year"]),
            "revenue": round(cash_revenue), "cash_opex": round(cost), "capital": round(setup), "cash_flow": round(cash),
            "receivables_ending": round(receivables), "cumulative_cash": round(cumulative), "cash_npv_to_date": round(npv), "peak_financing_gap": round(gap),
            "buyer_accepted_setup": round(buyer_close), "buyer_operating_cost": round(plant_opex),
            "annual_buyer_employer_cash_benefit": round(cash_value), "annual_buyer_value_including_redeployment": round(total_value),
            "buyer_paid_back_years_ready": round(payback, 2) if payback is not None else None,
            "buyer_paid_back_years_greenfield": round(greenfield, 2) if greenfield is not None else None
        })
        assert accepted <= new_pilots and accepted <= cohort
        assert offer["arm_labor_hours"] <= G["employee_max_paid_hours"] and integration_hours <= G["integration_max_hours"]
    return rows


def sign_flip_p_for_positive_effect(block_differences):
    """One-sided exact randomization p value for paired randomized blocks under a sharp zero-effect null."""
    observed = sum(block_differences)
    extreme = sum(sum(value * sign for value, sign in zip(block_differences, signs)) >= observed
                  for signs in itertools.product((-1, 1), repeat=len(block_differences)))
    return extreme / (2 ** len(block_differences))


def randomization_lower_bound(differences):
    low, high = -50.0, float(mean(differences))
    for _ in range(25):
        mid = (low + high) / 2
        centered = [value - mid for value in differences]
        if sign_flip_p_for_positive_effect(centered) <= G["one_sided_alpha"]:
            low = mid
        else:
            high = mid
    return low / 50


def benchmark():
    b = A["benchmark"]
    checks = []
    quality = b["completed_first_pass"] / b["scheduled_cycles"]
    assistance = b["assisted_attempts"] / b["scheduled_cycles"]
    relative_rate = b["completed_first_pass"] / b["scheduled_hours"] / b["incumbent_first_pass_per_hour"]
    assert b["scheduled_cycles"] >= G["scheduled_cycles"] and b["scheduled_hours"] >= G["scheduled_production_hours"]
    enabled = b["enabled_first_pass_by_block_of_50"]
    assert sum(enabled) == b["completed_first_pass"]
    for label in ("pretrained_only", "trained_without_wearable"):
        baseline = b[f"{label}_first_pass_by_block_of_50"]
        pair_differences = [a - z for a, z in zip(enabled, baseline, strict=True)]
        difference = mean(pair_differences) / 50
        p_value = sign_flip_p_for_positive_effect(pair_differences)
        lower = randomization_lower_bound(pair_differences)
        checks.append({
            "ablation": label, "paired_blocks": len(enabled), "cycles_per_arm": len(enabled) * 50,
            "enabled_quality": round(quality, 4), "enabled_assistance": round(assistance, 4), "relative_accepted_rate": round(relative_rate, 4),
            "observed_improvement": round(difference, 4), "exact_one_sided_p_zero_effect": round(p_value, 6),
            "point_improvement_meets_floor": int(difference >= G["improvement_points"]),
            "synthetic_one_sided_95_lower": round(lower, 4),
            "synthetic_task_criteria": int(quality >= G["quality_minimum"] and assistance <= G["assistance_maximum"]
                                      and relative_rate >= G["output_per_scheduled_hour_minimum"]
                                      and difference >= G["improvement_points"] and p_value <= G["one_sided_alpha"] and lower > 0)
        })
    return checks


def main():
    results = {(offer, case): simulate(offer, case) for offer in A["offers"] for case in CASES}
    demo = benchmark()
    lines = [
        "# E-224 replay", "",
        "Dollar amounts use constant 2026 USD. Accepted cells are modeled commercial stages. Formal scored cases require documented field evidence and follow-up.", "",
        "| Offer | Case | 2036 pilots | Accepted cells | Year-end paid cells | Seller revenue $m | Ten-year NPV $m | Peak sponsor funding $m | Buyer annual economic benefit $k |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|"
    ]
    for (offer, case), rows in results.items():
        y = rows[-1]
        lines.append(
            f"| {offer} | {case} | {y['pilots']:,} | {y['accepted_task_cells']:,} | {y['active_paid_cells_end']:,} | "
            f"{y['revenue']/1e6:.2f} | {y['cash_npv_to_date']/1e6:.2f} | {y['peak_financing_gap']/1e6:.2f} | "
            f"{y['annual_buyer_value_including_redeployment']/1000:.1f} |"
        )
    market = A["market"]
    us_tam = market["us_2025_annual_robots"] * market["revenue_per_eligible_first_year"]
    sam = us_tam * market["qualified_us_flow_fraction"]
    world_tam = market["global_2025_annual_robots_floor"] * market["revenue_per_eligible_first_year"]
    high = results["wearable_and_cell_sensors", "depicted_high"][-1]
    high_target = A["high_adoption"]
    high_role_pipeline = round(high["accepted_task_cells"] * high_target["wearable_whole_role_yield"])
    assert high["year"] == T["score_year"] and high["pilots"] == high_target["seller_2036_wearable_pilots"]
    assert all(check["synthetic_task_criteria"] == 1 for check in demo)
    lines.extend([
        "", f"The installed-flow U.S. TAM proxy is ${us_tam/1e9:.2f}bn/year. "
        f"At the 15% site and workflow eligibility assumption, U.S. SAM is ${sam/1e6:.1f}m/year. "
        f"World flow at the same U.S. bundling price implies ${world_tam/1e9:.1f}bn as a scale-only proxy.",
        "", f"Depiction adoption screen is at least {high_target['minimum_independent_operators']} unrelated task operators and "
        f"{high_target['minimum_wearable_whole_role_cases']} wearable-led whole-role deployment, all with independent records. "
        f"The high seller's {high['accepted_task_cells']:,} task placements at modeled role yield correspond to {high_role_pipeline:,} role candidates "
        "before independent task-mix and two-month evidence. The count cannot establish an employment outcome.",
        "", "The synthetic benchmark illustrates the acceptance arithmetic and a zero-effect randomization check. "
        "Auditors must obtain actually randomized or otherwise defensible paired blocks, event provenance, documented teach limits and real follow-up."
    ])
    write_rows(HERE / "projections" / "annual.csv", [row for values in results.values() for row in values])
    write_rows(HERE / "projections" / "qualification-example.csv", demo)
    (HERE / "projections" / "summary.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
