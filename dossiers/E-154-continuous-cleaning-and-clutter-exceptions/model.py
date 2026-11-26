"""Replay E-154 service gates, repeat-cleaning effect and commercial cash."""

import csv
import json
from math import ceil, comb, log, prod
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

CONFIG = json.loads((ROOT / "assumptions.json").read_text())


def binomial_tail(n, k, probability):
    return sum(
        comb(n, i) * probability ** i * (1 - probability) ** (n - i)
        for i in range(k, n + 1)
    )


def expected_service():
    for case, families in CONFIG["conditional_rates"].items():
        for family, rates in zip(CONFIG["task_families"], families, strict=True):
            yield {
                "case": case, "family": family, **dict(zip(CONFIG["stage_labels"], rates)),
                "accepted_probability": round(prod(rates), 6),
            }


def statistics():
    for pairs in (60, 100, 150, 240):
        wins = next(k for k in range(ceil(0.60 * pairs), pairs + 1) if binomial_tail(pairs, k, 0.5) < 0.05)
        for true_preference in (0.55, 0.60, 0.65, 0.70):
            yield {
                "independent_choices": pairs, "required_choices_for_robot": wins,
                "p_under_half": round(binomial_tail(pairs, wins, 0.5), 8),
                "true_robot_preference": true_preference,
                "chance_of_passing_paired_gate_only": round(binomial_tail(pairs, wins, true_preference), 6),
            }


def protection():
    for failure in (0.0001, 0.001, 0.01, 0.05):
        for encounters in (30, 100, 300, 1000):
            yield {
                "encounters": encounters, "event_error_risk": failure,
                "at_least_one_if_independent": round(1 - (1 - failure) ** encounters, 6),
                "upper_error_bound_if_zero": round(1 - 0.05 ** (1 / encounters), 6),
                "zeros_required_to_bound_event_risk": ceil(log(0.05) / log(1 - failure)),
            }


def burden_rows():
    # Stylized periodic arithmetic. Control-equivalent human clears remain fixed.
    # Mean accumulation is proportional to time between effective clears.
    for case, frequencies in CONFIG["passes_by_case"].items():
        for surface, params in CONFIG["burden"].items():
            control = params["control_events_week"]
            passes, acceptance = frequencies[surface]
            added_effective = passes * acceptance
            residual_in_eligible = control / (control + added_effective)
            coverage = params["accessible_fraction"]
            reduction = coverage * (1 - residual_in_eligible)
            yield {
                "case": case, "surface": surface, "baseline_periodic_clears_week": control,
                "assumed_robot_passes_week": passes, "fraction_of_passes_effective": acceptance,
                "eligible_fraction_of_original_burden": coverage,
                "systemwide_reduction_fraction": round(reduction, 6),
            }


def site_fixture():
    rng = Random(154)
    plans = {
        "dwelling": [12, 11, 10, 11, 10],
        "shared": [12, 11, 7, 11, 11],
    }
    for site, accepts in plans.items():
        for task, accepted in zip(CONFIG["task_families"], accepts, strict=True):
            order = list(range(12))
            rng.shuffle(order)
            for attempt, rank in enumerate(order):
                result = "accepted" if rank < accepted else ("blocked", "missed", "late", "rescue")[rank % 4]
                yield {
                    "site": site, "family": task, "scheduled": attempt + 1,
                    "block_30_days": attempt // 4 + 1, "result_original": result,
                    "later_recovery": result in ("late", "rescue"), "accepted": result == "accepted",
                }


def site_results(trials):
    for site in ("dwelling", "shared"):
        rows = [row for row in trials if row["site"] == site]
        groups = {family: [r for r in rows if r["family"] == family] for family in CONFIG["task_families"]}
        by_family = {name: sum(row["accepted"] for row in group) for name, group in groups.items()}
        accepted = sum(by_family.values())
        yield {
            "site": site, "original_tasks": len(rows), "accepted_on_time": accepted,
            **{name + "_accepted": acceptance for name, acceptance in by_family.items()},
            "repeat_all_blocks": all(any(r["accepted"] and r["block_30_days"] == i for r in rows) for i in (1, 2, 3)),
            "task_count_gates": accepted >= 51 and all(n >= 8 for n in by_family.values()),
        }


def protection_fixture():
    for site, misses in (
        ("dwelling", {14: "nonharmful_touch"}),
        ("shared", {9: "harmful_displacement"}),
    ):
        for n in range(1, 31):
            event = misses.get(n, "left_undisturbed")
            yield {
                "site": site, "scheduled_encounter": n,
                "protected_subject": ("fort", "active_project", "personal_belonging")[(n - 1) % 3],
                "protected_outcome": event, "adjacent_unprotected_done": n % 7 != 0,
            }


