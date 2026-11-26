"""Replay monthly labor stocks, case-resolution gates and transition-program finance."""

import csv
import json
from math import log, prod
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())
FORCE = CONFIG["labor_force_m"]
BASELINE = CONFIG["baseline_u3"]
BASE_EMPLOYMENT = FORCE * (1 - BASELINE)


def labor_stocks(case):
    search = exits = 0.0
    lost = case["unique_direct_m"] / 36
    for month in range(36):
        prior_search = search
        exits = (exits * (1 - case["regain_work"])
                 + prior_search * case["leave_search"] + lost * case["exit_immediate"])
        search = (search * (1 - case["find_work"] - case["leave_search"])
                  + lost * case["enter_search"] + case["new_search_m"])
        labor_force = FORCE - exits
        unemployment = FORCE * BASELINE + search
        yield {
            "month": f"{2033 + (month + 9) // 12:04d}-{(month + 9) % 12 + 1:02d}",
            "monthly_direct_losses_m": lost,
            "additional_other_search_inflow_m": case["new_search_m"],
            "added_search_m": search,
            "added_exits_m": exits,
            "labor_force_m": labor_force,
            "employment_m": labor_force - unemployment,
            "unemployment_m": unemployment,
            "u3": unemployment / labor_force,
        }


def bisect_minimum(predicate, lower, upper):
    assert predicate(upper)
    for _ in range(55):
        midpoint = (lower + upper) / 2
        if predicate(midpoint):
            upper = midpoint
        else:
            lower = midpoint
    return upper


def summarize(case):
    history = list(labor_stocks(case))
    unemployment = mean(r["u3"] for r in history[-24:])
    denominator = mean(r["employment_m"] for r in history)
    return unemployment, case["unique_direct_m"] / denominator, history


def solve_depicted():
    path = CONFIG["response_paths"]["depicted"]
    # Find the least net hiring/search inflow at a given starting near-target level of direct losses.
    initial_direct = CONFIG["depicted_gross_floor"] * BASE_EMPLOYMENT
    def adjusted(direct):
        starting = {**path, "unique_direct_m": direct, "new_search_m": 0}
        entrants = bisect_minimum(lambda n: summarize({**starting, "new_search_m": n})[0]
                                  >= CONFIG["depicted_average_u3"], 0, 3)
        return {**starting, "new_search_m": entrants}
    actual_direct = bisect_minimum(lambda n: summarize(adjusted(n))[1] >= CONFIG["depicted_gross_floor"],
                                  CONFIG["depicted_gross_floor"] * BASE_EMPLOYMENT * 0.5, initial_direct)
    return adjusted(actual_direct)


def month_rows(paths):
    for name, path in paths.items():
        for row in labor_stocks(path):
            yield {"case": name, **{field: round(value, 7) if isinstance(value, float) else value for field, value in row.items()}}


def macro_rows(paths):
    for name, path in paths.items():
        u3, direct_rate, history = summarize(path)
        final = history[-1]
        log_offset = -0.60 * log(final["employment_m"] / BASE_EMPLOYMENT) / 4
        yield {
            "case": name, "unique_direct_losses_m": round(path["unique_direct_m"], 6),
            "other_search_per_month_m": round(path["new_search_m"], 6),
            "direct_share_average_employment": round(direct_rate, 6),
            "u3_24_month_mean": round(u3, 6), "u3_counterfactual": BASELINE, "difference_pp": round((u3 - BASELINE) * 100, 5),
            "last_month_added_search_m": round(final["added_search_m"], 5),
            "last_month_added_exits_m": round(final["added_exits_m"], 5),
            "last_month_employment_m": round(final["employment_m"], 5),
            "extra_annual_log_points_at_fixed_output": round(100 * log_offset, 5),
        }


def extreme():
    for force in (145, 160, 175, 190):
        employed = force * 0.25
        losses = BASE_EMPLOYMENT - employed
        physical_substitution = losses - 30 + 15
        for annual_global_units_m in (20, 50, 100):
            global_ramp = annual_global_units_m ** 0.25
            output_2034 = sum(global_ramp ** year for year in range(1, 5))
            for allocation in (38428 / 603307, 0.20):
                starts = output_2034 * allocation * 0.8
                ends = (output_2034 + 2 * annual_global_units_m) * allocation * 0.8
                yield {
                    "labor_force_at_75pct_u3_m": force, "employed_m": employed, "unemployed_m": force - employed,
                    "net_employment_drop_m": round(losses, 5),
                    "required_robot_linked_substitution_after_software_and_new_jobs_m": round(physical_substitution, 5),
                    "world_worksite_output_per_year_from_2034_m": annual_global_units_m,
                    "us_shipment_fraction": round(allocation, 7), "commissioned_share": 0.8,
                    "active_worksite_robots_sep_2034_m": round(starts, 5), "active_worksite_robots_sep_2036_m": round(ends, 5),
                    "former_worker_equivalent_per_robot_start": round(physical_substitution / starts, 5),
                    "former_worker_equivalent_per_robot_end": round(physical_substitution / ends, 5),
                    "unchanged_output_per_worker_multiplier": round(BASE_EMPLOYMENT / employed, 5),
                }


