"""E-115 field supply, booked/five-minute lease economics and reproducible worksheets."""

from csv import DictReader
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import operations

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE / "assumptions.json").read_text())
START, END = P["program_start"], 2036
DISCOUNT, WC = P["discount_rate"], P["working_capital_fraction_of_revenue"]


def preopen(first, budget):
    offsets = range(START, first)
    weights = [offset - START + 3 for offset in offsets]
    return [
        {"year": year, "not_yet_payable_cash": round(budget * w / sum(weights)), "receipts": 0}
        for year, w in zip(offsets, weights, strict=True)
    ]


def dated_cash(rows, pre):
    cumulative = -sum(r["not_yet_payable_cash"] for r in pre)
    peak = -cumulative
    npv = -sum(r["not_yet_payable_cash"] / (1 + DISCOUNT)**(r["year"] - START) for r in pre)
    prior_working = 0
    for r in rows:
        working = r["receipts"] * WC
        net = r["receipts"] - r["total_cost_before_working_capital"] - working + prior_working
        cumulative += net
        peak = max(peak, -cumulative)
        npv += net / (1 + DISCOUNT)**(r["year"] - START)
        prior_working = working
        yield {**r, "net_cash": round(net), "cumulative_cash": round(cumulative),
               "peak_external_capital": round(peak), "npv_at_2027": round(npv)}


