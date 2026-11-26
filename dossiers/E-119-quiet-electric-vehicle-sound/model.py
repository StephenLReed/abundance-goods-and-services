"""Reproduce E-119 sound comparisons, manufacturing requirements and cash forecasts."""

from csv import DictReader
import json
from math import ceil, floor
from pathlib import Path
import sys

import acoustics
import acceptance
import adoption

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE / "assumptions.json").read_text())
START, END = P["epoch"], 2036
RATE, WC = P["discount_rate"], P["working_capital_fraction_of_revenue"]


def preopen(first, investment):
    ramp = [year-START+3 for year in range(START,first)]
    return [
        {"year":yr,"preapproval_cash":round(investment*weight/sum(ramp)),"sales":0}
        for yr,weight in zip(range(START,first),ramp,strict=True)
    ]


def supply(spec,case,first,demand):
    active_us = active_ex = active_tooling = 0
    for year,(want_us,want_ex) in enumerate(zip(*demand,strict=True),first):
        automated = year >= case["robot_year"]
        resources = "qualified" if automated else "manual"
        max_input = spec[f"gross_{resources}"]
        max_field = spec[f"{resources}_field_hours"]
        initial_field = spec["install_after_hours"] if automated else spec["install_initial_hours"]
        active_us = round(active_us*(1-case["churn"]))
        active_ex = round(active_ex*(1-case["churn"]))
        work = (active_us+active_ex)*spec["field_retained_hours"]
        limit = max(0,min(floor(max_input*case["yield"]),floor((max_field-work)/initial_field)))
        us = min(want_us,limit,spec["us_sam"]-active_us)
        ex = min(want_ex,limit-us,spec["export_sam"]-active_ex)
        attempts = ceil((us+ex)/case["yield"])
        extra = max(0,attempts-spec["gross_manual"]-active_tooling)
        used = work+(us+ex)*initial_field
        active_us += us
        active_ex += ex
        active_tooling += extra
        assert attempts<=max_input and used <= max_field + 1e-8
        yield {
            "year":year,"independently_qualified_physical_automation":automated,"requested_us":want_us,"requested_foreign":want_ex,
            "new_us_qualified_deliveries":us,"new_foreign_qualified_deliveries":ex,"physical_input_starts":attempts,
            "plant_input_cap":max_input,"field_hours":round(used,2),"field_capacity_hours":max_field,"added_tooling_slots":extra,
        }


def commercial_flow(spec,case,first,limits,early):
    term = {**P,"first_year":first,"working_capital_fraction_of_revenue":0}
    home,foreign = ([r[k] for r in limits] for k in ("new_us_qualified_deliveries","new_foreign_qualified_deliveries"))
    balance = -sum(r["preapproval_cash"] for r in early)
    npv = -sum(r["preapproval_cash"]/(1+RATE)**(r["year"]-START) for r in early)
    earlier_wc,peak = 0,-balance
    for cap,y in zip(limits,simulate(term,spec,case,home,foreign),strict=True):
        setup = spec["price"]*case["price_multiplier"]*(
            cap["new_us_qualified_deliveries"]+cap["new_foreign_qualified_deliveries"]*spec["export_price_fraction"]
        )
        service = y["revenue_us"]+y["revenue_non_us"]
        k = case["cost_multiplier"]
        labor = spec["qualified_labor"] if cap["independently_qualified_physical_automation"] else spec["manual_labor"]
        manufacturing = cap["physical_input_starts"]*(spec["materials"]+labor)*k
        tooling = cap["added_tooling_slots"]*spec["tool_setup_each"]*k
        overhead = y["variable_cash_cost"]+y["fixed_cash_opex"]+y["ongoing_cash_capex"]
        receipts = setup+service
        cash_cost = manufacturing+tooling+overhead
        wc = receipts*WC
        cash = receipts-cash_cost-wc+earlier_wc
        earlier_wc = wc
        balance += cash
        npv += cash/(1+RATE)**(cap["year"]-START)
        peak = max(peak,-balance)
        yield {
            **cap,"us_active_end":y["us_active_end"],"foreign_active_end":y["non_us_active_end"],
            "setup_receipts":round(setup),"aftermarket_fee_receipts":service,
            "production_and_shop_cash":round(manufacturing),"plant_capacity_capex":round(tooling),
            "variable_and_fixed_opex_and_sustaining_cash":overhead,"receipts":round(receipts),"cash_cost_before_wc":round(cash_cost),
            "net_cash":round(cash),"cumulative_cash":round(balance),"financing_peak":round(peak),"npv_at_2027":round(npv),
        }


def finance():
    names = ("offer_market","offer_summary","ten_paid_years","preapproval_cash")
    book = {key:[] for key in names}
    for name,spec in P["offers"].items():
        descriptors = ("unit","price","annual_us_fee","annual_us_tam","us_sam","export_sam","initial_investment")
        book["offer_market"].append({
            "offer":name,**{k:spec[k] for k in descriptors},
            "us_annual_new_revenue_ceiling":round(spec["annual_us_tam"]*spec["price"]),
            "us_full_stock_recurring_fee_ceiling":round(spec["annual_us_fee"]*spec["us_sam"]),
        })
        for label,case in P["cases"].items():
            ids = {"offer":name,"case":label}
            first = spec["first"][label]
            target = spec["series_target"] if label.startswith("series_") else None
            demand = plan_account_sales(spec,case,END-first+1,active_target=target)
            early = preopen(first,spec["initial_investment"]*case["cost_multiplier"])
            limits = list(supply(spec,case,first,demand))
            cash = list(commercial_flow(spec,case,first,limits,early))
            y = next((r for r in cash if r["year"]==END),{})
            before = next((r["preapproval_cash"] for r in early if r["year"]==END),0)
            n = y.get("us_active_end",0)
            book["offer_summary"].append({
                **ids,"first_payable_year":first,"us_active_supported_2036":n,
                "new_us_this_calendar_year_2036":y.get("new_us_qualified_deliveries",0),
                "foreign_active_2036":y.get("foreign_active_end",0),"receipts_2036":y.get("receipts",0),
                "cash_cost_2036_before_wc":y.get("cash_cost_before_wc",0)+before,
                "net_cash_2036":y.get("net_cash",0)-before,
                "peak_financing_required":cash[-1]["financing_peak"],"ten_paid_year_npv_at_2027":cash[-1]["npv_at_2027"],
                "series_active_target":target or "", "series_gap":max(0,target-n) if target else "",
            })
            book["ten_paid_years"].extend({**ids,**r} for r in cash)
            book["preapproval_cash"].extend({**ids,**r} for r in early)
    return book


