"""Replay GDP level vs growth, scoped observation decisions, and ten-year funding."""

import json
from math import exp, log1p
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())
WORLD = CONFIG["world_2025"]
US = CONFIG["us_2025"]
HIC = CONFIG["high_income_2025_including_us"]
WEIGHTS = {"us": US / WORLD, "other_high_income": (HIC - US) / WORLD, "remaining_world": (WORLD - HIC) / WORLD}
BASE = (CONFIG["baseline_world_2019"] / CONFIG["baseline_world_2009"]) ** 0.1 - 1


def model_regions(label, scenario, potential_scale):
    for region_name, region in CONFIG["region_inputs"].items():
        level = WEIGHTS[region_name] * 100
        end_productivity = None
        for index, ramp in enumerate(scenario["ramp"]):
            adoption = [(start + (end - start) * ramp) * region["deployment_factor"]
                        for start, end in zip(scenario["start"], scenario["end"], strict=True)]
            sector_contributions = [
                weight * eligible * ready * demand * delivered * potential * potential_scale
                for weight, eligible, ready, demand, delivered, potential in zip(
                    region["weights"], region["eligible"], region["qualify"], region["effective_demand"],
                    adoption, CONFIG["process_output_potential"], strict=True)
            ]
            productivity = 1 + sum(sector_contributions)
            diffusion_log_growth = log1p((productivity - end_productivity) / end_productivity) if end_productivity else 0
            if index:
                baseline = log1p(region["baseline"] + scenario["base_shift"])
                level *= exp(baseline + scenario["added_capital_log"] + scenario["labor_log"] + diffusion_log_growth)
            end_productivity = productivity
            yield {
                "case": label, "region": region_name, "year": 2032 + index,
                "regional_volume": level, "eligible_output_weighted_deployed_share": sum(
                    s * e * d for s, e, d in zip(region["weights"], region["eligible"], adoption, strict=True)),
                "conditional_diffusion_log_growth": diffusion_log_growth,
                "added_capital_log_growth": scenario["added_capital_log"] if index else 0,
                "labor_log_growth_change": scenario["labor_log"] if index else 0,
                "digital_adoption_eligible": adoption[0], "physical_adoption_eligible": adoption[1],
                "local_adoption_eligible": adoption[2], "net_level_potential_scale": potential_scale,
            }


def summarize_growth(rows):
    levels = {year: sum(r["regional_volume"] for r in rows if r["year"] == year) for year in range(2032, 2037)}
    return (levels[2036] / levels[2032]) ** 0.25 - 1, levels


def solve(scenario, goal):
    low, high = 0, 8
    assert summarize_growth(list(model_regions("proof", scenario, high)))[0] >= goal
    for _ in range(52):
        mid = (low + high) / 2
        actual = summarize_growth(list(model_regions("proof", scenario, mid)))[0]
        if actual >= goal:
            high = mid
        else:
            low = mid
    return high


def macro_paths():
    for label, scenario in CONFIG["macro"].items():
        scale = solve(scenario, CONFIG["depicted_world_growth"]) if label == "depicted_high" else 1
        yield label, scenario, scale, list(model_regions(label, scenario, scale))


def macro_summary(paths):
    for label, scenario, scale, rows in paths:
        growth, levels = summarize_growth(rows)
        yield {
            "case": label, "baseline_growth": round(BASE, 9), "world_cagr_2033_to_2036": round(growth, 9),
            "increment_pp": round(100 * (growth - BASE), 6), "world_volume_2032": round(levels[2032], 6),
            "world_volume_2036": round(levels[2036], 6), "passes_frozen_1_5_pp": growth - BASE >= 0.015,
            "scale_on_conditional_process_potential": round(scale, 8),
        }


def geographic_backsolve():
    hurdle = BASE + 0.015
    for ex_us in (0.025, 0.032, 0.042):
        for initial_us_weight in (WEIGHTS["us"], 0.20):
            required_four_year_volume = ((1 + hurdle) ** 4 - (1 - initial_us_weight) * (1 + ex_us) ** 4) / initial_us_weight
            required_us = required_four_year_volume ** 0.25 - 1
            fixed_us = 0.06
            achieved = (initial_us_weight * (1 + fixed_us) ** 4 + (1 - initial_us_weight) * (1 + ex_us) ** 4) ** 0.25 - 1
            yield {
                "ex_us_cagr": ex_us, "initial_us_ppp_weight": round(initial_us_weight, 8),
                "world_hurdle": round(hurdle, 9), "required_us_cagr": round(required_us, 8),
                "world_growth_with_us_6_pct": round(achieved, 8),
            }


def constraint_sensitivity(scenario, scale):
    for physical_factor in (0.45, 0.70, 1):
        for labor_change in (0, -0.003, -0.01):
            for rollout_delay in (0, 1):
                revised = {**scenario, "end": list(scenario["end"]),
                           "labor_log": scenario["labor_log"] + labor_change}
                revised["end"][1] *= physical_factor
                if rollout_delay:
                    revised["ramp"] = [0, *scenario["ramp"][:-1]]
                growth = summarize_growth(list(model_regions("sensitivity", revised, scale)))[0]
                yield {
                    "final_physical_deployment_target_factor": physical_factor,
                    "additional_annual_labor_log_change": labor_change,
                    "rollout_delay_years": rollout_delay,
                    "world_growth": round(growth, 9), "passes": growth - BASE >= 0.015,
                }


