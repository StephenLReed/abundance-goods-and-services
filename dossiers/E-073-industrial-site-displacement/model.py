"""Replay same-campus output, line labor, transition choices, and site economics."""

import json
from math import ceil
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())
BASELINE = CONFIG["baseline_line_fte"]
QUANTITY = CONFIG["baseline_monthly_good_units"]
FIRST_YEAR, LAST_YEAR = CONFIG["first_year"], CONFIG["last_year"]
OPERATING_YEARS = LAST_YEAR - FIRST_YEAR + 1


def limit(value):
    return max(0, min(1, value))


def scenarios():
    for name, offer in CONFIG["offers"].items():
        for key, case in CONFIG["cases"].items():
            yield name, offer, key, case


def unit_parameters(name, offer, key, case):
    start = max(0, offer["start_offset"] + case["delay"])
    duration = max(2, round(offer["duration_months"] * case["duration_mult"]))
    coverage = min(1, offer["task_fraction"] * case["coverage"])
    available = offer["automated_avail"]
    residual = offer["residual_manual"]
    if name == "unattended_literal" and key == "depicted_high":
        # Fully automatic handling or halted production. No routine manual bypass.
        coverage, available, residual = 1, 1, 0
        start, duration = 0, 12
    company_labor_removed = limit(coverage * available - residual)
    onsite_machine_attributable = company_labor_removed if offer["site_fraction"] == 1 else 0
    robot_equivalents = ceil(BASELINE * company_labor_removed * offer["robot_equivalents_per_replaced_fte"])
    return start, duration, company_labor_removed, onsite_machine_attributable, robot_equivalents


def monthly(name, offer, key, case):
    start, duration, effective, exact, robot_equivalents = unit_parameters(name, offer, key, case)
    for month in range(12 * OPERATING_YEARS):
        fraction = limit((month - start + 1) / duration)
        average_fraction = mean((fraction, limit((month - start) / duration)))
        site_offset = 1 - fraction * (1 - offer["site_fraction"])
        midmonth_site_offset = 1 - average_fraction * (1 - offer["site_fraction"])
        company_output = 1 - offer["transitional_output_loss"] * 4 * average_fraction * (1 - average_fraction)
        company_output += (offer["output_ratio"] * case["quality"] - 1) * average_fraction
        own_line_labor = (1 - effective * fraction) * BASELINE
        measured_original_labor = own_line_labor * site_offset
        same_campus_output = company_output * midmonth_site_offset
        finally_qualified = month >= start + duration - 1
        yield {
            "embodiment": name, "case": key, "month": f"{FIRST_YEAR + month // 12:04d}-{month % 12 + 1:02d}",
            "installed_work_fraction": round(fraction, 6), "average_installed_fraction_for_month": round(average_fraction, 6),
            "qualification_complete": finally_qualified, "entire_month_after_cutover": month >= start + duration,
            "retained_same_campus_line_fte": round(measured_original_labor, 4),
            "paid_line_fte_including_current_scope_offsite": round(own_line_labor, 4),
            "average_paid_line_fte_including_offsite": round((1 - effective * average_fraction) * BASELINE, 4),
            "additional_qualified_technical_fte": round(offer["extra_technical_fte"] * average_fraction, 4),
            "same_campus_automation_attributable_line_loss_rate": round(exact * fraction, 6),
            "plant_boundary_headcount_equivalent_reduction": round(1 - measured_original_labor / BASELINE, 6),
            "same_campus_good_output_ratio": round(same_campus_output, 6),
            "company_good_output_ratio": round(company_output, 6),
            "fully_installed_robot_equivalents": robot_equivalents,
        }


def gates(lines):
    for name, offer, key, case in scenarios():
        group = lines[(name, key)]
        dec = group[11]
        earliest = None
        for end in range(13, 21):
            segment = group[end-2:end+1]
            if all(row["entire_month_after_cutover"] and row["same_campus_good_output_ratio"] >= 0.80
                   and row["same_campus_automation_attributable_line_loss_rate"] >= 0.90 for row in segment):
                earliest = group[end]["month"]
                break
        phased = any(all(row["entire_month_after_cutover"] and row["same_campus_good_output_ratio"] >= 0.80
                         and row["same_campus_automation_attributable_line_loss_rate"] >= 0.25 for row in group[end-2:end+1])
                     for end in range(13, 21))
        exact = dec["same_campus_automation_attributable_line_loss_rate"] >= 0.90 and earliest is not None
        distinct = dec["same_campus_automation_attributable_line_loss_rate"] >= 0.25 and phased
        classification = ("severe" if exact else "staged" if distinct else
                          "relocation" if dec["plant_boundary_headcount_equivalent_reduction"] >= 0.25 and offer["site_fraction"] < 1
                          else "other_or_unresolved")
        yield {
            "embodiment": name, "case": key, "prior_preparation_assumed": case.get("prior_prepared", False),
            "december_2027_local_line_reduction": dec["plant_boundary_headcount_equivalent_reduction"],
            "december_2027_attributable_line_reduction": dec["same_campus_automation_attributable_line_loss_rate"],
            "same_campus_output_december_2027": dec["same_campus_good_output_ratio"],
            "first_qualifying_3month_severe_window_end": earliest,
            "dated_contract_case_classification": classification,
            "dated_literal_gate": exact and dec["retained_same_campus_line_fte"] == 0,
            "robot_equivalents_fully_installed": dec["fully_installed_robot_equivalents"],
            "robot_equivalents_share_mexico_2025_ifr_reference": round(dec["fully_installed_robot_equivalents"] / CONFIG["mexico_2025_ifr_installation_reference"], 5),
        }