def probability_fixture():
    # Preserve the report's illustrative conditional judgments, not an estimated likelihood fit.
    for label, gates in (("slower", (0.005, 0.05, 0.15)), ("central", (0.025, 0.12, 0.25)),
                         ("faster", (0.10, 0.35, 0.45))):
        yield {
            "case": label, "conditional_on_early_e037_and_50m_qualified_world_worksite_output": True,
            "sufficient_net_employment_drop": gates[0], "job_search_and_recall_given_loss": gates[1],
            "duration_given_qualifying_month": gates[2],
            "chance_one_75pct_month": round(prod(gates[:2]), 7),
            "chance_75pct_24_month_mean": round(prod(gates), 7),
        }


def audit_job_fixture():
    # Ingest order is independent of the observation month. Canonical evidence uses dated event order.
    events = (
        ("p1", "2035-02", "outside", "P", "direct_automation", "ongoing", "E112"),
        ("p2", "2034-02", "inside", "R", "direct_automation", "ongoing", "E101"),
        ("p3", "2035-06", "outside", "P", "possible", "ongoing", "E116"),
        ("p1", "2034-12", "outside", "P", "direct_automation", "ongoing", "E113"),
        ("p4", "2035-01", "outside", "S", "direct_automation", "fixed_term_end", "E123"),
        ("p5", "2035-01", "outside", "R", "direct_automation", "temporary_suspension", "E124"),
        ("p6", "2036-08", "outside", "R", "direct_automation", "ongoing", "E126"),
        ("p7", "2036-10", "outside", "S", "direct_automation", "ongoing", "E127"),
        ("p2", "2035-04", "outside", "P", "direct_automation", "ongoing", "E128"),
        ("p8", "2034-11", "outside", "nonprincipal", "direct_automation", "ongoing", "E130"),
        ("p8", "2035-11", "outside", "R", "direct_automation", "ongoing", "E131"),
    )
    seen, seen_principal = set(), set()
    for person, date, residency, main, explanation, attachment, evidence in sorted(events, key=lambda x: x[1]):
        in_window = "2033-10" <= date <= "2036-09"
        eligible = in_window and residency == "outside" and explanation == "direct_automation" and attachment == "ongoing"
        qualifies = eligible and person not in seen
        principal = eligible and main != "nonprincipal" and person not in seen_principal
        if qualifies:
            seen.add(person)
        if principal:
            seen_principal.add(person)
        yield {
            "fixture_person": person, "month": date, "residence_at_cutoff": residency, "principal_sector": main,
            "observed_cause": explanation, "attachment": attachment, "evidence": evidence, "adds_unique_loss": qualifies,
            "adds_principal_job_loss_for_breadth": principal,
        }


def route_fixture():
    cases = (
        ("both_pass", 0.048, 5, 6, 24, 0.086, None, None, 0.021, 0.029, 0.022),
        ("gross_resolves_union", 0.045, 5, 7, 23, 0.081, 0.04, 0.12, 0.015, 0.029, 0.022),
        ("raw_recession_only", 0.026, 4, 4, 24, 0.089, None, None, 0.006, 0.016, 0.010),
        ("credible_designs_disagree", 0.043, 4, 7, 24, 0.089, None, None, 0.021, 0.029, 0.016),
        ("missing_month_can_flip", 0.039, 5, 6, 23, 0.0802, 0.045, 0.12, 0.021, 0.033, 0.024),
        ("national_layoff_coverage_missing", None, 5, 6, 24, 0.073, None, None, 0.01, 0.016, 0.014),
    )
    for label, direct, sectors, regions, n, observed, m_lo, m_hi, effect_lo, effect_hi, alternate in cases:
        gross = ("unresolved" if direct is None else
                 "pass" if direct >= 0.04 and sectors >= 5 and regions >= 6 else "fail")
        bound_low = observed if n == 24 else (observed * n + m_lo) / 24
        bound_high = observed if n == 24 else (observed * n + m_hi) / 24
        raw = "pass" if bound_low >= 0.08 else "fail" if bound_high < 0.08 else "unresolved"
        cause = ("pass" if min(effect_lo, alternate) >= 0.02 else
                 "fail" if max(effect_hi, alternate) < 0.02 else "unresolved")
        chronic = "fail" if "fail" in (raw, cause) else "pass" if raw == cause == "pass" else "unresolved"
        union = ("pass" if "pass" in (gross, chronic) else
                 "fail" if gross == chronic == "fail" else "unresolved")
        yield {
            "fixture": label, "gross_loss_share": direct, "qualifying_industries": sectors, "qualifying_divisions": regions,
            "observed_months": n, "u3_mean_lower": round(bound_low, 6), "u3_mean_upper": round(bound_high, 6),
            "leading_attribution_lower": effect_lo, "leading_attribution_upper": effect_hi,
            "alternate_attribution_point": alternate, "gross_route": gross, "raw_u3": raw, "attribution": cause,
            "unemployment_route": chronic, "union": union,
        }


