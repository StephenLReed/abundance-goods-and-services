"""Replay E-018 original scope, reach, and ten paid years per offer and scenario."""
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


def qualified_supply(o, case, first, ramp):
    domestic = export = extra_capacity = 0
    yld = case["yield_rate"]
    for year, (ask_us, ask_export) in enumerate(zip(*ramp, strict=True), first):
        opening = domestic + export
        domestic = round(domestic*(1-case["churn"]))
        export = round(export*(1-case["churn"]))
        retained = domestic+export
        automation = year >= case["robot_year"]
        limits = o["qualified_capacity"] if automation else o["manual_capacity"]
        hardware_limit, resupply_limit, support_limit = limits
        spares = ceil(opening*o["warranty"])
        ongoing_boxes = ceil(retained*o["resupply_boxes_year"])
        ongoing_hours = retained*o["support_hours_per_retained"]
        new_boxes = 1+o["resupply_boxes_year"]/2
        available = max(0, min(
            floor(hardware_limit*yld)-spares,
            floor((floor(resupply_limit*yld)-ongoing_boxes)/new_boxes),
            floor((support_limit-ongoing_hours)/o["support_hours_per_new"])
        ))
        new_us = min(ask_us, available, o["us_sam"]-domestic)
        new_export = min(ask_export, available-new_us, o["export_sam"]-export)
        total = new_us+new_export
        starts = ceil((total+spares)/yld)
        boxes = ceil((ongoing_boxes+ceil(total*new_boxes))/yld)
        hours = ongoing_hours+total*o["support_hours_per_new"]
        assert starts <= hardware_limit and boxes <= resupply_limit and hours <= support_limit
        new_slots = max(0, starts-o["manual_capacity"][0]-extra_capacity)
        extra_capacity += new_slots
        domestic += new_us
        export += new_export
        yield {
            "year":year, "physical_automation_qualified":automation, "requested_us":ask_us, "requested_export":ask_export,
            "accepted_us":new_us, "accepted_export":new_export, "qualified_appliance_start_limit":hardware_limit,
            "gross_appliance_starts":starts, "qualified_box_start_limit":resupply_limit, "gross_supply_box_starts":boxes,
            "support_hours_limit":support_limit, "used_paid_support_hours":round(hours,4), "reserved_service_units":spares,
            "extra_tooling_slots":new_slots
        }


def cash_schedule(o, case, first, capacity):
    service = simulate({**TERMS, "first_year":first}, o, case,
                       [r["accepted_us"] for r in capacity], [r["accepted_export"] for r in capacity])
    cost_multiplier = case["cost_multiplier"]
    cumulative = npv = -o["initial_investment"]*cost_multiplier
    peak = -cumulative
    prior_wc = 0
    for row, cap in zip(service, capacity, strict=True):
        local, export = cap["accepted_us"], cap["accepted_export"]
        equipment = (local+export*o["export_price_fraction"])*o["sale"]*case["price_multiplier"]
        assembly = o["robotic"] if cap["physical_automation_qualified"] else o["conventional"]
        unit_cash = ((o["materials"]+assembly)*cap["gross_appliance_starts"]
                     + (local+export+cap["reserved_service_units"])*o["freight"])*cost_multiplier
        boxes = o["cost_per_resupply_box"]*cap["gross_supply_box_starts"]*cost_multiplier
        support = cap["used_paid_support_hours"]*o["support_hour_cost"]*cost_multiplier
        tooling = cap["extra_tooling_slots"]*o["automation_tooling_per_added_unit"]*cost_multiplier
        wc = equipment*TERMS["working_capital_fraction_of_revenue"]
        net = row["cash_flow_before_tax_debt"]+equipment-unit_cash-boxes-support-tooling-(wc-prior_wc)
        prior_wc = wc
        cumulative += net
        npv += net/(1+TERMS["discount_rate"])**row["operating_year"]
        peak = max(peak,-cumulative)
        yield {
            **row, "equipment_receipts":round(equipment), "physical_equipment_and_freight":round(unit_cash),
            "resupply_products":round(boxes), "qualified_support_labor":round(support), "incremental_line_capex":round(tooling),
            "ending_working_capital":row["ending_working_capital"]+round(wc), "cash_flow_before_tax_debt":round(net),
            "cumulative_cash_including_year_zero":round(cumulative), "peak_cash_deficit":round(peak), "npv_including_year_zero":round(npv)
        }