def protection_results(events):
    for site in sorted({row["site"] for row in events}):
        rows = [row for row in events if row["site"] == site]
        untouched = sum(row["protected_outcome"] == "left_undisturbed" for row in rows)
        harmful = sum(row["protected_outcome"] == "harmful_displacement" for row in rows)
        yield {
            "site": site, "scheduled_encounters": len(rows), "correctly_untouched": untouched,
            "harmful_displacements": harmful,
            "adjacent_jobs_done": sum(row["adjacent_unprotected_done"] for row in rows),
            "protection_point_gate": len(rows) >= 30 and untouched / len(rows) >= 0.95 and harmful == 0,
        }


def comparison_fixture():
    rng = Random(154_060)
    for case, n_wins, debris_ratio, misplaced_ratio, effort_ratios in (
        ("appearance_only", 39, 0.68, 0.78, (1.04, 1.12)),
        ("matched_improvement", 40, 0.70, 0.73, (1.03, 1.02)),
    ):
        winners = ["robot"] * n_wins + ["tie"] * 4 + ["control"] * (60 - n_wins - 4)
        rng.shuffle(winners)
        for pair, winner in enumerate(winners, 1):
            debris = rng.randrange(12, 57)
            items = rng.randrange(6, 23)
            unpaid = rng.randrange(42, 120)
            paid = rng.randrange(30, 75)
            yield {
                "case": case, "independent_pair": pair, "blinded_choice": winner,
                "control_debris_normalized": debris, "robot_debris_normalized": round(debris * debris_ratio, 2),
                "control_misplaced_normalized": items, "robot_misplaced_normalized": round(items * misplaced_ratio, 2),
                "control_unpaid_min": unpaid, "robot_unpaid_min": round(unpaid * effort_ratios[0], 2),
                "control_paid_min": paid, "robot_paid_min": round(paid * effort_ratios[1], 2),
            }


def comparison_results(trials):
    for case in sorted({row["case"] for row in trials}):
        rows = [row for row in trials if row["case"] == case]
        n = len(rows)
        wins = sum(row["blinded_choice"] == "robot" for row in rows)
        p_value = binomial_tail(n, wins, 0.5)
        metrics = {}
        for field in ("debris_normalized", "misplaced_normalized", "unpaid_min", "paid_min"):
            a, b = (sum(row[arm + "_" + field] for row in rows) for arm in ("control", "robot"))
            metrics[field] = b / a - 1
        yield {
            "case": case, "pair_n": n, "wins": wins, "fraction_robot_win": wins / n,
            "one_sided_p": round(p_value, 8),
            **{name + "_relative_change": round(metric, 6) for name, metric in metrics.items()},
            "visible_pass": wins / n >= 0.60 and p_value < 0.05,
            "debris_pass": metrics["debris_normalized"] <= -0.25,
            "misplaced_pass": metrics["misplaced_normalized"] <= -0.25,
            "effort_pass": all(abs(metrics[name]) <= 0.10 for name in ("unpaid_min", "paid_min")),
        }


def individual_fixture():
    for case, sensitivity_wins, specificity_wins in (
        ("overlap", 44, 39), ("strong_separation", 46, 45),
    ):
        per_class = 60
        sensitivity, specificity = (k / per_class for k in (sensitivity_wins, specificity_wins))
        sensitivity_p, specificity_p = (
            binomial_tail(per_class, k, 0.50) for k in (sensitivity_wins, specificity_wins)
        )
        balanced = (sensitivity + specificity) / 2
        yield {
            "fixture": case, "robot_homes": per_class, "robot_free_homes": per_class,
            "robot_home_correct": sensitivity_wins, "robot_free_correct": specificity_wins,
            "sensitivity": round(sensitivity, 6), "specificity": round(specificity, 6),
            "balanced_accuracy": round(balanced, 6), "sensitivity_p": round(sensitivity_p, 8),
            "specificity_p": round(specificity_p, 8),
            "recognition_pass": balanced >= 0.70 and min(sensitivity, specificity) >= 0.65
            and max(sensitivity_p, specificity_p) < 0.05,
        }


def upstream():
    with (ROOT / CONFIG["file_e133"]).open(newline="") as stream:
        return {int(r["calendar_year"]): int(r["us_active_households"])
                for r in csv.DictReader(stream) if r["prices"] == "reference"}


def national_market(case_name, offer, year, index, high_homes):
    if case_name.startswith("depicted_high"):
        if offer["unit"] == "site":
            channel, final = 625000, offer["depicted_sites"]
        else:
            channel = high_homes[year]
            final = channel * offer["depicted_attach"]
        return channel, round(final * CONFIG["high_activation_ramp"][index])
    anchor = "base" if case_name in ("base", "downside") else "central"
    sites = round(offer[anchor + "_channel"] * CONFIG["channel_ramp"][index])
    stress = 0.66 if case_name == "downside" else 1
    return sites, round(sites * offer[anchor + "_attach"] * stress)


