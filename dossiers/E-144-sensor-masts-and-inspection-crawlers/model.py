#!/usr/bin/env python3
"""Replay distinct inspection routes, matched methods, equipment and provider cash."""
import json
import sys
from collections import defaultdict
from math import ceil, comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import write_rows

A = json.loads((HERE / "assumptions.json").read_text())
T, G, OPS = (A[k] for k in ("term", "source", "operations"))
CASES = {k: A["cases"].get(v.get("inherit"), {}) | v for k, v in A["cases"].items()}
CORE = ("warehouse", "field", "pipe", "overhead_surface")
EXTRA = ("perimeter", "window", "bridge_cable")
PASS_COUNT = ceil(G["minimum_missions"] * G["minimum_acceptance"])


def program_fit(p, programs, is_autonomous, segment):
    needed = G["minimum_core_distinct_programs"] if segment in CORE else G["minimum_extension_programs"]
    return int(is_autonomous and programs >= needed and p >= PASS_COUNT / G["minimum_missions"])


def independent_window_tail(p):
    n = G["minimum_missions"]
    return sum(comb(n, wins) * p**wins * (1 - p)**(n - wins) for wins in range(PASS_COUNT, n + 1))


def segment_years(segment, offer_name, case_name):
    spec, offer, case = A["segments"][segment], A["offers"][offer_name], CASES[case_name]
    annual_new = spec["high_new"] if case_name.startswith("depicted") else spec["central_new"]
    robot_year = OPS["physical_assist_first_year"] + (OPS["physical_delay_years"] if case.get("delay") else 0)
    customers = previous_units = receivables = 0
    replacements = defaultdict(int)
    records = []
    for index, appointments in enumerate(annual_new):
        year = T["first_year"] + index
        late = OPS["physical_assist_first_year"] <= year < robot_year
        support = year >= robot_year
        start = round(appointments * case["launch_scale"] * (OPS["delay_new_programs_fraction"] if late else 1))
        renew = round(customers * case["renewal"])
        customers = renew + start
        required_units = ceil(customers / (spec["programs_per_device"] * offer["sites_per_unit_fraction"]))
        expansion = max(0, required_units - previous_units)
        replace = min(replacements.pop(year, 0), required_units - expansion)
        purchases = expansion + replace
        replacements[year + T["hardware_life_years"]] += purchases
        previous_units = required_units
        readiness_add = case.get("delayed_acceptance_add", 0) if late else 0
        automated = offer["autonomy_candidate"]
        capability = (
            min(0.985, max(0, spec["first_accept"] + case["acceptance_add"] + offer.get("acceptance_add", 0) + readiness_add))
            if automated else max(0, spec["attended_accept"] + min(0, case["acceptance_add"]) / 2)
        )
        scheduled = round((renew + start * 0.5) * spec["yearly_missions"])
        customer_accepted = capability + (1 - capability) * OPS["rework_acceptance"]
        available_staff_minutes = (
            spec["shorter_staff_minutes" if support else "staff_minutes"] if automated else spec["attended_minutes"]
        )
        staff_minutes = available_staff_minutes + (1 - capability) * OPS["rework_minutes"]
        labor = scheduled * staff_minutes * OPS["real_staff_cost_hour"] / 60 * offer["labor_fraction"]
        provider = case["price"] * (
            (renew + start * 0.5) * spec["managed_price_year"] * offer["revenue_fraction"]
            + start * spec["setup_fee"] * offer["setup_price_fraction"]
        )
        cost = case["cost"] * (
            start * spec["setup_cost"] * offer["setup_cost_fraction"]
            + (renew + start * 0.5) * spec["annual_nonlabor_cost"]
            + scheduled * offer["telemetry_verification_cost_mission"] + labor
        )
        capex = purchases * spec["device_cost"] * offer["hardware_fraction"] * case["cost"]
        new_receivables = provider * T["year_end_receivables_fraction"]
        cash = provider - cost - capex - (new_receivables - receivables)
        receivables = new_receivables
        assert customers >= 0 and replace >= 0 and 0 <= capability <= customer_accepted <= 1
        records.append({
            "offer": offer_name, "case": case_name, "segment": segment, "year": year, "new_paid_programs": start,
            "active_programs_end": customers, "devices_required": required_units, "devices_purchased_or_replaced": purchases,
            "scheduled_missions": scheduled, "unassisted_on_time_share_assumed": round(capability, 4) if automated else 0,
            "attended_on_time_share_assumed": round(capability, 4) if not automated else 0,
            "eventual_accepted_share_including_rework": round(customer_accepted, 4),
            "independent_30_mission_success_probability_illustration": round(independent_window_tail(capability), 5),
            "autonomy_plan_meets_account_and_rate_screen": program_fit(capability, customers, automated, segment),
            "accepted_after_rework_missions": round(scheduled * customer_accepted),
            "staff_minutes_per_planned_mission_total": round(staff_minutes, 1),
            "provider_field_and_review_fte": round(scheduled * staff_minutes / 60 * offer["labor_fraction"] / OPS["staff_available_hours"], 2),
            "revenue": round(provider), "cost": round(cost), "capex": round(capex), "cash_pre_foundation": round(cash)
        })
    return records


