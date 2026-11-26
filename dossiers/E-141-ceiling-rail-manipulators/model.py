#!/usr/bin/env python3
"""Replay overhead rail workspaces, market cohorts and an explicitly synthetic audit."""
import json
import sys
from collections import Counter
from math import ceil, pi, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, O = (A[k] for k in ("term", "source", "operations"))
CASES = {name: A["cases"].get(c.get("inherit"), {}) | c for name, c in A["cases"].items()}


def site_case(offer, spec, case):
    rate = min(0.99, max(0, spec["success"] + offer["site_success_add"] + case["success_add"]))
    equivalent_install = (offer["equipment_price"] * spec["sell_multiplier"] * case["price"]
                          + spec["site_civils"] * offer["civils_factor"] * case["cost"])
    r = T["real_discount"]
    annualization = r / (1 - (1 + r)**-T["buyer_economic_life_years"])
    customer_annual_cost = equivalent_install * annualization + offer["service_price_annual"] * spec["sell_multiplier"] * case["price"]
    covered = offer.get("task_coverage_fraction", 1)
    work = spec["calls_per_day"] * case["calls_scale"] * O["operating_days_per_year"] * rate * covered
    value = work * spec["benefit_each"]
    return rate, equivalent_install, customer_annual_cost, work, value


def simulate(name, case_name):
    case, offer = CASES[case_name], A["offers"][name]
    support_start = O["first_physical_support_year"] + O["delay_years"] * case.get("delay", False)
    cash_rows, sectors = [], []
    tenants = {key: 0 for key in A["sectors"]}
    previous_revenue = peak_capacity = 0
    cumulative = npv = -offer["capital_at_outset"]
    peak = -cumulative
    for step in range(T["years"]):
        year = T["first_year"] + step
        constrained = O["first_physical_support_year"] <= year < support_start
        labor = offer["labor_robot_supported_h" if year >= support_start else "labor_staffed_h"]
        annual_rev = total_new = 0
        annual_cost = round(offer["staff_fixed_opex"] * case["cost"])
        seats = {}
        for key, spec in A["sectors"].items():
            plan = spec["high_installs" if case_name.startswith("depicted") else "central_installs"][step]
            new = round(plan * case["scale"] * offer["site_scale"] * (O["install_delay_throughput"] if constrained else 1))
            wait = O["delay_years"] if case.get("delay") and key in ("gym", "clinic") else 0
            if offer["rail"] and year < spec["initial_qualification_year"] + wait:
                new = 0
            carry = round(tenants[key] * case["retention"])
            tenants[key] = carry + new
            rate, customer_capex, customer_annual, work, annual_value = site_case(offer, spec, case)
            candidate = offer["rail"] and offer["rail_installed_m"] >= G["minimum_rail_travel_m"] and rate * G["first_scheduled_attempts"] >= G["accepted_min"]
            if key == "gym":
                candidate = candidate and case.get("gym_spotting_scope_booked", False)
            seats[key] = carry if candidate else 0
            avg_active = carry + new * 0.5
            revenue = spec["sell_multiplier"] * case["price"] * (
                new * offer["equipment_price"] + avg_active * offer["service_price_annual"]
            )
            cost = spec["cost_multiplier"] * case["cost"] * (
                new * (offer["equipment_purchase"] + labor * O["site_technician_hour"])
                + avg_active * offer["recurring_support"]
            )
            total_new += new
            annual_rev += round(revenue)
            annual_cost += round(cost)
            sectors.append({
                "offer": name, "case": case_name, "domain": key, "year": year, "new_paid_installations": new,
                "active_paid_accounts": tenants[key], "modeled_eligible_sufficient_history": seats[key],
                "expected_good_cycles_per_100_scheduled": round(rate * 100, 2),
                "site_purchased_and_installed_cost": round(customer_capex),
                "annual_buyer_total_cost": round(customer_annual), "annual_buyer_completed_useful_cycles": round(work),
                "annual_buyer_value_after_cost": round(annual_value - customer_annual),
                "annual_buyer_value_before_cost": round(annual_value), "annual_supplier_revenue": round(revenue)
            })
        growth_capital = max(0, total_new - peak_capacity) * offer["peak_cycle_capacity_expansion_unit"]
        peak_capacity = max(peak_capacity, total_new)
        wc = (annual_rev - previous_revenue) * T["seller_working_capital_share"]
        previous_revenue = annual_rev
        cash = annual_rev - annual_cost - growth_capital - wc
        cumulative += cash
        npv += cash / (1 + T["real_discount"])**(step + 1)
        peak = max(peak, -cumulative)
        domains = sum(value >= G["minimum_per_domain"] for value in seats.values())
        enough_sites = sum(seats.values()) >= G["minimum_sites"]
        cash_rows.append({
            "offer": name, "case": case_name, "year": year, "paid_active": sum(tenants.values()), "new_installations": total_new,
            "candidate_sites": sum(seats.values()), "domains_with_three_candidate_sites": domains,
            "site_and_domain_planning_screen": int(enough_sites and domains >= G["minimum_domains"]),
            "all_four_domain_planning_screen": int(enough_sites and domains == len(A["sectors"])),
            "direct_site_technical_fte_equiv": ceil(total_new * labor / O["site_hours_per_fte"]),
            "sales": annual_rev, "cash_opex": annual_cost, "growth_capital": growth_capital,
            "unlevered_cash_after_setup": round(cash - (offer["capital_at_outset"] if not step else 0)),
            "npv_to_date": round(npv), "peak_financing_gap": round(peak)
        })
    return cash_rows, sectors