def operating_rows(high_homes):
    for name, offer in CONFIG["offers"].items():
        for case_name, case in CONFIG["cases"].items():
            us, foreign, last_wc, prior_target = 0, 0, 0, 0
            npv = cash_total = -offer["initial_capex"] * case["cost"]
            peak = -cash_total
            for idx in range(CONFIG["years"]):
                year = CONFIG["first_year"] + idx
                channel, national = national_market(case_name, offer, year, idx, high_homes)
                target_us = round(offer["seller_share"] * national)
                target_foreign = round(offer["export_share"] * target_us) if year >= 2033 else 0
                retention = 1 - case["churn"]
                kept_us, kept_foreign = (round(n * retention) for n in (us, foreign))
                demand_us, demand_foreign = max(0, target_us - kept_us), max(0, target_foreign - kept_foreign)
                auto = year >= case["automation_start"]
                capacity = offer["annual_pre_gate_cap"]
                if auto:
                    raw_capacity = offer["first_post_gate_cap"] * offer["post_gate_growth"] ** (year - case["automation_start"])
                    capacity = min(round(raw_capacity), offer["max_post_gate_cap"])
                extra = max(0, demand_us + demand_foreign - capacity) if case.get("buy_capacity") else 0
                new_us = min(demand_us, capacity + extra)
                new_foreign = min(demand_foreign, capacity + extra - new_us)
                end_us, end_foreign = kept_us + new_us, kept_foreign + new_foreign
                mean_us, mean_foreign = (us + end_us) / 2, (foreign + end_foreign) / 2
                recurring = (mean_us + mean_foreign * offer["export_price"]) * case["price"] * offer["annual_fee"]
                activation = (new_us + new_foreign * offer["export_price"]) * case["price"] * offer["setup_fee"]
                revenue = recurring + activation
                installation = offer["activation_cost_after"] if auto else offer["activation_cost_before"]
                running = offer["annual_active_cost"]
                if auto:
                    running = offer.get("annual_active_cost_after", running)
                variable = case["cost"] * ((new_us + new_foreign) * installation + (mean_us + mean_foreign) * running)
                fixed = offer["year_one_overhead"] * (1 + offer["overhead_growth"]) ** idx * case["cost"]
                growth = case["cost"] * ((new_us + new_foreign) * offer["capex_for_new"] + extra * offer["extra_capacity_rate"])
                wc = revenue * CONFIG["working_capital_rate"]
                cash = revenue - variable - fixed - growth - (wc - last_wc)
                cash_total += cash
                peak = max(peak, -cash_total)
                npv += cash / (1 + CONFIG["discount_rate"]) ** (idx + 1)
                yield {
                    "offer": name, "case": case_name, "year": year, "unit": offer["unit"],
                    "us_reachable_channel": channel, "us_national_active_scenario": national,
                    "national_new_including_churn_if_on_target": national - round(prior_target * retention),
                    "seller_us_active_target": target_us, "seller_us_end": end_us, "seller_foreign_end": end_foreign,
                    "seller_us_new": new_us, "seller_foreign_new": new_foreign, "standard_activation_capacity": capacity,
                    "extra_annual_slots_purchased": extra, "us_unserved_this_year": demand_us - new_us,
                    "foreign_unserved_this_year": demand_foreign - new_foreign, "automation_gate_assumed": auto,
                    "activation_revenue": round(activation), "recurring_revenue": round(recurring),
                    "revenue": round(revenue), "variable": round(variable), "fixed": round(fixed),
                    "growth_cash": round(growth), "working_capital": round(wc), "cash": round(cash),
                    "cash_total": round(cash_total), "npv": round(npv), "peak_deficit": round(peak),
                }
                us, foreign, last_wc, prior_target = end_us, end_foreign, wc, national


def main():
    site = list(site_fixture())
    pairs = list(comparison_fixture())
    protected = list(protection_fixture())
    for name, work in (
        ("annual", operating_rows(upstream())), ("stage_rates", expected_service()), ("paired_power", statistics()),
        ("protection_risk", protection()), ("accumulation", burden_rows()), ("synthetic_site_jobs", site),
        ("synthetic_site_results", site_results(site)), ("synthetic_protection", protected),
        ("synthetic_protection_results", protection_results(protected)), ("synthetic_dwellings", pairs),
        ("synthetic_comparison", comparison_results(pairs)), ("synthetic_recognition", individual_fixture()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(work))


if __name__ == "__main__":
    main()
