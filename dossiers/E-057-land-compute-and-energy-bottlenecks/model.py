"""Replay matched relaxation valuations, common regional windows, and provider funding."""

import json
from itertools import combinations
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent.parent / "portfolio"))
from contract_model import write_rows

C = json.loads((ROOT / "assumptions.json").read_text())
RESOURCES = C["resource_use_per_full_family"]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def solve_square(boundaries):
    n = len(boundaries)
    data = [list(row) + [limit] for row, limit in boundaries]
    for j in range(n):
        pivot = max(range(j, n), key=lambda i: abs(data[i][j]))
        if abs(data[pivot][j]) < 1e-9:
            return None
        data[pivot], data[j] = data[j], data[pivot]
        scale = data[j][j]
        data[j] = [v / scale for v in data[j]]
        for i in range(n):
            if i != j:
                factor = data[i][j]
                data[i] = [x - factor * y for x, y in zip(data[i], data[j], strict=True)]
    return [values[-1] for values in data]


def optimize(limits):
    size = len(C["family_value_musd"])
    constraints = list(zip(RESOURCES.values(), limits, strict=True))
    for j in range(size):
        basis = [int(i == j) for i in range(size)]
        constraints.extend(((basis, 1), ([-v for v in basis], 0)))
    best = (-1.0, None)
    for vertex in combinations(constraints, size):
        solution = solve_square(vertex)
        if solution is None or any(dot(row, solution) > maximum + 1e-7 for row, maximum in constraints):
            continue
        value = dot(C["family_value_musd"], solution)
        if value > best[0]:
            best = (value, solution)
    assert best[1] is not None
    return best


def changes(cap, base_value):
    for idx, category in enumerate(RESOURCES):
        altered = list(cap)
        altered[idx] *= 1.1
        value, _ = optimize(altered)
        yield category, max(0, value - base_value)


def region_runs():
    for name, market in C["market_scenarios"].items():
        for index in range(10):
            region = f"fixture_R{index+1:02d}"
            for q in range(8):
                year, quarter = 2035 + q // 4, q % 4 + 1
                cap = list(market["limits"])
                if name == "depicted_high" and index >= 4:
                    cap[0], cap[1] = 93, 129
                    cap[3] = 10.3 + (index % 3) * 0.12
                    cap[4] = 11.6
                if name == "depicted_high" and index == 9 and q == 7:
                    cap[1] = 0
                cap[0] *= 1 + 0.012 * (index % 3 - 1) + 0.004 * q
                cap[1] *= 1 + 0.011 * (index % 4 - 1) + 0.003 * q
                nominal, decision = optimize(cap)
                vals = dict(changes(cap, nominal))
                diagnostic = None
                if cap[1] == 0:
                    planned = list(cap)
                    planned[1] = 0.10 * sum(RESOURCES["compute_100k_normalized_hours"])
                    diagnostic = round(optimize(planned)[0] - nominal, 6)
                paired = list(cap)
                paired[0] *= 1.1
                paired[1] *= 1.1
                combined = optimize(paired)[0] - nominal
                # Illustrative matched uncertainty bounds; real uncertainty needs enrolled project data.
                land, compute = vals["land_thousand_m2"], vals["compute_100k_normalized_hours"]
                other = max(v for key, v in vals.items() if key not in ("land_thousand_m2", "compute_100k_normalized_hours"))
                robust = min(land, compute) * .95 - other * 1.05 >= .01 * C["obligation_annual_budget_musd"]
                margin = market["energy_margin"] + (0.029 if name == "depicted_high" and q < 2 else 0) + ((index % 3)-1) * 0.003
                # Generate a coherent illustrative annual energy ledger in $m.
                sales = 5.0
                balancing, om = 0.34, 1.83
                capital = sales * (1 - margin) - balancing - om
                capacity_receipts, capacity_expense = 1.10, 0.35
                stronger_margin = (sales * margin + capacity_receipts - capacity_expense) / (sales + capacity_receipts)
                disposition = "unresolved" if min(cap) <= 0 else "pass_synthetic" if robust and margin <= .05 else "fail_synthetic"
                yield {
                    "case": name, "region": region, "quarter": f"{year}Q{quarter}", "artificial_frame_dec_2034_it_mw": 1410 - index * 68,
                    "original_project_count": 3 * C["original_projects_per_family"], "obligations_budget_musd": C["obligation_annual_budget_musd"],
                    **{f"capacity_{resource}": round(v, 5) for resource, v in zip(RESOURCES, cap, strict=True)},
                    "base_annual_served_value_musd": round(nominal, 6),
                    **{f"family_{i+1}_served_fraction": round(value, 6) for i, value in enumerate(decision)},
                    **{f"relax_{key}_musd": round(v, 6) for key, v in vals.items()},
                    "bundle_land_compute_musd": round(combined, 6),
                    "ten_percent_planned_compute_at_zero_baseline_value_musd": diagnostic,
                    "robust_gap_musd": round(min(land, compute) * .95 - other * 1.05, 6),
                    "energy_sale_musd": sales, "energy_om_musd": om, "energy_balancing_musd": balancing,
                    "normal_energy_capital_musd": round(capital, 6),
                    "net_energy_only": round(margin, 6), "net_including_attributed_capacity": round(stronger_margin, 6),
                    "case_disposition": disposition,
                }


