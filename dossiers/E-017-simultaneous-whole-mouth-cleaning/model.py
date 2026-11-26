"""Replay E-017 fit, physical capacity and ten-year offer finance."""
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import clinical
import field

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TERMS = json.loads((HERE / "assumptions.json").read_text())


def admit(offer, case, start, demand):
    domestic = international = expanded = 0
    retention = 1 - case["churn"]
    product_yield = case["yield_rate"]
    heads_each = offer["annual_dedicated_heads"]
    for year, (ask_us, ask_export) in enumerate(zip(*demand, strict=True), start):
        opening = domestic + international
        domestic, international = round(domestic * retention), round(international * retention)
        stable = domestic + international
        robotics = year >= case["robot_year"]
        handle_cap, head_start_cap, review_cap = offer["robot_ready_caps" if robotics else "manual_caps"]
        handle_spares = ceil(opening * offer["warranty_rate"])
        head_spares = ceil(stable*heads_each)
        base_review_minutes = ceil(stable*offer["refits_per_active"]*offer["review_minutes"])
        new_minutes = offer["fit_review_share"]*offer["review_minutes"]
        # One new dedicated contact head and half-year equivalent refills per new account.
        heads_per_new = 1 + heads_each / 2
        units = max(0, min(
            floor(handle_cap*product_yield)-handle_spares,
            floor((floor(head_start_cap*product_yield)-head_spares)/heads_per_new),
            floor((review_cap*60-base_review_minutes)/new_minutes)
        ))
        placed_us = min(ask_us, units, offer["us_sam"]-domestic)
        placed_export = min(ask_export, units-placed_us, offer["export_sam"]-international)
        placed = placed_us + placed_export
        handle_starts = ceil((placed+handle_spares)/product_yield)
        heads = head_spares + ceil(placed*heads_per_new)
        head_starts = ceil(heads/product_yield)
        minutes = base_review_minutes + ceil(placed*new_minutes)
        assert handle_starts <= handle_cap and head_starts <= head_start_cap and minutes <= review_cap*60
        extra = max(0, handle_starts - offer["manual_caps"][0] - expanded)
        expanded += extra
        domestic += placed_us
        international += placed_export
        yield {
            "year": year, "independently_qualified_robotics": robotics, "requested_us": ask_us, "requested_export": ask_export,
            "commissioned_us": placed_us, "commissioned_export": placed_export, "gross_handle_starts": handle_starts,
            "gross_head_starts": head_starts, "dedicated_head_units_and_refills": heads, "handle_warranty_reserves": handle_spares,
            "qualified_review_minutes": minutes, "handle_start_limit": handle_cap, "head_start_limit": head_start_cap,
            "review_minute_limit": review_cap*60, "additional_handle_line_slots": extra
        }


def monetize(offer, case, start, deliveries):
    annual_service = simulate(
        {**TERMS, "first_year": start}, offer, case,
        [r["commissioned_us"] for r in deliveries], [r["commissioned_export"] for r in deliveries]
    )
    w = case["cost_multiplier"]
    cumulative = npv = -offer["initial_investment"]*w
    peak = -cumulative
    prior_wc = 0
    for annual, delivery in zip(annual_service, deliveries, strict=True):
        new = delivery["commissioned_us"] + delivery["commissioned_export"]
        paid_kits = delivery["commissioned_us"] + delivery["commissioned_export"]*offer["export_price_fraction"]
        equipment = paid_kits*offer["kit_price"]*case["price_multiplier"]
        labor = offer["robotic_per_start"] if delivery["independently_qualified_robotics"] else offer["conventional_per_start"]
        factory = (
            (offer["materials"]+labor)*delivery["gross_handle_starts"]
            + (new+delivery["handle_warranty_reserves"])*offer["freight"]
            + offer["head_cost"]*delivery["gross_head_starts"]
        ) * w
        reviews = delivery["qualified_review_minutes"]/60*offer["per_review_hour"]*w
        tooling = delivery["additional_handle_line_slots"]*offer["incremental_handle_tooling_per_slot"]*w
        wc = equipment*TERMS["working_capital_fraction_of_revenue"]
        net = annual["cash_flow_before_tax_debt"] + equipment - factory - reviews - tooling - (wc-prior_wc)
        prior_wc = wc
        cumulative += net
        npv += net/(1+TERMS["discount_rate"])**annual["operating_year"]
        peak = max(peak,-cumulative)
        yield {
            **annual, "equipment_sales_and_refit_activation": round(equipment), "factory_freight_and_heads": round(factory),
            "fitting_and_review_cash_cost": round(reviews), "incremental_handle_tooling": round(tooling),
            "ending_working_capital": annual["ending_working_capital"]+round(wc), "cash_flow_before_tax_debt": round(net),
            "cumulative_cash_including_year_zero": round(cumulative), "peak_cash_deficit": round(peak),
            "npv_including_year_zero": round(npv)
        }