def program_cash(lines):
    for name, offer, key, case in scenarios():
        group = lines[(name, key)]
        base_cost = CONFIG["loaded_line_cost_per_fte"] * case["wage"]
        technical_cost = CONFIG["loaded_incremental_technical_cost_per_fte"]
        unit_contribution = CONFIG["sale_per_normalized_unit"] - CONFIG["initial_nonlabor_cost_per_unit"]
        baseline_cash = QUANTITY * 12 * unit_contribution - BASELINE * base_cost
        capital = offer["capital"] * case["cost"]
        preparation = capital * offer["preparation_fraction"]
        cum = npv = -preparation
        peak = preparation
        previous_fraction = previous_working_cash = 0
        for index in range(OPERATING_YEARS):
            annual = group[index*12:index*12+12]
            year = FIRST_YEAR + index
            end_fraction = annual[-1]["installed_work_fraction"]
            fraction_mean = mean(row["average_installed_fraction_for_month"] for row in annual)
            normalized_unit_volume = QUANTITY * sum(row["company_good_output_ratio"] for row in annual)
            old_site_volume = QUANTITY * sum(row["same_campus_good_output_ratio"] for row in annual)
            sales = normalized_unit_volume * CONFIG["sale_per_normalized_unit"]
            consumed_material = normalized_unit_volume * CONFIG["initial_nonlabor_cost_per_unit"]
            line_wages = base_cost * mean(row["average_paid_line_fte_including_offsite"] for row in annual)
            extra_skilled = technical_cost * mean(row["additional_qualified_technical_fte"] for row in annual)
            tools = offer["annual_tools_and_energy"] * fraction_mean * case["cost"]
            investment = (end_fraction - previous_fraction) * (capital - preparation)
            maintenance = offer["annual_maintenance_capex"] * fraction_mean * case["cost"]
            actual_savings = BASELINE * base_cost - line_wages
            termination = max(0, end_fraction - previous_fraction) * (BASELINE - group[-1]["paid_line_fte_including_current_scope_offsite"])
            termination *= offer["direct_disposition_mix"][0] * 0.35 * base_cost
            difference_in_sales = sales - 12 * QUANTITY * CONFIG["sale_per_normalized_unit"]
            working_cash = difference_in_sales * 0.07
            delta = sales - consumed_material - line_wages - extra_skilled - tools - baseline_cash
            cash = delta - investment - maintenance - termination - (working_cash - previous_working_cash)
            cum += cash
            peak = max(peak, -cum)
            npv += cash / (1 + CONFIG["real_discount"]) ** (index + 1)
            yield {
                "embodiment": name, "case": key, "year": year,
                "same_campus_normalized_good_units": round(old_site_volume),
                "company_manufacturing_normalized_good_units": round(normalized_unit_volume),
                "company_product_revenue": round(sales), "avoided_equivalent_line_wages": round(actual_savings),
                "added_technical_payroll": round(extra_skilled), "operating_energy_and_tool_cost": round(tools),
                "asset_maintenance_capex": round(maintenance), "installation_capex": round(investment),
                "year_zero_qualification_and_procurement": round(preparation),
                "affected_worker_support_and_settlement": round(termination), "incremental_cash": round(cash),
                "cumulative_incremental_cash": round(cum), "incremental_npv": round(npv),
                "peak_incremental_deficit": round(peak),
            }
            previous_fraction, previous_working_cash = end_fraction, working_cash


def staffing_flows():
    for name, offer, key, case in scenarios():
        _, _, effective, exact, equivalent = unit_parameters(name, offer, key, case)
        removed = BASELINE * effective
        disposition = [round(removed * share) for share in offer["direct_disposition_mix"]]
        yield {
            "embodiment": name, "case": key,
            "net_company_line_fte_reduction": round(removed),
            "baseline_equivalent_annual_line_hours_removed": round(removed * CONFIG["worked_hours_per_fte_year"]),
            "independent_same_campus_automation_fte_reduction": round(exact * BASELINE),
            "original_fte_weighted_involuntary_departure_assumption": disposition[0],
            "original_fte_weighted_transfer_assumption": disposition[1],
            "original_fte_weighted_reduced_schedule_assumption": disposition[2],
            "original_fte_weighted_other_exit_assumption": disposition[3],
            "additional_technical_fte": offer["extra_technical_fte"], "installed_robot_equivalents": equivalent,
        }