def proof_fixture():
    records = []
    n = G["first_scheduled_attempts"]
    for i, domain in enumerate(A["sectors"]):
        supplier = "supplier_A" if domain in ("kitchen", "workshop") else "supplier_B"
        platform = "A.v1" if supplier == "supplier_A" else "B.v2"
        for j in range(G["minimum_per_domain"]):
            accepted = 87 + ((i + j) % 4)
            records.append({
                "synthetic_operator": f"OP-{i}-{j}", "domain": domain, "supplier": supplier, "platform": platform,
                "paid_days": G["observation_days"], "original_scheduled": n, "block_1": 33, "block_2": 33,
                "block_3": n - 66, "accepted_by_deadline": accepted, "first_task_n": 22, "first_task_good": 20,
                "second_task_n": 22, "second_task_good": 19, "min_loaded_rail_travel_m": 1.5,
                "deployed_and_stowed": 1, "gym_spotting_record_exercised": int(domain == "gym"), "data_kind": "synthetic"
            })
    qualified = [
        row for row in records if row["paid_days"] >= G["observation_days"] and row["original_scheduled"] == n
        and sum(row[f"block_{k}"] for k in range(1, G["blocks"] + 1)) == n
        and min(row[f"block_{k}"] for k in range(1, G["blocks"] + 1)) >= G["work_per_block"]
        and row["accepted_by_deadline"] >= G["accepted_min"] and row["min_loaded_rail_travel_m"] >= G["minimum_rail_travel_m"]
        and row["deployed_and_stowed"]
    ]
    domain_counts = Counter(row["domain"] for row in qualified)
    supplier_counts = Counter(row["supplier"] for row in qualified)
    assert len({row["synthetic_operator"] for row in qualified}) >= G["minimum_sites"]
    assert sum(q >= G["minimum_per_domain"] for q in domain_counts.values()) == len(A["sectors"])
    assert sum(q >= G["minimum_per_supplier"] for q in supplier_counts.values()) >= G["minimum_suppliers"]
    assert any(min(row["first_task_n"], row["second_task_n"]) >= G["task_family_attempt_min"]
               and min(row["first_task_good"], row["second_task_good"]) >= G["family_accept_min"] for row in qualified)
    assert sum(v >= G["minimum_per_domain"] for v in Counter(row["domain"] for row in qualified if row["platform"] == "A.v1").values()) >= G["minimum_domains"]
    return records


def main():
    annual, detail, market = [], [], []
    lines = [
        "# E-141 replay", "", "Cash in real 2026 USD. Installed counts, physical readiness and simulated task acceptance require independent site evidence.", "",
        "| Embodiment | Case | Paid active sites 2036 | Candidate domains with three sites | Core / four-domain planning screen | 2036 revenue $m | Ten-year NPV $m | Peak cash gap $m |",
        "|---|---|---:|---:|---|---:|---:|---:|"
    ]
    for name, offer in A["offers"].items():
        for case_name in CASES:
            y, sectors = simulate(name, case_name)
            annual.extend(y)
            detail.extend(sectors)
            row = y[-1]
            if offer["rail"] and case_name == "depicted_high":
                assert row["year"] == G["score_year"] and row["all_four_domain_planning_screen"]
            lines.append(f"| {name} | {case_name} | {row['paid_active']:,} | {row['domains_with_three_candidate_sites']} | "
                         f"{row['site_and_domain_planning_screen']} / {row['all_four_domain_planning_screen']} | "
                         f"{row['sales']/1e6:.2f} | {row['npv_to_date']/1e6:.2f} | {row['peak_financing_gap']/1e6:.2f} |")
        for key, spec in A["sectors"].items():
            eligible = spec["reference_sites"] * spec["eligible_share"]
            price = offer["equipment_price"] * spec["sell_multiplier"]
            market.append({"offer": name, "domain": key, "reference_establishments": spec["reference_sites"],
                           "eligible_stock": round(eligible), "one_install_tam": round(eligible * price),
                           "initial_sam": round(eligible * spec["first_reach_share"] * price)})
    reach = []
    geom = A["geometry"]
    for z in geom["vertical_separation_m"]:
        r = sqrt(geom["radial_reach_m"]**2 - z*z)
        reach.append({"vertical_separation_m": z, "ideal_horizontal_radius_m": round(r, 4),
                      "ideal_fixed_plan_area_m2": round(pi*r*r, 4), "ideal_rail_plan_area_m2": round(pi*r*r + 2*r*geom["track_length_m"], 4),
                      "ideal_traverse_seconds": geom["track_length_m"]/geom["speed_m_per_s"]})
    bump = O["extra_rail_install_vs_comparable_base"] / T["buyer_economic_life_years"] + O["extra_rail_annual_service_vs_base"]
    lines.extend([
        "", f"Incremental overhead integration before financing costs is ${bump:,.0f}/year under the simplified source assumptions. "
        f"At ten original requests a day and 85% success it is ${bump/(10*O['operating_days_per_year']*0.85):.2f} per useful cycle.",
        "", "The example audit uses twelve synthetic eligible sites, three in each domain, and distinct suppliers. "
        "It exercises aggregation rules and proves neither actual operations nor regulatory clearance.", ""
    ])
    write_rows(HERE / "projections/annual.csv", annual)
    write_rows(HERE / "projections/domain_years.csv", detail)
    write_rows(HERE / "projections/market.csv", market)
    write_rows(HERE / "projections/geometry.csv", reach)
    write_rows(HERE / "projections/synthetic_audit.csv", proof_fixture())
    (HERE / "projections/summary.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
