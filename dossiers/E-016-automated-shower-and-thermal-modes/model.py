"""Replay E-016 study, active scope, production, and offer-level cash in real 2026 dollars."""
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import field

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TERMS = json.loads((HERE / "assumptions.json").read_text())


def qualified_capacity(offer, case, start, demand):
    retained_us = retained_export = previously_expanded_slots = 0
    for year, (requested_us, requested_export) in enumerate(zip(*demand, strict=True), start):
        opening_volume = retained_us + retained_export
        retained_us = round(retained_us * (1 - case["churn"]))
        retained_export = round(retained_export * (1 - case["churn"]))
        robot = year >= case["robot_year"]
        factory_starts = offer["factory_robot_starts"] if robot else offer["factory_manual_starts"]
        site_hours = offer["field_scaled_site_hours"] if robot else offer["field_manual_site_hours"]
        hours_per_unit = offer["field_person_hours"] - (offer["field_robot_supported_hours_saved"] if robot else 0)
        usable_factory_units = floor(factory_starts * case["yield_rate"])
        warranty_units = ceil(opening_volume * offer["warranty_unit_rate"])
        available = max(0, min(usable_factory_units - warranty_units, floor(site_hours / hours_per_unit)))
        domestic = min(available, requested_us, offer["us_sam"] - retained_us)
        export = min(available - domestic, requested_export, offer["export_sam"] - retained_export)
        retained_us += domestic
        retained_export += export
        site_used = (domestic + export) * hours_per_unit
        produced = domestic + export + warranty_units
        gross_starts = ceil(produced / case["yield_rate"])
        new_slots = max(0, gross_starts - offer["factory_manual_starts"] - previously_expanded_slots)
        previously_expanded_slots += new_slots
        assert gross_starts <= factory_starts and site_used <= site_hours
        yield {
            "year": year, "qualified_robotic_work_available": robot, "requested_us": requested_us,
            "requested_export": requested_export, "accepted_us": domestic, "accepted_export": export,
            "factory_starts_limit": factory_starts, "actual_factory_starts": gross_starts,
            "service_inventory_units_reserved": warranty_units, "actual_all_qualified_units": produced,
            "available_qualified_site_hours": site_hours, "actual_required_site_hours": round(site_used, 2),
            "charged_incremental_tooling_slots": new_slots
        }


def offer_cash(offer, case, start, capacity):
    new_us = [row["accepted_us"] for row in capacity]
    new_export = [row["accepted_export"] for row in capacity]
    recurring = simulate({**TERMS, "first_year": start}, offer, case, new_us, new_export)
    cost_multiplier = case["cost_multiplier"]
    cumulative = npv = -offer["initial_investment"] * cost_multiplier
    peak = -cumulative
    prior_equipment_working_capital = 0
    for sales, row in zip(recurring, capacity, strict=True):
        sold = row["accepted_us"] + row["accepted_export"] * offer["export_price_fraction"]
        equipment = offer["sale"] * sold * case["price_multiplier"]
        labor = offer["factory_robot_labor"] if row["qualified_robotic_work_available"] else offer["factory_manual_labor"]
        factory = (
            row["actual_factory_starts"] * (offer["materials"] + labor)
            + row["actual_all_qualified_units"] * offer["freight"]
        ) * cost_multiplier
        site = row["actual_required_site_hours"] * offer["field_manual_hour_cost"] * cost_multiplier
        tooling = row["charged_incremental_tooling_slots"] * offer["capex_per_incremental_line_slot"] * cost_multiplier
        equipment_wc = equipment * TERMS["working_capital_fraction_of_revenue"]
        cash = sales["cash_flow_before_tax_debt"] + equipment - factory - site - tooling
        cash -= equipment_wc - prior_equipment_working_capital
        prior_equipment_working_capital = equipment_wc
        cumulative += cash
        npv += cash / (1 + TERMS["discount_rate"]) ** sales["operating_year"]
        peak = max(peak, -cumulative)
        yield {
            **sales, "equipment_and_commissioning_receipts": round(equipment),
            "factory_and_freight_spend": round(factory), "site_labor_cost": round(site),
            "qualified_tooling_capex": round(tooling),
            "ending_working_capital": sales["ending_working_capital"] + round(equipment_wc),
            "cash_flow_before_tax_debt": round(cash), "cumulative_cash_including_year_zero": round(cumulative),
            "peak_cash_deficit": round(peak), "npv_including_year_zero": round(npv)
        }