def vendor_cash():
    for key, intake, friction, unit_fee in (("base", 0.58, 1.17, 1.0), ("central", 1.0, 1.0, 1.0),
                                           ("depicted_high", 1.65, 0.92, 0.91), ("late_robotics", 0.69, 1.24, 1.0),
                                           ("downside", 0.52, 1.30, 0.90)):
        first_cost = 2850000 * friction
        cumulative = npv = -first_cost
        active = overseas = used_us = used_overseas = working = 0
        for year in range(FIRST_YEAR, LAST_YEAR + 1):
            age = year - FIRST_YEAR
            fresh_us = min(round(intake * (1 + age * 0.72)), CONFIG["partner_market_us_site_frame"] - used_us)
            fresh_foreign = round(fresh_us * 0.49) if age >= 2 else 0
            fresh_foreign = min(fresh_foreign, CONFIG["partner_market_mexico_other_site_frame"] - used_overseas)
            current, foreign_current = round(active * 0.89) + fresh_us, round(overseas * 0.89) + fresh_foreign
            used_us, used_overseas = used_us + fresh_us, used_overseas + fresh_foreign
            rev = (2_900_000 * (fresh_us + fresh_foreign * 0.89)
                   + 510000 * ((active + current) / 2 + (overseas + foreign_current) * 0.89 / 2)) * unit_fee
            cost = (1_930_000 * (fresh_us + fresh_foreign)
                    + 195000 * (active + current + overseas + foreign_current) / 2
                    + 1_380_000 * 1.08 ** age) * friction
            capex = 190000 * (fresh_us + fresh_foreign) * friction
            next_working = 0.11 * rev
            cash = rev - cost - capex - (next_working - working)
            cumulative += cash
            npv += cash / 1.12 ** (age + 1)
            yield {
                "case": key, "year": year, "us_new_sites": fresh_us, "export_new_sites": fresh_foreign,
                "us_active": current, "international_active": foreign_current, "revenue": round(rev),
                "operating_cost": round(cost), "new_site_tools_capex": round(capex), "cash_flow": round(cash),
                "cumulative_cash": round(cumulative), "npv": round(npv),
            }
            active, overseas, working = current, foreign_current, next_working


def burden_grid():
    for fte in (8000, 9000, 10000):
        for target in (0.25, 0.90, 0.95, 1):
            for equivalents in (2, 4):
                yield {
                    "baseline_fte": fte, "target_line_reduction": target,
                    "illustrative_fte_per_equivalent": equivalents,
                    "required_robot_equivalents": ceil(fte * target / equivalents),
                    "average_fte_shift_per_week_52w": round(fte * target / 52, 3),
                    "average_fte_shift_per_week_26w": round(fte * target / 26, 3),
                    "output_per_remaining_line_fte_multiplier_at_80pct_output": round(0.8 / (1 - target), 5) if target < 1 else None,
                }


def fixture():
    for case, labor, outsourced, output, successor in (
        ("severe_same_site", 800, 0, (0.83, 0.81, 0.86), 0),
        ("offsite_hours_count", 700, 300, (0.84, 0.85, 0.82), 0),
        ("one_bad_month", 800, 0, (0.82, 0.79, 0.91), 0),
        ("new_campus_shipment", 0, 0, (0.10, 0.11, 0.16), 0.92),
    ):
        rate = 1 - (labor + outsourced) / BASELINE
        yield {
            "fixture": case, "retained_local_hours_fte_equivalent": labor,
            "reassigned_or_outsourced_equivalent_fte": outsourced,
            "apparent_local_line_reduction": round(1 - labor / BASELINE, 5),
            "in_scope_line_reduction_before_cause_review": round(rate, 5),
            "original_campus_output_m1": output[0], "original_campus_output_m2": output[1],
            "original_campus_output_m3": output[2], "successor_output_ratio": successor,
            "both_arithmetic_thresholds": rate >= 0.90 and min(output) >= 0.80,
        }


def wage_sensitivity(finance):
    for name in CONFIG["offers"]:
        for key in ("central", "depicted_high"):
            rows = [r for r in finance if r["embodiment"] == name and r["case"] == key]
            avoided_pv = sum(r["avoided_equivalent_line_wages"] / 1.12 ** (i + 1) for i, r in enumerate(rows))
            last = rows[-1]
            for share in (0.65, 0.80, 1.00):
                yield {
                    "embodiment": name, "case": key, "line_wage_savings_realization_share": share,
                    "incremental_npv": round(last["incremental_npv"] - (1 - share) * avoided_pv),
                }


def main():
    lines = {(name, key): list(monthly(name, offer, key, case)) for name, offer, key, case in scenarios()}
    finance = list(program_cash(lines))
    for name, rows in (
        ("first_21_months", [r for series in lines.values() for r in series[:21]]), ("dated_gates", gates(lines)),
        ("annual_campus_cash", finance), ("staffing_flows", staffing_flows()), ("wage_sensitivity", wage_sensitivity(finance)),
        ("integration_business", vendor_cash()), ("capacity_sensitivity", burden_grid()),
        ("synthetic_boundary_checks", fixture()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(rows))


if __name__ == "__main__":
    main()
