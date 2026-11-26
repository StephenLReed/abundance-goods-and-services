"""Replay retail incidence, source scorecard, and program/service cash."""

import json
from pathlib import Path
from math import isclose
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

C = json.loads((ROOT / "assumptions.json").read_text())


def blend(weights, values):
    return sum(weights[key] * values[key] for key in weights)


def solve_high(case):
    target = C["depicted_end"]
    electric, energy, all_items = (C[key] for key in ("electricity_bill_shares", "energy_weights", "illustrative_all_item_weights"))
    goods_share = C["goods_eligible_cost_share"]
    slow_increase = (1 - goods_share) * (case["slow_goods_cost"] - 1)
    return {
        **case,
        "goods_potential": (1 + slow_increase - target["core_goods"]) / (goods_share * case["pass_through"]),
        "generation": (target["electricity"] - electric["network"] * case["network"]
                       - electric["other"] * case["other_power"]) / electric["generation"],
        "motor_fuel": (target["broad_energy"] - energy["electricity"] * target["electricity"]
                       - energy["other_fuels"] * case["other_fuels"]) / energy["motor_fuel"],
        "services": (target["relative_services"] * (all_items["core_goods"] * target["core_goods"]
                     + all_items["broad_energy"] * target["broad_energy"] + all_items["food"] * case["food"]))
                    / (1 - target["relative_services"] * all_items["nonenergy_services"]),
    }


def final(case):
    g = C["goods_eligible_cost_share"]
    goods = 1 - g * case["goods_potential"] * case["pass_through"] + (1 - g) * (case["slow_goods_cost"] - 1)
    electricity = blend(C["electricity_bill_shares"], {"generation": case["generation"], "network": case["network"], "other": case["other_power"]})
    energy = blend(C["energy_weights"], {"motor_fuel": case["motor_fuel"], "electricity": electricity, "other_fuels": case["other_fuels"]})
    values = {"core_goods": goods, "broad_energy": energy, "food": case["food"], "nonenergy_services": case["services"]}
    overall = blend(C["illustrative_all_item_weights"], values)
    land = case.get("land_nominal", overall * C["depicted_end"]["relative_land"])
    return {**values, "electricity": electricity, "overall": overall, "land_reference": land,
            "new_vehicles": goods * 0.99, "apparel": goods * 0.98, "medical_commodities": goods * 1.065}


def price_paths():
    for name, case in C["sector_cases"].items():
        if name == "depicted_high":
            case = solve_high(case)
        endpoint = final(case)
        for year, ramp in enumerate((0, 0.17, 0.36, 0.57, 0.78, 1), 2031):
            yield {"case": name, "year": year,
                   **{k: round(100 * (1 + (v - 1) * ramp), 9) for k, v in endpoint.items()}}


def meets_declines(path, key, ceiling):
    pairs = zip(path[:-1], path[1:], strict=True)
    negatives = sum(last[key] < first[key] for first, last in pairs)
    passing_end = path[-1][key] / path[0][key]
    return negatives >= 4 and (passing_end < ceiling or isclose(passing_end, ceiling, abs_tol=1e-9)), negatives


def scenario_scores(paths):
    for name in C["sector_cases"]:
        rows = [r for r in paths if r["case"] == name]
        end = rows[-1]
        goods, g_n = meets_declines(rows, "core_goods", .95)
        energy, e_n = meets_declines(rows, "broad_energy", .95)
        electricity, _ = meets_declines(rows, "electricity", .95)
        services = end["nonenergy_services"] / end["overall"]
        land = end["land_reference"] / end["overall"]
        breadth = sum(end[key] < 100 for key in ("new_vehicles","apparel","medical_commodities"))
        full = goods and energy and services >= 1.05 and land >= 1.05 and breadth >= 2
        yield {"case": name, "goods_nominal_change_pct": round(end["core_goods"] - 100, 6),
               "energy_nominal_change_pct": round(end["broad_energy"] - 100, 6),
               "electricity_nominal_change_pct": round(end["electricity"] - 100, 6),
               "goods_relative_change_pct": round((end["core_goods"]/end["overall"]-1)*100, 6),
               "services_relative_change_pct": round((services-1)*100, 6),
               "illustrative_land_reference_relative_change_pct": round((land-1)*100, 6),
               "goods_declining_years": g_n, "energy_declining_years": e_n, "goods_groups_declining": breadth,
               "arithmetic_point_gates_if_land_reference_verified": full,
               "strict_electric_in_arithmetic": full and electricity,
               "deep_10_pct_in_arithmetic": full and end["core_goods"] <= 90 and end["broad_energy"] <= 90}


def tariff_sensitivity():
    high = solve_high(C["sector_cases"]["depicted_high"])
    for network in (1.10, 1.20, 1.30):
        for fraction in (0.65, 0.83, 1):
            case = {**high, "network": network, "pass_through": fraction}
            end = final(case)
            yield {"network_multiplier": network, "goods_pass_through": fraction,
                   "final_electricity": round(end["electricity"], 7), "final_energy": round(end["broad_energy"], 7),
                   "final_core_goods": round(end["core_goods"], 7)}


def median_ratio(entries):
    half = sum(weight for _, weight in entries) / 2
    carried = 0
    for value, weight in sorted(entries):
        carried += weight
        if carried >= half:
            return value


