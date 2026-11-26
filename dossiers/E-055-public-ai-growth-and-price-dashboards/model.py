"""Replay vintage-locked scorecards, adult use and ten-year dashboard financing."""

import calendar
import json
from datetime import date, datetime
from math import sqrt
from pathlib import Path
from statistics import NormalDist, mean
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())
ADULTS = CONFIG["us_adults_2036_census_main_2023"]


def quarter_cutoff(year, end_month):
    day = calendar.monthrange(year, end_month)[1]
    while date(year, end_month, day).weekday() >= 5:
        day -= 1
    # Fixture has no period-end closures. Use an archived official calendar for a real lock.
    return datetime(year, end_month, day, 17, 0)


def growth_issues():
    for i in range(12):
        year, end_month = 2034 + i // 4, (i % 4 + 1) * 3
        cutoff = quarter_cutoff(year, end_month)
        official = 1.2 + (i % 5) * 0.55
        fitted_error = (0.46, -0.72, 0.85, -0.29, 0.60, -0.92)[i % 6]
        model_values = (
            ("fitted", official + fitted_error),
            ("ablation", official + fitted_error * 1.48),
            ("conventional", official - fitted_error * 1.18),
        )
        for model, prediction in model_values:
            for label, issued, forecast in (
                ("before_lock", cutoff.replace(hour=16), prediction),
                ("after_lock", cutoff.replace(hour=18), official),
            ):
                yield {
                    "quarter": f"{year}Q{end_month // 3}", "model": model, "issue_stage": label,
                    "issued_et": issued.isoformat(), "lock_et": cutoff.isoformat(),
                    "prediction_pp": round(forecast, 5), "pi80_lower": round(forecast - 0.80, 5),
                    "pi80_upper": round(forecast + 0.80, 5),
                    "official_advance_pp": round(official, 5),
                    "official_by_june_2038_pp": round(official + (-1 if i % 2 else 1) * (0.16 + 0.16 * (i % 4)), 5),
                }


def sign(value):
    return (value > 0) - (value < 0)


def nominal_cpi_fixture():
    # Synthetic CPI and candidate indices. Separate twelve-month warmup supplies every YoY reference.
    for j, name in enumerate(CONFIG["price_categories"]):
        observed = price = ablated = conventional = 100.0
        obs_trace, fit_trace, no_trace, standard_trace = [], [], [], []
        for m in range(48):
            step = 0.19 + 0.035 * j + (0.30 if (m + 2 * j) % 7 < 4 else -0.52)
            fitted_noise = ((m * 7 + j * 3) % 11 - 5) * 0.038
            observed *= 1 + step / 100
            price *= 1 + (step + fitted_noise + 0.007) / 100
            ablated *= 1 + (step + 2.9 * fitted_noise + 0.051) / 100
            conventional *= 1 + (step - 1.4 * fitted_noise + 0.031) / 100
            for numbers, level in ((obs_trace, observed), (fit_trace, price),
                                   (no_trace, ablated), (standard_trace, conventional)):
                numbers.append(level)
            if m >= 12:
                def change(a, lag):
                    return round(100 * (a[m] / a[m-lag] - 1), 6)
                issue_index = m + 2
                yield {
                    "month": f"{2033 + m // 12}-{m % 12 + 1:02d}", "category": name,
                    "issued_fixture_date": f"{2033 + issue_index // 12}-{issue_index % 12 + 1:02d}-16",
                    "official_yoy_pp": change(obs_trace, 12), "fitted_yoy_pp": change(fit_trace, 12),
                    "ablation_yoy_pp": change(no_trace, 12), "conventional_yoy_pp": change(standard_trace, 12),
                    "official_monthly_change_pp": change(obs_trace, 1), "fitted_monthly_change_pp": change(fit_trace, 1),
                    "ablation_monthly_change_pp": change(no_trace, 1), "conventional_monthly_change_pp": change(standard_trace, 1),
                }