def release_fixture():
    for label, wdi, imf, explain in (
        ("both_clear", 0.017, 0.018, False), ("threshold_conflict", 0.016, 0.010, False),
        ("documented_coverage_difference", 0.016, 0.009, True), ("wdi_incomplete", None, 0.016, False),
        ("both_unavailable", None, None, False), ("both_miss", 0.013, 0.014, False),
    ):
        chosen = wdi if wdi is not None else imf
        conflict = wdi is not None and imf is not None and abs(wdi - imf) >= 0.005 and (wdi >= 0.015) != (imf >= 0.015)
        disposition = ("unresolved" if chosen is None or (conflict and not explain)
                       else "pass" if chosen >= 0.015 else "fail")
        yield {
            "fixture": label, "wdi_growth_increase": wdi, "imf_growth_increase": imf,
            "documented_reconciliation": explain,
            "selected_source": "WDI" if wdi is not None else "IMF" if imf is not None else "",
            "disposition": disposition,
        }


def timing_sensitivity():
    for early in (0.025, 0.032, 0.042):
        for n in (1, 2, 3):
            goal = 1 + BASE + 0.015
            remaining = (goal ** 4 / (1 + early) ** n) ** (1 / (4 - n)) - 1
            yield {"early_years": n, "early_growth": early, "remaining_years": 4 - n,
                   "required_remaining_world_cagr": round(remaining, 9)}


def funding_rows():
    for name, offer in CONFIG["offers"].items():
        for label, case in CONFIG["service_cases"].items():
            yield from funding(name, offer, label, case)


def funding(name, offer, label, case):
    public = offer["public"]
    init = offer["start_cash"] * case["cost"]
    cum = npv = -init
    cum_cost = pv_cost = peak = init
    us = foreign = wc_then = 0
    for index in range(CONFIG["years"]):
        year = CONFIG["first_operating_year"] + index
        high = label.startswith("depicted_high")
        target_2036 = offer["high_active_2036"] if high else offer["central_active_2036"]
        target = round(target_2036 * case["uptake"] * CONFIG["offer_ramp"][index])
        need_us = min(target, offer["us_sam"]) if not public else min(target, 1)
        need_foreign = min(round(need_us * offer["foreign_per_us"]), offer["foreign_sam"])
        if public:
            need_foreign = min(max(0, target - need_us), offer["foreign_sam"])
        stay_us, stay_foreign = (round(n * (1 - case["churn"])) for n in (us, foreign))
        new_us, new_foreign = max(0, need_us - stay_us), max(0, need_foreign - stay_foreign)
        auto = year >= case["automation"]
        standard = offer["before_cap"]
        if auto:
            standard = min(offer["maximum_annual_capacity"], round(
                offer["after_first_cap"] * offer["after_growth"] ** (year - case["automation"])))
        extra = max(0, new_us + new_foreign - standard) if case.get("fund") else 0
        booked_us = min(new_us, standard + extra)
        booked_foreign = min(new_foreign, standard + extra - booked_us)
        end_us, end_foreign = stay_us + booked_us, stay_foreign + booked_foreign
        avg_us, avg_foreign = (us + end_us) / 2, (foreign + end_foreign) / 2
        retained_variable = offer["annual_unit_after"] if auto else offer["annual_unit"]
        variable = case["cost"] * ((avg_us + avg_foreign) * retained_variable + (booked_us + booked_foreign) * offer["onboard"])
        fixed = case["cost"] * offer["yearly_fixed"] * (1 + offer["growth"]) ** index
        capex = case["cost"] * ((booked_us + booked_foreign) * offer["setup_capex"] + extra * offer["extra_cost"])
        cost = variable + fixed + capex
        revenue = case["price"] * ((avg_us + 0.85 * avg_foreign) * offer["annual_price"]
                                   + (booked_us + 0.85 * booked_foreign) * offer["setup_price"])
        wc = CONFIG["working_capital"] * revenue
        cash = revenue - cost - (wc - wc_then)
        cum += cash
        peak = max(peak, -cum)
        cum_cost += cost
        discount = (1 + CONFIG["discount_rate"]) ** (index + 1)
        npv += cash / discount
        pv_cost += cost / discount
        yield {
            "offer": name, "case": label, "year": year, "unit": offer["unit"],
            "us_target": need_us, "foreign_target": need_foreign, "us_active_end": end_us, "foreign_active_end": end_foreign,
            "us_new": booked_us, "foreign_new": booked_foreign, "added_service_slots": extra,
            "unfilled_us": new_us - booked_us, "unfilled_foreign": new_foreign - booked_foreign,
            "physical_automation_assumed": auto, "variable_cost": round(variable), "fixed_cost": round(fixed),
            "growth_capex": round(capex), "cost": round(cost), "public_budget_with_reserve": round(cost * (1 + CONFIG["public_reserve"])) if public else 0,
            "revenue": round(revenue), "cumulative_cost": round(cum_cost), "present_cost": round(pv_cost),
            "private_cash_flow": round(cash) if not public else 0, "private_npv": round(npv) if not public else 0,
            "private_peak_deficit": round(peak) if not public else 0,
        }
        us, foreign, wc_then = end_us, end_foreign, wc


def main():
    paths = list(macro_paths())
    high = next((scenario, scale) for label, scenario, scale, _ in paths if label == "depicted_high")
    for name, rows in (
        ("constraint_sensitivity", constraint_sensitivity(*high)),
        ("macro_regional", [{k: round(v, 9) if isinstance(v, float) else v for k, v in r.items()}
                            for _, _, _, traces in paths for r in traces]),
        ("macro_summary", macro_summary(paths)), ("geography_sensitivity", geographic_backsolve()),
        ("timing_sensitivity", timing_sensitivity()), ("synthetic_vintage_resolution", release_fixture()),
        ("annual_funding", funding_rows()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(rows))


if __name__ == "__main__":
    main()