def land_fixtures():
    # 20 fictional weights, not the ranked 2020 metropolitan frame.
    weights = [20, 13, 10, 7, 6, 6, 5, 5, 4, 4, 4, 3, 3, 3, 3, 2, 2, 2, 2, 2]
    for name, missing in (("all_seen", ()), ("major_metros_missing", (0, 1, 4, 7)), ("small_metros_missing", (17, 18, 19))):
        lower = []
        upper = []
        observed = 0
        for i, weight in enumerate(weights):
            real_ratio = 1.11 if i % 3 != 0 or i == 0 else 1.025
            if i in missing:
                lower.append((0.82, weight))
                upper.append((1.23, weight))
            else:
                observed += 1
                lower.append((real_ratio, weight))
                upper.append((real_ratio, weight))
        low, high = median_ratio(lower), median_ratio(upper)
        yield {"fixture": name, "original_metros": 20, "verified_metros": observed,
               "median_low": low, "median_high": high, "result": "fail" if high < 1.05 else "pass" if observed >= 15 and low >= 1.05 else "unresolved"}


def cadence_fixture():
    for label, levels in (
        ("broad_decline", [100, 99, 98, 97, 96, 95]),
        ("same_end_fewer_declines", [100, 97, 95, 96, 96, 95]),
        ("four_declines_but_inadequate_end", [100, 99.9, 99.8, 99.7, 99.6, 102]),
    ):
        model = [{"index": v} for v in levels]
        passes, n = meets_declines(model, "index", .95)
        yield {"fixture": label, "final_level": levels[-1], "negative_annual_changes": n, "both_basic_price_gates": passes}


def household_fixture():
    for name, shares in (
        ("goods_and_fuel_heavy", (0.37, 0.18, 0.45)),
        ("service_heavy", (0.15, 0.05, 0.80)),
    ):
        for cash_goods, income in ((0.91, 1.06), (0.98, 1.06), (1.04, 1.00)):
            basket = sum(w * i for w, i in zip(shares, (cash_goods, 0.95, 1.15), strict=True))
            yield {
                "illustrative_household_budget": name, "goods_spend_weight": shares[0], "energy_spend_weight": shares[1],
                "services_spend_weight": shares[2], "goods_cash_price_ratio": cash_goods,
                "energy_cash_price_ratio": 0.95, "services_cash_price_ratio": 1.15,
                "fixed_quantity_nominal_basket_ratio": round(basket, 6), "nominal_income_ratio": income,
                "basket_cost_to_income_ratio_vs_baseline": round(basket / income, 6),
            }


def cash_rows():
    for name, offer in C["offers"].items():
        for label, case in C["service_cases"].items():
            funded = offer["public"]
            init = offer["init"] * case["cost"]
            us = foreign = wc = 0
            cumulative_cash = npv = -init
            cumulative_cost = pv_cost = peak = init
            for i, fraction in enumerate(C["ramp"]):
                year = C["first_year"] + i
                high = label.startswith("depicted_high")
                goal = offer["high_2036" if high else "central_2036"]
                target = min(offer["market_us"], round(goal * fraction * case["uptake"]))
                foreign_target = min(offer["market_foreign"], round(target * offer["foreign_share"])) if year >= 2033 else 0
                keep, keep_foreign = (round(n * (1 - case["churn"])) for n in (us, foreign))
                new, new_foreign = max(0, target - keep), max(0, foreign_target - keep_foreign)
                auto = year >= case["automation"]
                slots = offer["before_slots"]
                if auto:
                    slots = min(offer["max_slots"], round(offer["after_first_slots"] * offer["growth"] ** (year - case["automation"])))
                added = max(0, new + new_foreign - slots) if case.get("fund") else 0
                accepted = min(new, slots + added)
                accepted_foreign = min(new_foreign, slots + added - accepted)
                end, end_foreign = keep + accepted, keep_foreign + accepted_foreign
                average, average_foreign = (us + end) / 2, (foreign + end_foreign) / 2
                support = offer["support_after" if auto else "support_before"]
                revenue = case["price"] * (offer["setup_price"] * (accepted + .85 * accepted_foreign)
                           + offer["annual_price"] * (average + .85 * average_foreign))
                variable = (support * (average + average_foreign) + offer["onboard_cost"] * (accepted + accepted_foreign)) * case["cost"]
                fixed = offer["fixed_yr1"] * (1 + offer["fixed_growth"]) ** i * case["cost"]
                capital = (offer["capital_per_new"] * (accepted + accepted_foreign) + offer["expansion_cost"] * added) * case["cost"]
                cost = variable + fixed + capital
                next_wc = 0.10 * revenue
                cash = revenue - cost - (next_wc - wc)
                discount = (1 + C["discount"]) ** (i + 1)
                npv += cash / discount
                cumulative_cash += cash
                peak = max(peak, -cumulative_cash)
                cumulative_cost += cost
                pv_cost += cost / discount
                yield {"offer": name, "case": label, "year": year, "us_target": target, "us_active": end,
                       "foreign_target": foreign_target, "foreign_active": end_foreign, "us_new": accepted, "foreign_new": accepted_foreign,
                       "additional_slots": added, "physical_automation_assumed": auto, "variable_cost": round(variable), "fixed": round(fixed),
                       "growth_capex": round(capital), "annual_outlay": round(cost),
                       "appropriation": round(cost * (1 + C["reserve"])) if funded else 0,
                       "cumulative_cost": round(cumulative_cost), "present_cost": round(pv_cost), "revenue": round(revenue),
                       "npv": round(npv) if not funded else 0, "peak_cash_deficit": round(peak) if not funded else 0}
                us, foreign, wc = end, end_foreign, next_wc


def main():
    prices = list(price_paths())
    for name, records in (
        ("annual_prices", prices), ("score_arithmetic", scenario_scores(prices)), ("retail_sensitivity", tariff_sensitivity()),
        ("synthetic_land_bounds", land_fixtures()), ("synthetic_cadence", cadence_fixture()), ("household_cash", household_fixture()),
        ("funding", cash_rows()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(records))


if __name__ == "__main__":
    main()