def model_scores(issues, prices):
    categories = CONFIG["price_categories"]
    weights = {name: d["relative_importance_2025_fixture"] for name, d in categories.items()}
    total = sum(weights.values())
    dates = sorted({p["month"] for p in prices})
    print_gdp = {}
    for model in ("fitted", "ablation", "conventional"):
        quarters = sorted({p["quarter"] for p in issues})
        locked = [max((r for r in issues if r["quarter"] == q and r["model"] == model
                       and r["issued_et"] <= r["lock_et"]), key=lambda r: r["issued_et"]) for q in quarters]
        adj = mean(abs(r["prediction_pp"] - r["official_advance_pp"]) for r in locked)
        revised = mean(abs(r["prediction_pp"] - r["official_by_june_2038_pp"]) for r in locked)
        covered = mean(r["pi80_lower"] <= r["official_advance_pp"] <= r["pi80_upper"] for r in locked)
        composite = mean(abs(sum((r[f"{model}_yoy_pp"] - r["official_yoy_pp"]) * weights[r["category"]]
                                 for r in prices if r["month"] == month) / total) for month in dates)
        direction = {}
        yoy_direction = {}
        for name in categories:
            group = [r for r in prices if r["category"] == name]
            direction[name] = sum(sign(r[f"{model}_monthly_change_pp"]) == sign(r["official_monthly_change_pp"])
                                  for r in group)
            yoy_direction[name] = sum(sign(r[f"{model}_yoy_pp"]) == sign(r["official_yoy_pp"])
                                      for r in group)
        print_gdp[model] = (adj, revised, covered, composite, direction, yoy_direction, len(locked))
    baseline = print_gdp["conventional"][0]
    for model, (adj, revised, covered, composite, direction, yoy_direction, locked_n) in print_gdp.items():
        yield {
            "model": model, "locked_quarters": locked_n, "gdp_advance_mae_pp": round(adj, 6),
            "gdp_later_vintage_mae_pp": round(revised, 6), "advance_80pct_interval_inclusion": round(covered, 6),
            "price_original_months": len(dates), "fixed_weight_yoy_mae_pp": round(composite, 6),
            **{f"direction_correct_{name}": v for name, v in direction.items()},
            **{f"yoy_direction_correct_{name}": v for name, v in yoy_direction.items()},
            "gdp_fixture_point_gate": adj <= 1 and adj <= baseline + 0.2,
            "price_fixture_point_gate": composite <= 1 and min(direction.values()) >= 29,
        }


def audiences():
    for name, cases in CONFIG["audience"].items():
        for case, values in cases.items():
            reachable, repeat, comprehension, weekly = values
            if case == "high":
                monthly = repeat
                repeat = monthly / (reachable * comprehension)
            else:
                monthly = reachable * repeat * comprehension
                weekly = monthly * weekly
            yield {
                "delivery": name, "case": case, "us_adults_2036_planning": ADULTS,
                "distinct_reach_share": reachable, "dual_repeat_among_reached": round(repeat, 8),
                "understands_among_repeating": comprehension, "all_adult_monthly_qualifying_share": round(monthly, 8),
                "all_adult_weekly_qualifying_share": round(weekly, 8), "monthly_qualified_adults": round(ADULTS * monthly),
                "weekly_qualified_adults": round(ADULTS * weekly),
            }


def wilson_lower(share, n):
    z = NormalDist().inv_cdf(0.95)
    return ((share + z**2/(2*n) - z*sqrt(share*(1-share)/n + z**2/(4*n*n)))
            / (1+z**2/n))


def readers():
    for point in (0.24, 0.25, 0.27, 0.28, 0.30, 0.45, 0.60):
        for sample in (800, 1600, 3200):
            for effect in (1, 1.8, 2.5):
                lower = wilson_lower(point, sample / effect)
                yield {
                    "all_adult_weighted_point_fraction": point, "raw_sample": sample, "assumed_design_effect": effect,
                    "approx_effective_n": round(sample/effect, 2), "one_sided_wilson_lower": round(lower, 6),
                    "planning_25pct_bound_gate": lower >= 0.25,
                }


def comprehension_fixture():
    for name, counts, answers, meaningful in (
        ("repeat_and_understood", (2, 2, 2), (1, 1, 1, 1, 0), True),
        ("missed_quarterly_metric_one_month", (2, 1, 2), (1, 1, 1, 1, 1), True),
        ("wrong_price_interpretation", (2, 2, 2), (0, 1, 1, 1, 1), True),
        ("wrong_revision_interpretation", (2, 2, 2), (1, 0, 1, 1, 1), True),
        ("just_saw_widget", (2, 2, 2), (1, 1, 1, 1, 1), False),
        ("nonuser", (0, 0, 0), (1, 1, 1, 1, 1), False),
    ):
        yield {
            "fixture": name, "block1_distinct_indicators": counts[0], "block2_distinct_indicators": counts[1],
            "block3_distinct_indicators": counts[2], "correct_price_change": answers[0],
            "correct_estimate_vs_revision": answers[1], "overall_correct_answers": sum(answers),
            "direct_meaningful_use": meaningful,
            "qualifies": min(counts) == 2 and min(answers[:2]) == 1 and sum(answers) >= 4 and meaningful,
        }


def cash_basket_fixture():
    for item, quantity, baseline, actual, change in (
        ("matched_food_pack", 4, 10, 10.50, "same_product"),
        ("unavailable_original_appliance", 1, 90, 99, "documented_replacement"),
        ("optional_bundle_unavailable", 2, 12, None, "unpriced_gap"),
    ):
        yield {
            "item": item, "fixed_baseline_quantity": quantity, "baseline_unit_cash": baseline, "observed_current_unit_cash": actual,
            "substitution_or_gap": change,
            "historical_basket_component": round(quantity * baseline, 2),
            "comparable_current_cash_component": round(quantity * actual, 2) if actual is not None else None,
        }