def simultaneous(runs):
    for name in C["market_scenarios"]:
        selected = [r for r in runs if r["case"] == name]
        regions = sorted({r["region"] for r in selected})
        by_region = {region: {r["quarter"] for r in selected if r["region"] == region and r["case_disposition"] == "pass_synthetic"}
                     for region in regions}
        common, trio = set(), ()
        for group in combinations(regions, 3):
            intersection = set.intersection(*(by_region[r] for r in group))
            if len(intersection) > len(common):
                common, trio = intersection, group
        yield {"case": name, "fixed_regions": len(regions),
               "unresolved_region_quarters": sum(r["case_disposition"] == "unresolved" for r in selected),
               "largest_common_quarter_n": len(common), "example_trio": "|".join(trio),
               "example_common_quarters": "|".join(sorted(common)), "meets_synthetic_common_quarter_gate": len(common) >= 6}


def individual_projects(runs):
    n = C["original_projects_per_family"]
    for row in runs:
        for family in range(1,4):
            fraction = row[f"family_{family}_served_fraction"]
            for member in range(1, n+1):
                served = max(0, min(1, fraction * n - (member - 1)))
                yield {
                    "case": row["case"], "region": row["region"], "quarter": row["quarter"],
                    "original_project": f"family{family}_member{member}", "contract_family": family,
                    "annual_service_value_if_whole_musd": round(C["family_value_musd"][family-1] / n, 5),
                    "achieved_service_fraction_synthetic": round(served, 6),
                    "original_commitment_remains": True,
                }


def time_fixture():
    for name, sets in (
        ("six_each_not_same", (set(range(1,7)), set(range(3,9)), {1,2,3,6,7,8})),
        ("actual_same_six", (set(range(1,8)), set(range(2,9)), set(range(2,8)))),
    ):
        common = set.intersection(*sets)
        yield {"fixture": name, "fewest_individually_qualified": min(map(len,sets)),
               "shared_n": len(common), "shared_index": "|".join(map(str,sorted(common))),
               "all_regions_same_six_gate": len(common)>=6}


def denominator_fixture():
    vals = (("powers_only", [0.3, 0.2, 0.1, 6.2, 8.0, 0.7, 0.4]),
            ("robust_separate", [8.7, 7.8, 0.2, 1.2, 0.8, 0.0, 0.1]),
            ("weak_confidence", [5.4, 4.8, 0.2, 2.55, 0.8, 0.1, 0.2]),
            ("split_power_rent", [11.0, 7.2, 0.2, 1.0, 0.3, 0.2, 0.3]))
    for label, h in vals:
        independent = list(h)
        if label == "split_power_rent":
            independent[0] -= 6.0
            independent[4] += 6.0
        gap = min(independent[:2]) * .95 - max(independent[2:]) * 1.05
        yield {"fixture": label, "pre_realignment_land_musd": h[0], "post_land_musd": independent[0],
               "compute_musd": independent[1], "post_connection_musd": independent[4],
               "robust_gap_musd": round(gap, 6), "passes_ranking_only": gap >= 2.1}