def finances():
    output = {"market_terms": [], "cash_summary": [], "annual_cash": [], "production_and_site_hours": []}
    offer_terms = (
        "unit annual_us_tam us_sam export_sam sale annual_us_fee materials factory_manual_labor factory_robot_labor "
        "freight field_person_hours field_manual_hour_cost field_robot_supported_hours_saved annual_account_cost"
    ).split()
    for offer_id, offer in TERMS["offers"].items():
        output["market_terms"].append({
            "offer": offer_id, **{k: offer[k] for k in offer_terms},
            "us_annual_full_list_tam": offer["annual_us_tam"] * (offer["sale"] + offer["annual_us_fee"])
        })
        for case_id, case in TERMS["cases"].items():
            start = offer["opening"] + case["delay"]
            elapsed = TERMS["reference_year"] - start + 1
            target = offer["target_high_us"] if case_id == "series_high" else None
            ramp = plan_account_sales(offer, case, elapsed, active_target=target)
            capacity = list(qualified_capacity(offer, case, start, ramp))
            flows = list(offer_cash(offer, case, start, capacity))
            identity = {"offer": offer_id, "case": case_id}
            output["annual_cash"].extend({**identity, **row} for row in flows)
            output["production_and_site_hours"].extend({**identity, **row} for row in capacity)
            y = flows[elapsed - 1]
            cash_cost = sum(y[k] for k in (
                "variable_cash_cost", "fixed_cash_opex", "ongoing_cash_capex",
                "factory_and_freight_spend", "site_labor_cost", "qualified_tooling_capex"
            ))
            output["cash_summary"].append({
                **identity, "first_paid_year": start, "paid_active_us_2036": y["us_active_end"],
                "paid_active_export_2036": y["non_us_active_end"],
                "2036_receipts_global": y["equipment_and_commissioning_receipts"] + y["revenue_us"] + y["revenue_non_us"],
                "2036_cash_costs_before_working_capital": cash_cost,
                "2036_net_global_cash_before_financing_and_tax": y["cash_flow_before_tax_debt"],
                "peak_financing": flows[-1]["peak_cash_deficit"], "ten_year_npv": flows[-1]["npv_including_year_zero"],
                "series_high_active_target": target or "",
                "unfilled_target": max(0, target - y["us_active_end"]) if target else ""
            })
    return output


def supplier_coverage(homes, sums):
    qualification = {
        "base": (.37, .51, .32, .20),
        "central": (.69, .78, .66, .18),
        "series_high": (.84, .90, .82, .16),
    }
    for home in homes:
        case = home["case"]
        retrofit_rate, pod_rate, dry_rate, overlap = qualification[case]
        paid = {row["offer"]: row["paid_active_us_2036"] for row in sums if row["case"] == case}
        retrofit = floor(retrofit_rate * paid["automatic_water_and_humid_retrofit"] / 1.075)
        pod = floor(pod_rate * paid["integrated_manufactured_wet_pod"] / 1.075)
        dry = floor(dry_rate * paid["same_shell_automatic_humid_and_dry"] / 1.075)
        unique = retrofit + floor((pod + dry) * (1 - overlap))
        total = home["combined_ordinary_automatic_and_humid"]
        dry_total = home["same_shower_with_automatic_water_and_separate_humid_and_dry_modes"]
        distinct_dry = dry
        assert unique <= total and distinct_dry <= dry_total, (case, unique, total, distinct_dry, dry_total)
        yield {
            "case": case, "target_combined_homes": total, "lead_qualified_retrofit_homes": retrofit,
            "lead_qualified_pod_homes_before_cross_offer_overlap": pod,
            "lead_qualified_dry_homes_before_cross_offer_overlap": dry,
            "distinct_combined_homes_from_all_lead_offers": unique,
            "additional_independently_qualified_homes_needed": total - unique,
            "full_dry_qualified_homes_target": dry_total, "distinct_lead_dry_homes": distinct_dry,
            "additional_dry_qualified_homes_needed": dry_total - distinct_dry
        }


def main():
    homes, tenure = adoption.households()
    finance = finances()
    tables = {
        "approved_forecast": list(adoption.approved_forecast()), "household_adoption": homes,
        "tenure_parameters": tenure, "high_installation_backcast": list(adoption.high_installation_ramp(homes)),
        "system_resource_sensitivities": list(adoption.engineering_sensitivities(homes)),
        "cadence_and_sample_sensitivity": list(adoption.cadence_sensitivity()),
        "original_study_budgets": list(adoption.trial_budget()),
        "provider_reach": list(supplier_coverage(homes, finance["cash_summary"])),
        "original_field_study_examples": [{"case": key, **value} for key, value in field.examples().items()],
        "original_cohort_denominators": list(field.original_cohort_denominators()),
        **finance
    }
    for branch, cases in acceptance.examples().items():
        tables[f"original_{branch}_event_examples"] = [
            {"case": key, **(value if isinstance(value, dict) else {"passed": value})} for key, value in cases.items()
        ]
    for name, rows in tables.items():
        write_rows(HERE / "projections" / f"{name}.csv", rows)


if __name__ == "__main__":
    main()