def funding(audience):
    index = {(r["delivery"], r["case"]): r for r in audience}
    for name, offer in CONFIG["public"].items():
        for case_name, case in CONFIG["cases"].items():
            kind = "high" if case_name.startswith("depicted_high") else "base" if case_name in ("base", "downside") else "central"
            target_2036 = index[(name, kind)]["monthly_qualified_adults"]
            cumulative = present = offer["init"] * case["cost"]
            for i in range(CONFIG["years"]):
                year = CONFIG["start_year"] + i
                auto = year >= case["automation"]
                target = min(ADULTS, round(target_2036 * CONFIG["ramp"][i] * case["load"]))
                standard = offer["before_cap"]
                if auto:
                    standard = min(offer["auto_max_cap"], round(offer["auto_first_cap"] * offer["auto_growth"] ** (year-case["automation"])))
                fresh_cap = max(0, target - standard) if case.get("fund") else 0
                supported = min(target, standard + fresh_cap)
                operating = case["cost"] * (offer["fixed"] * (1+offer["fixed_growth"]) ** i
                                             + supported * (offer["variable_after"] if auto else offer["variable_before"]))
                capex = case["cost"] * (fresh_cap * offer["cost_added_slot"] + supported * offer["ongoing_capex_per_supported"])
                outlay = operating + capex
                cumulative += outlay
                present += outlay / (1 + CONFIG["real_discount"]) ** (i+1)
                yield {
                    "offer": name, "case": case_name, "year": year, "us_adult_target": target,
                    "modeled_supported_correct_users": supported, "added_annual_distribution_capacity": fresh_cap,
                    "unfilled": target - supported, "physical_automation_assumed": auto,
                    "operating_cost": round(operating), "growth_capex": round(capex), "outlay": round(outlay),
                    "appropriation_with_reserve": round(outlay * (1 + CONFIG["public_reserve"])),
                    "tenure_cumulative_cost": round(cumulative), "tenure_present_cost": round(present),
                }


def private_api():
    offer = CONFIG["private_api"]
    for case_name, case in CONFIG["cases"].items():
        us = foreign = wc_now = 0
        cumulative = npv = -offer["init"] * case["cost"]
        peak = -cumulative
        for i in range(CONFIG["years"]):
            year = CONFIG["start_year"] + i
            auto = year >= case["automation"]
            high = case_name.startswith("depicted_high")
            anchor = offer["high_us_2036" if high else "central_us_2036"]
            load = 0.62 if case_name == "base" else case["load"]
            target = min(offer["us_sam"], round(anchor * CONFIG["ramp"][i] * load))
            foreign_target = min(offer["abroad_sam"], round(target * offer["foreign_fraction"])) if year >= 2033 else 0
            retained_us, retained_foreign = (round(n * (1 - case["churn"])) for n in (us, foreign))
            demand, demand_foreign = max(0, target-retained_us), max(0, foreign_target-retained_foreign)
            slots = offer["before_new_cap"]
            if auto:
                slots = min(offer["auto_max_new_cap"], round(offer["auto_first_new_cap"] * offer["auto_growth"] ** (year-case["automation"])))
            extra = max(0, demand+demand_foreign-slots) if case.get("fund") else 0
            new_us = min(demand, slots+extra)
            new_foreign = min(demand_foreign, slots+extra-new_us)
            end_us, end_foreign = retained_us+new_us, retained_foreign+new_foreign
            avg_us, avg_foreign = (us+end_us)/2, (foreign+end_foreign)/2
            revenue = case["price"] * ((avg_us+0.84*avg_foreign)*offer["annual_price"]
                                       + (new_us+0.84*new_foreign)*offer["onboard_price"])
            variable = case["cost"] * ((avg_us+avg_foreign)*(offer["support_after"] if auto else offer["support_before"])
                                        + (new_us+new_foreign)*offer["onboard_cost"])
            fixed = case["cost"] * offer["fixed"] * (1+offer["fixed_growth"]) ** i
            capex = case["cost"] * ((new_us+new_foreign)*offer["capital_per_activation"] + extra*offer["cost_added_slot"])
            working = 0.10 * revenue
            cash = revenue - variable - fixed - capex - (working-wc_now)
            cumulative += cash
            peak = max(peak, -cumulative)
            npv += cash / (1 + CONFIG["real_discount"]) ** (i+1)
            yield {
                "case": case_name, "year": year, "us_target": target, "foreign_target": foreign_target,
                "us_active": end_us, "foreign_active": end_foreign, "us_new": new_us, "foreign_new": new_foreign,
                "added_capacity_slots": extra, "revenue": round(revenue), "variable": round(variable),
                "fixed": round(fixed), "growth_capex": round(capex), "working_capital": round(working),
                "cash_flow": round(cash), "npv": round(npv), "peak_cash_deficit": round(peak),
            }
            us, foreign, wc_now = end_us, end_foreign, working


def main():
    growth = list(growth_issues())
    prices = list(nominal_cpi_fixture())
    audience = list(audiences())
    for name, rows in (
        ("synthetic_gdp_issues", growth), ("synthetic_price_paths", prices), ("synthetic_model_scores", model_scores(growth, prices)),
        ("adoption_funnel", audience), ("confidence_sensitivity", readers()), ("synthetic_use_checks", comprehension_fixture()),
        ("synthetic_cash_basket", cash_basket_fixture()),
        ("public_cash", funding(audience)), ("private_cash", private_api()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(rows))


if __name__ == "__main__":
    main()