def finances():
    market, capacities, annual, summaries = [], [], [], []
    market_fields = (
        "unit annual_us_tam us_sam export_sam kit_price annual_us_fee materials conventional_per_start robotic_per_start "
        "freight head_cost annual_dedicated_heads fit_review_share review_minutes per_review_hour annual_account_cost"
    ).split()
    for offer_id, offer in TERMS["offers"].items():
        market.append({
            "offer": offer_id, **{k:offer[k] for k in market_fields},
            "first_year_us_list_tam": offer["annual_us_tam"]*(offer["kit_price"]+offer["annual_us_fee"])
        })
        for name, case in TERMS["cases"].items():
            first = offer["first_year"] + case["delay"]
            horizon = TERMS["reference_year"] - first + 1
            target = offer["target_high_us"] if name=="series_high" else None
            ramp = plan_account_sales(offer,case,horizon,active_target=target)
            cap = list(admit(offer,case,first,ramp))
            cash = list(monetize(offer,case,first,cap))
            tags = {"offer": offer_id, "case": name}
            capacities.extend({**tags, **row} for row in cap)
            annual.extend({**tags, **row} for row in cash)
            selected = cash[horizon-1]
            spend_fields = (
                "variable_cash_cost", "fixed_cash_opex", "ongoing_cash_capex", "factory_freight_and_heads",
                "fitting_and_review_cash_cost", "incremental_handle_tooling"
            )
            summaries.append({
                **tags, "opening": first, "active_paid_us_people_2036": selected["us_active_end"],
                "active_paid_export_people_2036": selected["non_us_active_end"],
                "global_receipts_2036": selected["revenue_us"]+selected["revenue_non_us"]+selected["equipment_sales_and_refit_activation"],
                "global_cash_cost_before_working_capital_2036": sum(selected[k] for k in spend_fields),
                "global_net_cash_2036": selected["cash_flow_before_tax_debt"],
                "peak_financing": cash[-1]["peak_cash_deficit"], "ten_year_npv": cash[-1]["npv_including_year_zero"],
                "lead_series_high_2036_target": target or "",
                "unfilled_target": max(0,target-selected["us_active_end"]) if target else ""
            })
    return {"market_terms":market, "qualified_capacity":capacities, "annual_cash":annual, "cash_summary":summaries}


def provider_coverage(homes, summaries):
    provider_rates = {
        "base": (.46, .46, .095, .12),
        "central": (.68, .73, .23, .17),
        "series_high": (.87, .87, .42, .23)
    }
    for row in homes:
        case = row["case"]
        trials, dock, support, overlap = provider_rates[case]
        active = {r["offer"]:r["active_paid_us_people_2036"] for r in summaries if r["case"] == case}
        names = "standard_fit_concurrent_tray", "individual_fit_concurrent_dock", "provider_supported_personal_scope"
        lead_qualified_people = [floor(active[name]*rate) for name,rate in zip(names,(trials,dock,support),strict=True)]
        # Overlap represents people appearing in multiple paid commercial channels.
        deduped = floor(lead_qualified_people[0]+(1-overlap)*sum(lead_qualified_people[1:]))
        needed = row["active_concurrent_personal_fits"]
        assert deduped<=needed,(case,deduped,needed)
        lead_homes = floor(deduped*row["concurrent_full_homes"]/needed)
        yield {
            "case":case, "active_homes_target": row["concurrent_full_homes"],
            "active_personal_fittings_target":needed, "standard_fit_qualified_people":lead_qualified_people[0],
            "custom_docked_qualified_people_before_deduplication":lead_qualified_people[1],
            "provider_supported_qualified_people_before_deduplication":lead_qualified_people[2],
            "lead_unique_people_with_concurrent_scope": deduped, "lead_distinct_concurrent_homes":lead_homes,
            "scope_gap_in_occupied_homes":row["concurrent_full_homes"]-lead_homes
        }


def main():
    homes, detail = adoption.households()
    finances_by_table=finances()
    example_sets = {
        "synthetic_physical_cases": acceptance.examples(), "synthetic_clinical_cases": clinical.examples(),
        "original_paid_study_cases":field.scenarios()
    }
    output = {
        "approved_forecast":list(adoption.approved_forecast()), "active_home_adoption":homes, "fit_and_use_inputs":detail,
        "series_high_production_and_fits":list(adoption.backcast(homes)), "clinical_sample_sensitivity":list(adoption.study_size()),
        "operating_burden":list(adoption.use_burden()), "independent_validation_budget":list(adoption.validation_budget()),
        "contracted_access_program": list(adoption.access_program()),
        "qualified_provider_coverage":list(provider_coverage(homes,finances_by_table["cash_summary"])), **finances_by_table
    }
    for name, rows in example_sets.items():
        output[name] = [{"case":key,**value} for key,value in rows.items()]
    for name, rows in output.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__ == "__main__":
    main()