def distinct_alignment(market, finance_summary):
    boundaries = (
        ("low_exterior_noise_verified_compliant_alert_package","quiet_deliveries_with_existing_or_separately_lawful_active_alert"),
        ("quiet_rolling_and_powertrain_isolation","fully_verified_quiet_deliveries_without_default_exterior_entertainment"),
        ("intrinsic_source_qualified_vehicle_architecture","natural_or_fully_literal_deliveries_with_no_intentional_sound_source"),
        ("separately_authorized_tire_only_vehicle_interface","literal_full_ready_reverse_and_forward_deliveries"),
    )
    for m in market:
        label = m["case"]
        if label=="series_current_sound_rules_continued":
            continue
        for offer,column in boundaries:
            supplier = next(r for r in finance_summary if r["offer"]==offer and r["case"]==label)
            count = supplier["new_us_this_calendar_year_2036"]
            assert count<=m[column],(label,offer,count,m[column])
            yield {
                "case":label,"offer":offer,"scope_tied_to":column,"actual_source_target_annual_units":m[column],
                "modeled_lead_us_installations_2036":count,"coverage_outside_lead":m[column]-count,
            }


def lab_program():
    for case,year_start,sites,underwriting in (
        ("authorized_practical_sound_with_passby",2028,26,.92),
        ("current_rules_future_proof_research_only",2028,16,.91),
        ("conditionally_authorized_series_evidence_program",2030,45,.94),
    ):
        previous = 0
        for cycle in range(10):
            year = year_start+cycle
            active = round(sites*min(1,.24+.125*cycle))
            new = max(0,active-previous)
            acoustic_capital = new*225000
            listening_and_records = active*416000+2550000
            total = acoustic_capital+listening_and_records
            manufacturers = round(active*233000*.91)
            gap = total-manufacturers
            yield {
                "case":case,"year":year,"approved_annual_site_programs":active,"new_lab_setup_cash":acoustic_capital,
                "independent_acoustics_participant_and_audit_cash":listening_and_records,"total_site_program_cost":total,
                "manufacturer_pool_fee_income":manufacturers,"needed_independent_transport_sponsor":gap,
                "underwritten_public_or_insurer_support":round(gap*underwriting),"residual_cost_unfunded":gap-round(gap*underwriting),
            }
            previous = active


def validation_budget():
    for name,count,unit in (
        ("independent repeat and source-isolation laboratory methods",5,580000),
        ("closed course blind and low vision listening panels on varied surfaces",8,460000),
        ("vehicle, original trim, tire and background calibration series",15,315000),
        ("OEM process and test-quality qualification for physical assembly",5,1140000),
        ("ordinary authority, legal boundary and independent safety review",4,685000),
        ("matched international procedure and conformity samples",3,580000),
    ):
        yield {"scope":name,"quantity":count,"cost_per_group":unit,"total_cost":count*unit}


def upstream():
    p = next(HERE.parent.glob("E-118-*"))/"projections/national_year_by_year_stock_and_utilization.csv"
    with p.open() as f:
        entries = list(DictReader(f))
    for row in entries:
        for key in ("year","all_new_us_deliveries_across_disjoint_private_and_shared"):
            row[key] = int(row[key])
    return ({r["case"]:r for r in entries if r["year"]==END},
            {r["year"]:r["all_new_us_deliveries_across_disjoint_private_and_shared"] for r in entries if r["case"]=="series_high"})


def main():
    cases,ramp = upstream()
    market = list(adoption.market(cases))
    books = finance()
    outputs = {
        "source_forecast_probabilities":list(adoption.approved()),"near_field_observations_and_projection":list(acoustics.report_reference()),
        "configuration_headroom":list(acoustics.design_budget()),"propagation_sensitivity":list(acoustics.propagation_sensitivity()),
        "production_repeat_uncertainty":list(acoustics.sampling_sensitivity()),"pedestrian_playback_context":list(acoustics.listener_context()),
        "annual_bev_and_qualifying_configs":market,"series_approval_and_hardware_ramp":list(adoption.series_rollout(ramp)),
        "matched_annual_installation_subset":list(distinct_alignment(market,books["offer_summary"])),
        "quality_test_plant_and_track_counts":list(acoustics.conformity_plant(
            (row["case"],row["fully_verified_quiet_deliveries_without_default_exterior_entertainment"]) for row in market
        )),
        "validation_and_authority_cost":list(validation_budget()),"ten_year_sponsored_lab_program":list(lab_program()),
        "synthetic_qualifying_examples":[{"fixture":k,**v} for k,v in acceptance.examples().items()],
        **books,
    }
    for name,records in outputs.items():
        write_rows(HERE/"projections"/f"{name}.csv",records)


if __name__=="__main__":
    main()