def finances():
    all_cash, all_cap, summaries, markets = [], [], [], []
    fields = (
        "annual_us_tam us_sam export_sam sale annual_us_fee materials conventional robotic freight "
        "resupply_boxes_year cost_per_resupply_box support_hours_per_new support_hours_per_retained support_hour_cost"
    ).split()
    for offer, terms in TERMS["offers"].items():
        markets.append({"offer":offer, **{key:terms[key] for key in fields},
                        "first_year_us_addressable_list":terms["annual_us_tam"]*(terms["sale"]+terms["annual_us_fee"])})
        for scenario, case in TERMS["cases"].items():
            first = terms["first_year"]+case["delay"]
            elapsed = TERMS["reference_year"]-first+1
            target = terms["high_paid_target"] if scenario=="series_high" else None
            ramp = plan_account_sales(terms,case,elapsed,active_target=target)
            capacity = list(qualified_supply(terms,case,first,ramp))
            cash = list(cash_schedule(terms,case,first,capacity))
            tags = {"offer":offer,"case":scenario}
            all_cash.extend({**tags, **row} for row in cash)
            all_cap.extend({**tags, **row} for row in capacity)
            y = cash[elapsed-1]
            costs = ("variable_cash_cost fixed_cash_opex ongoing_cash_capex physical_equipment_and_freight "
                     "resupply_products qualified_support_labor incremental_line_capex").split()
            summaries.append({
                **tags,"first_paid_year":first, "us_active_paid_accounts":y["us_active_end"], "export_active_paid_accounts":y["non_us_active_end"],
                "global_receipts_2036":sum(y[k] for k in ("revenue_us","revenue_non_us","equipment_receipts")),
                "global_cash_spend_2036_before_working_capital":sum(y[k] for k in costs),
                "global_net_cash_2036":y["cash_flow_before_tax_debt"], "peak_financing":cash[-1]["peak_cash_deficit"],
                "ten_year_npv":cash[-1]["npv_including_year_zero"], "lead_series_high_target":target or "",
                "unfilled_target":max(0,target-y["us_active_end"]) if target else ""
            })
    return {"annual_cash":all_cash,"qualified_capacity":all_cap,"offer_summary":summaries,"market_terms":markets}


def sector_gap(homes, summary):
    coeff = {
        "base": (.15,.24,.22,.13,.14,1.08),
        "central": (.39,.50,.58,.43,.19,1.11),
        "series_high": (.78,.82,.83,.74,.24,1.15)
    }
    for home in homes:
        case = home["case"]
        gravity, power, auto, hands, overlap, person_factor = coeff[case]
        active = {r["offer"]:r["us_active_paid_accounts"] for r in summary if r["case"]==case}
        g, p, a, h = (
            floor(active[offer]*rate/person_factor) for offer,rate in zip(
                ("regulated_gravity","powered_local_hold","verified_endpoint_and_adaptation","supervised_access_and_support"),
                (gravity,power,auto,hands),strict=True)
        )
        base = g+floor((p+a+h)*(1-overlap))
        # The adaptive scope also depends on the independent challenge battery.
        adaptive = round(a*.69)
        distinct_auto = a+floor(h*.42*(1-overlap))
        for scope,target,supply in (
            ("compact",home["active_qualified_compact_homes"],base),
            ("automatic_end",home["same_with_verified_automatic_end"],distinct_auto),
            ("stop_and_adaptation",home["same_with_verified_end_and_adaptation"],adaptive),
            ("supervised_hands_free",home["same_with_supervised_hands_free_qualification"],h)
        ):
            assert supply<=target,(case,scope,supply,target)
            yield {"case":case,"scope":scope,"active_target":target,"qualified_distinct_lead_homes":supply,
                   "remaining_provider_gap":target-supply}


def main():
    homes, detail = adoption.households()
    cases = acceptance.examples()
    offer = finances()
    outputs = {
        "approved_forecast":list(adoption.approved_forecast()), "household_adoption":homes,
        "eligible_household_inputs":detail, "high_supply_backcast":list(adoption.high_supply_ramp(homes)),
        "weighted_population_examples":list(adoption.weighted_use_examples()), "fixture_and_personal_burden":list(adoption.resource_sensitivity()),
        "study_budget":list(adoption.validation_budget()), "access_procurement":list(adoption.access_program()), "lead_scope_coverage":list(sector_gap(homes,offer["offer_summary"])),
        "original_paid_study_examples":[{"case":case, **row} for case,row in field.examples().items()], **offer
    }
    for branch, rows in cases.items():
        outputs[f"synthetic_{branch}_scope"] = [{"case":key, **row} for key,row in rows.items()]
    for name, rows in outputs.items():
        write_rows(HERE/"projections"/f"{name}.csv",rows)


if __name__ == "__main__":
    main()