def funding():
    for name, offer in C["offers"].items():
        for label, case in C["cases"].items():
            yield from cash(name, offer, label, case)


def cash(name, offer, label, case):
    initial = offer["initial"] * case["cost"]
    us = foreign = old_wc = 0
    cumulative = npv = -initial
    cum_cost = discounted_cost = peak = initial
    for index, factor in enumerate(C["ramp"]):
        year = C["first_year"] + index
        anchor = offer["high_active" if label.startswith("depicted_high") else "central_active"]
        us_target = min(offer["us_sam"], round(anchor * factor * case["uptake"]))
        foreign_target = min(offer["foreign_sam"], round(us_target * offer["foreign_attach"])) if year >= 2033 else 0
        keep, keep_f = (round(n * (1-case["churn"])) for n in (us, foreign))
        needed, need_f = max(0, us_target - keep), max(0, foreign_target - keep_f)
        auto = year >= case["auto"]
        cap = offer["manual_cap"]
        if auto:
            cap = min(offer["max_auto_cap"], round(offer["auto_first_cap"] * offer["auto_growth"] ** (year-case["auto"])))
        extra = max(0, needed+need_f-cap) if case.get("buy") else 0
        booked, booked_f = min(needed, cap+extra), min(need_f, max(0, cap+extra-needed))
        end, end_f = keep+booked, keep_f+booked_f
        avg, avg_f = (us+end)/2, (foreign+end_f)/2
        annual_unit = offer["annual_post"] if auto else offer["annual_pre"]
        revenue = case["price"] * (offer["annual_price"] * (avg+.85*avg_f) + offer["initial_price"] * (booked+.85*booked_f))
        var = case["cost"] * (annual_unit * (avg+avg_f) + offer["onboard"] * (booked+booked_f))
        fixed = case["cost"] * offer["fixed"] * (1+offer["fixed_growth"]) ** index
        capex = case["cost"] * (offer["capex_per_new"] * (booked+booked_f) + extra*offer["extra_capex"])
        costs = var + fixed + capex
        wc = revenue * .10
        cash_flow = revenue - costs - (wc-old_wc)
        cumulative += cash_flow
        peak = max(peak, -cumulative)
        discount = (1+C["discount"]) ** (index+1)
        npv += cash_flow / discount
        cum_cost += costs
        discounted_cost += costs / discount
        yield {
            "offer": name, "case": label, "year": year, "us_target": us_target, "foreign_target": foreign_target,
            "us_active": end, "foreign_active": end_f, "us_new": booked, "foreign_new": booked_f,
            "extra_slots": extra, "physical_automation_assumed": auto, "variable_outlay": round(var),
            "fixed_outlay": round(fixed), "expansion_cash": round(capex), "annual_outlay": round(costs),
            "public_appropriation": round(costs*(1+C["reserve"])) if offer["public"] else 0,
            "tenure_cash_cost": round(cum_cost), "tenure_present_cost": round(discounted_cost), "revenue": round(revenue),
            "npv": round(npv) if not offer["public"] else 0, "peak_deficit": round(peak) if not offer["public"] else 0,
        }
        us, foreign, old_wc = end, end_f, wc


def main():
    regions = list(region_runs())
    for name, rows in (
        ("synthetic_regional_value", regions), ("synthetic_duration", simultaneous(regions)),
        ("synthetic_rent_attribution", denominator_fixture()), ("synthetic_time_checks", time_fixture()),
        ("synthetic_original_projects", individual_projects(regions)), ("annual_funding", funding()),
    ):
        write_rows(ROOT / "projections" / (name + ".csv"), list(rows))


if __name__ == "__main__":
    main()