def supply(spec, case, first, plans):
    us = foreign = 0
    caps = []
    for year, (ask_us, ask_ex) in enumerate(zip(*plans, strict=True), first):
        qualified = year >= case["robots"]
        us, foreign = (round(n * (1 - case["churn"])) for n in (us, foreign))
        cap = spec["robot_site_cap"] if qualified else spec["manual_site_cap"]
        field = spec["robot_field_hours"] if qualified else spec["manual_field_hours"]
        hours_unit = spec["robot_install_hours"] if qualified else spec["install_hours"]
        retained = (us + foreign) * spec["retained_hours"]
        slots = min(cap, (field - retained) // hours_unit)
        new_us = min(ask_us, slots, spec["us_sam"] - us)
        new_ex = min(ask_ex, slots - new_us, spec["export_sam"] - foreign)
        us += new_us
        foreign += new_ex
        caps.append({
            "year": year, "new_us": new_us, "new_export": new_ex,
            "qualified_physical_work": qualified, "requested_us": ask_us, "requested_export": ask_ex,
            "physical_package_cap": cap, "field_hours_max": field,
            "field_hours_worked": retained + (new_us + new_ex) * hours_unit,
        })
        assert 0 <= new_us + new_ex <= cap and caps[-1]["field_hours_worked"] <= field

    term = {**P, "first_year": first, "working_capital_fraction_of_revenue": 0}
    for record, c in zip(simulate(term, spec, case, [r["new_us"] for r in caps], [r["new_export"] for r in caps]), caps,
                         strict=True):
        install = spec["price"] * case["price_multiplier"] * (c["new_us"] + c["new_export"] * spec["export_price_fraction"])
        manual = spec["robot_labor"] if c["qualified_physical_work"] else spec["manual_labor"]
        build = (case["cost_multiplier"] * (spec["materials"] + manual) * (c["new_us"] + c["new_export"]))
        other = record["variable_cash_cost"] + record["fixed_cash_opex"] + record["ongoing_cash_capex"]
        hold = record["revenue_us"] + record["revenue_non_us"]
        yield {
            **c, "us_active": record["us_active_end"], "foreign_active": record["non_us_active_end"],
            "accepted_site_or_program_install_receipts": round(install), "retained_agreement_receipts": hold,
            "site_package_materials_and_physical_labor": round(build), "retained_and_fixed_opex_and_capex": other,
            "receipts": round(install + hold), "total_cost_before_working_capital": round(build + other),
        }


def operator_orders(spec, case, first, target):
    pace = spec["central_new"]
    if target:
        elapsed = END - first + 1
        retained = sum(n * (1 - case["churn"])**(elapsed-i) for i, n in enumerate(pace[:elapsed], 1))
        return [ceil(n * target / retained) for n in pace]
    return [round(n * case["new_account_multiplier"]) for n in pace]


def service(spec, case, first, orders, high, on_demand):
    active = 0
    annual_rate = spec["open_hours"] * spec["requests_per_hour"] * case["demand_multiplier"]
    participation = spec["public_share_high"] if high else 0
    private_rate = spec["private_rate"] * case["price_multiplier"]
    for age, ordered in enumerate(orders):
        year = first + age
        robots = year >= case["robots"]
        shift = spec["roster"]
        target = spec["scheduled_share_of_requests_served"]
        if on_demand:
            args = (spec["requests_per_hour"]*case["demand_multiplier"], 40, .92 if high else .91, .97, .985, .91)
            shift = operations.threshold(*args)
            target = operations.on_time(*args, shift)
        cap = spec["qualified"] if robots else spec["manual"]
        retained = round(active * (1 - case["churn"]))
        opened = min(ordered, cap, spec["ushubs"] - retained)
        end = retained + opened
        exposure = (active + end) / 2
        active = end
        attempted = floor(exposure * annual_rate)
        completed = floor(attempted * target)
        public = round(completed * participation)
        private = completed - public
        annual = exposure * spec["annual_availability_fee"] * case["price_multiplier"]
        receipts = annual + private * private_rate + public * spec["public_rate"]
        stand_by = exposure * shift * spec["annual_roster_cost"]
        staff = exposure * spec["annual_site_and_staff_qualified" if robots else "annual_site_and_staff_manual"]
        if on_demand and not robots:
            stand_by *= 817000 / 670000
        variable = completed * spec["marginal_completed"]
        # Downstream recovery expense for some unmet requests remains an operator cost.
        variable += (attempted - completed) * .30 * 95
        overhead = spec["fixed_start"] * 1.048**age
        fixed_pre_multiplier = stand_by + staff + variable + overhead
        maint = case["cost_multiplier"] * fixed_pre_multiplier
        initial = opened * spec["field_deposit"] * case["cost_multiplier"]
        yield {
            "year": year, "qualified_physical_work": robots, "new_programs_requested": ordered, "qualified_open_cap": cap,
            "programs_opened": opened, "programs_year_end": active, "leased_tail_slots_end": shift * active,
            "original_requests": attempted, "qualified_or_scheduled_completed_pickups": completed,
            "privately_financed_pickups": private, "publicly_financed_pickups": public,
            "public_pickup_receipts": round(public * spec["public_rate"]),
            "private_pickup_receipts": round(private * private_rate), "site_availability_receipts": round(annual),
            "leased_tail_and_reserved_staff_cost_before_multiplier": round(stand_by),
            "assigned_access_staff_before_multiplier": round(staff),
            "trip_and_recovery_before_multiplier": round(variable), "new_field_capital": round(initial),
            "receipts": round(receipts), "total_cost_before_working_capital": round(maint + initial),
            "cost_per_pickup_before_growth": round(maint / completed, 2) if completed else "",
        }


def summarize(rows, pre):
    y = next((row for row in rows if row["year"] == END), {})
    early = next((r["not_yet_payable_cash"] for r in pre if r["year"] == END), 0)
    return {
        "receipts_2036": y.get("receipts", 0), "cost_2036": y.get("total_cost_before_working_capital", 0) + early,
        "cash_2036": y.get("net_cash", 0) - early, "peak_external_capital": rows[-1]["peak_external_capital"],
        "ten_paid_year_npv_at_2027": rows[-1]["npv_at_2027"],
    }


def business():
    keys = ("supplier_market", "operator_market", "supplier_summary", "operator_summary", "supplier_cash", "operator_cash",
            "supplier_development", "operator_development")
    results = {key: [] for key in keys}
    for name, spec in P["suppliers"].items():
        values = ("unit", "annual_us_tam", "us_sam", "export_sam", "price", "annual_us_fee", "initial_investment")
        results["supplier_market"].append({
            "offer": name, **{k: spec[k] for k in values},
            "annual_us_new_installation_tam": spec["annual_us_tam"] * spec["price"],
            "annual_us_active_stock_support_tam": spec["us_sam"] * spec["annual_us_fee"],
        })
        for label, case in P["cases"].items():
            ids = {"offer": name, "case": label}
            target = spec["series_target"] if label.startswith("series_") else None
            first = spec["first"][label]
            demand = plan_account_sales(spec, case, END - first + 1, active_target=target)
            early = preopen(first, spec["initial_investment"] * case["cost_multiplier"])
            cash = list(dated_cash(supply(spec, case, first, demand), early))
            y = next((r for r in cash if r["year"] == END), {})
            results["supplier_summary"].append({
                **ids, "first_payable": first, "us_active_2036": y.get("us_active", 0),
                "foreign_active_2036": y.get("foreign_active", 0), **summarize(cash, early),
                "series_planned_target": target or "", "gap_to_target": max(0, target - y.get("us_active", 0)) if target else "",
            })
            results["supplier_cash"].extend({**ids, **r} for r in cash)
            results["supplier_development"].extend({**ids, **r} for r in early)
    for name, spec in P["operators"].items():
        us = spec["ushubs"]
        rate = spec["scheduled_share_of_requests_served"]
        possible = round(spec["open_hours"] * spec["requests_per_hour"] * rate * us)
        results["operator_market"].append({
            "offer": name, "unit": spec["unit"], "us_candidate_clusters": us,
            "later_compatible_nonus_clusters": spec["exporthubs"], "annual_addressable_us_party_pickups": possible,
            "private_party_price": spec["private_rate"], "annual_lump_sum_access_price": spec["annual_availability_fee"],
            "us_market_gross_price_ceiling": possible * spec["private_rate"] + us * spec["annual_availability_fee"],
        })
        for label, case in P["cases"].items():
            ids = {"offer": name, "case": label}
            high = label.startswith("series_")
            first = spec["first"][label]
            target = spec["series_target"] if high else None
            plan = operator_orders(spec, case, first, target)
            early = preopen(first, spec["investment"] * case["cost_multiplier"])
            cash = list(dated_cash(service(spec, case, first, plan, high, "five_minute" in name), early))
            y = next((r for r in cash if r["year"] == END), {})
            results["operator_summary"].append({
                **ids, "first_payable": first, "us_active_2036": y.get("programs_year_end", 0),
                "lease_slots_2036": y.get("leased_tail_slots_end", 0),
                "party_pickup_count_2036": y.get("qualified_or_scheduled_completed_pickups", 0),
                "cost_per_pickup_before_growth_2036": y.get("cost_per_pickup_before_growth", ""),
                **summarize(cash, early), "series_planned_target": target or "",
                "gap_to_target": max(0, target - y.get("programs_year_end", 0)) if target else "",
            })
            results["operator_cash"].extend({**ids, **r} for r in cash)
            results["operator_development"].extend({**ids, **r} for r in early)
    return results


def lead_allocation(data):
    leader = {(r["offer"], r["case"]): r for r in data["supplier_summary"]}
    classes = (
        ("integrated_bespoke_residential_roof", "rooftops_on_occupied_residences", (.25, .16, .91)),
        ("business_roof_approved_refit_and_upgrade", "rooftops_on_businesses", (.27, .20, .93)),
        ("at_grade_on_property_access_module", "ordinary_on_property_grade_pads", (.26, .35, .83)),
        ("shared_access_and_scheduled_transfer_terminal", "ordinary_shared_terminals", (.51, .55, .89)),
    )
    for idx, reach in enumerate(adoption.reach()):
        case = reach["case"]
        for offer, design, rate in classes:
            retained = leader[offer, case]["us_active_2036"]
            possible = floor(retained * rate[idx])
            assert possible <= reach[design]
            yield {
                "case": case, "facility_type": design, "national_ordinary_recurring_estimate": reach[design],
                "lead_retained_supported_structure_packages": retained,
                "modeled_fraction_distinct_and_ordinary_recurring": rate[idx],
                "lead_count_in_national_recurring_scope": possible,
                "remainder_from_other_suppliers_or_existing_sites": reach[design] - possible,
            }


def series_financing():
    cases = ("qualified_shared_dispatch", "physical_robotics_delayed", "clustered_demand_and_long_cycle")
    clusters = list(operations.series_cluster_economics())
    for case in cases:
        subset = [r for r in clusters if r["scenario"] == case]
        requests = sum(r["annual_original_on_demand_requests"] for r in subset)
        succeeded = sum(r["annual_modeled_on_time_pickups"] for r in subset)
        public = round(.65 * succeeded)
        fare_private = (succeeded-public) * 625
        # Accessible ground recovery for estimated 30% of untimely requests.
        recovery = round(.30 * (requests-succeeded) * 95)
        cost = sum(r["annual_interim_service_cost"] for r in subset) + recovery
        yield {
            "case": case, "attempted_eligible_requests": requests, "modeled_on_time_party_pickups": succeeded,
            "reserved_leased_aircraft_positions": sum(r["allocated_tail_roster"] for r in subset),
            "annual_operating_and_recovery_cash": cost, "funded_zero_fare_pickups_assumed": public,
            "private_pickup_receipts_if_625_party_charge": fare_private, "funded_rate_assumed": 710,
            "annual_public_pickup_spend_at_710": 710 * public,
            "shortfall_at_assumed_funded_pickup_rate": max(0, cost - fare_private - 710 * public),
            "public_rate_to_cover_joint_operation_exclusive_of_major_site_capital": round((cost-fare_private)/public, 2),
        }


def validation_budget():
    sizes = (
        ("two independent authorities and third-party program scope", 2, 510000),
        ("structural, approach and customer access screens for 20 candidate sites", 20, 85000),
        ("six sites fully instrumented in an approved existing regime", 6, 260000),
        ("seasonal weather and request replay on real staged capacity", 4, 345000),
        ("independent building, aviation release and qualification review", 2, 620000),
        ("public evidence, matched ride cohort, evacuation and contingency exercises", 2, 280000),
    )
    for label, quantity, unit in sizes:
        yield {"workstream": label, "units": quantity, "unit_cost": unit, "total_constant_2026_usd": quantity*unit}


def above(dossier, table):
    path = next(HERE.parent.glob(f"{dossier}-*")) / table
    with path.open() as source:
        return {int(r["year"]): r for r in DictReader(source)}


def evidence_groups():
    sites, pickups, request, scheduled = acceptance.example_inputs()
    _, active, *_ = acceptance.scope(sites, pickups)
    for name, rows in (("on_demand_only", request), ("scheduled_only", scheduled)):
        observed, on_time = acceptance.evaluate_requests(rows, active)
        yield from ({"fixture": name, **r} for r in acceptance.market_class_rows(active, observed, on_time))


def main():
    e113 = above("E-113", "projections/series_access_backcast.csv")
    e114 = above("E-114", "projections/series_rollout_and_short_fleet_link.csv")
    financial = business()
    tables = {
        "approved_forecast": list(adoption.forecast()), "access_reach": list(adoption.reach()),
        "footprint_and_static_load_screens": list(operations.geometry()), "five_minute_reach": list(operations.reach()),
        "roster_and_availability": list(operations.source_and_stress_pools()),
        "national_roof_service_backcast": list(adoption.series_backcast(e113, e114)),
        "cluster_program_economics": list(operations.series_cluster_economics()),
        "national_service_financing": list(series_financing()),
        "matched_access_times": list(operations.matched_access_examples()), "validation_budget": list(validation_budget()),
        "primary_scope_fixtures": [{"fixture": k, **v} for k, v in acceptance.examples().items()],
        "alternate_access_fixtures": [{"fixture": k, **v} for k, v in acceptance.alternate_examples().items()],
        "market_and_premise_fixture_detail": list(evidence_groups()),
        "same_scope_facility_gap": list(lead_allocation(financial)),
        **financial,
    }
    for name, rows in tables.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)


if __name__ == "__main__":
    main()