def annual_budgets(paths):
    for name, offer in CONFIG["offers"].items():
        for key, case in CONFIG["service_cases"].items():
            yield from financials(name, offer, key, case, paths[case["macro"]])


def financials(name, offer, case_name, case, path):
    init = offer["initial"] * case["cost"]
    cum_cost = discounted_cost = peak = init
    npv_cash = cum_cash = -init
    previous_wc = previous_served = 0
    for year in range(CONFIG["first_year"], CONFIG["last_year"] + 1):
        idx = year - CONFIG["first_year"]
        gross_flow = round(1_000_000 * path["unique_direct_m"] / 3 * CONFIG["annual_service_demand_ramp"][idx])
        if offer["addressable_units"]:
            # A separately chosen ramp for feeds, independent of worker throughput.
            target = round(min(51, (4 + 3.5 * idx) * case["intake_scale"]))
            if case_name.startswith("depicted_high"):
                target = min(51, 12 + 8 * idx)
        else:
            target = round(gross_flow * offer["reach"] * case["intake_scale"])
        auto = year >= case["automation"]
        cap = offer["capacity_before"]
        if auto:
            cap = min(offer["capacity_limit"], round(offer["first_after_capacity"] * offer["capacity_growth"] ** (year - case["automation"])))
        cap = round(cap * case.get("fiscal_share", 1))
        extra = max(0, target - cap) if case.get("expand") else 0
        served = min(target, cap + extra)
        payable_units = served if not offer["addressable_units"] else max(0, served - previous_served)
        variable = (offer["variable_after"] if auto else offer["variable_before"]) * served * case["cost"]
        benefits = offer["benefit_per_unit"] * served
        given_outcomes = round(served * (offer["delivery_after"] if auto else offer["delivery_after"] * 0.8))
        fixed = offer["fixed"] * (1 + offer["fixed_growth"]) ** idx * case["cost"]
        growth_capex = (payable_units * offer["admin_per_new_permanent_unit"] + extra * offer["extra_slot_capex"]) * case["cost"]
        outlay = variable + benefits + fixed + growth_capex
        cum_cost += outlay
        discounted_cost += outlay / (1 + CONFIG["discount_rate"]) ** (idx + 1)
        revenue = offer["fee_per_active"] * served + offer["outcome_fee"] * given_outcomes
        wc = revenue * 0.10
        cash = revenue - outlay - (wc - previous_wc)
        cum_cash += cash
        npv_cash += cash / (1 + CONFIG["discount_rate"]) ** (idx + 1)
        peak = max(peak, -cum_cash)
        appropriation = outlay * (1 + CONFIG["appropriation_reserve"]) if offer["public"] else 0
        yield {
            "offer": name, "case": case_name, "year": year, "unit": offer["service_unit"],
            "economy_wide_new_distinct_losses_flow_proxy": gross_flow, "planned_units": target, "served_units": served,
            "unfilled_units": target - served, "contracted_extra_slots": extra, "tested_automation_gate_assumed": auto,
            "estimated_verified_placement_or_incremental_outcome": given_outcomes,
            "initial_program_outlay_excluded_from_annual": round(init), "variable_support": round(variable),
            "benefit_payments": round(benefits), "fixed_admin": round(fixed), "growth_investment": round(growth_capex),
            "total_outlay": round(outlay), "cumulative_cost": round(cum_cost),
            "discounted_cost": round(discounted_cost), "public_appropriation": round(appropriation),
            "public_federal_share": round(appropriation * CONFIG["public_federal_share"]),
            "private_annual_revenue": round(revenue), "private_working_cash": round(wc) if not offer["public"] else 0,
            "private_npv": round(npv_cash) if not offer["public"] else 0,
            "private_peak_deficit": round(peak) if not offer["public"] else 0,
        }
        previous_served, previous_wc = served, wc


def funding_effects(budgets):
    for row in budgets:
        if (row["year"] != 2036 or row["case"] not in ("central", "depicted_high_funded")
                or row["offer"] not in ("work_sharing", "reemployment_and_bridge")):
            continue
        for fraction in (0, 0.05, 0.15, 0.25, 0.40):
            additional = round(fraction * row["served_units"])
            yield {
                "offer": row["offer"], "case": row["case"], "served_people": row["served_units"],
                "assumed_incremental_effect_fraction": fraction, "additional_effective_outcomes": additional,
                "gross_fiscal_cost_per_incremental_outcome": round(row["total_outlay"] / additional) if additional else None,
            }


def main():
    paths = {**CONFIG["response_paths"], "depicted": solve_depicted()}
    budgets = list(annual_budgets(paths))
    for name, rows in (
        ("monthly_labor", month_rows(paths)), ("labor_summary", macro_rows(paths)), ("extreme_scale", extreme()),
        ("extreme_conditional_risk", probability_fixture()), ("synthetic_worker_events", audit_job_fixture()),
        ("synthetic_route_decisions", route_fixture()), ("annual_budget", budgets), ("effect_cost_sensitivity", funding_effects(budgets)),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(rows))


if __name__ == "__main__":
    main()