def summarize():
    annual = []
    domains = []
    lines = [
        "# E-144 replay", "", "Dollar figures use constant 2026 USD. Coverage and operating proof remain independent of modeled site demand.", "",
        "| Offer | Case | 2036 active paid programs | Core / strict autonomy screen | 2036 revenue $m | 10-year NPV $m | Peak sponsor cash $m |",
        "|---|---|---:|---|---:|---:|---:|"
    ]
    for name, offer in A["offers"].items():
        for case_name in CASES:
            paths = {segment: segment_years(segment, name, case_name) for segment in A["segments"]}
            for path in paths.values():
                domains.extend(path)
            cumulative = npv = -offer["setup"]
            peak = -cumulative
            for year_index in range(T["years"]):
                rows = {segment: path[year_index] for segment, path in paths.items()}
                base_cost = round(offer["base_annual_opex"] * CASES[case_name]["cost"])
                cash = sum(row["cash_pre_foundation"] for row in rows.values()) - base_cost
                cumulative += cash
                peak = max(peak, -cumulative)
                npv += cash / (1 + T["real_discount"]) ** (year_index + 1)
                core = all(rows[d]["autonomy_plan_meets_account_and_rate_screen"] for d in CORE)
                strict = core and all(rows[d]["autonomy_plan_meets_account_and_rate_screen"] for d in EXTRA)
                record = {
                    "offer": name, "case": case_name, "year": T["first_year"] + year_index,
                    "active_programs_end": sum(row["active_programs_end"] for row in rows.values()),
                    "scheduled_missions": sum(row["scheduled_missions"] for row in rows.values()),
                    "accepted_after_rework_missions": sum(row["accepted_after_rework_missions"] for row in rows.values()),
                    "core_autonomy_planning_screen": int(core), "strict_autonomy_planning_screen": int(strict),
                    "revenue": sum(row["revenue"] for row in rows.values()),
                    "cost": sum(row["cost"] for row in rows.values()) + base_cost,
                    "capex": sum(row["capex"] for row in rows.values()) + (offer["setup"] if not year_index else 0),
                    "cash": cash - (offer["setup"] if not year_index else 0),
                    "cumulative_cash": round(cumulative), "npv_to_date": round(npv), "peak_funding_gap": round(peak)
                }
                annual.append(record)
            lines.append(
                f"| {name} | {case_name} | {record['active_programs_end']:,} | "
                f"{record['core_autonomy_planning_screen']} / {record['strict_autonomy_planning_screen']} | "
                f"{record['revenue']/1e6:,.2f} | {record['npv_to_date']/1e6:,.2f} | {record['peak_funding_gap']/1e6:,.2f} |"
            )
            if name == "managed_autonomous" and case_name == "depicted_high":
                assert strict and record["year"] == G["calendar_year"]
            if name == "attended_method_mix":
                assert not core
    market = []
    for segment, selection in A["market"].items():
        full = selection["reference_units"] * selection["treatable_and_procured_fraction"]
        early = full * selection["early_region_share"]
        price = A["segments"][segment]["managed_price_year"]
        market.append({
            "segment": segment, "reference_units": selection["reference_units"], "screened_programs": round(full),
            "initial_serviceable_programs": round(early), "price_per_program_year": price,
            "addressable_screen_annual": round(full * price), "initial_serviceable_annual": round(early * price)
        })
    lines.extend([
        "", f"A {G['minimum_missions']}-mission test requires {PASS_COUNT} on-time autonomous successes in {G['window_days']} calendar days. "
        "The high plan reserves distinct paid customers and contrasting sites for every domain. Actual program and timing qualification must be independently audited.",
        "", "The market file keeps seven scope proxies separate because warehouse and building records, operator reports and assets have different denominators.",
        "", "Case rates and the independent binomial tail are planning diagnostics. Held-out weather, asset clusters, defect classes and interruptions must be tested separately.", ""
    ])
    return annual, domains, market, "\n".join(lines)


def main():
    annual, domains, market, summary = summarize()
    write_rows(HERE / "projections" / "annual.csv", annual)
    write_rows(HERE / "projections" / "domain_years.csv", domains)
    write_rows(HERE / "projections" / "markets.csv", market)
    (HERE / "projections" / "summary.md").write_text(summary)


if __name__ == "__main__":
    main()
