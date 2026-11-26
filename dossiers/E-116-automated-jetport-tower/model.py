"""Replay approved E-116 evidence, independent capital gates and service cash models."""

from dataclasses import replace
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import inventory
import operations

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((HERE / "assumptions.json").read_text())
START, END = P["program_start"], 2036
DISCOUNT, WC = P["discount_rate"], P["working_capital_fraction_of_revenue"]


def development(first, spending):
    years = list(range(START, first))
    weights = range(3, len(years)+3)
    return [
        {"year": y, "preapproval_cash_cost": round(spending * weight/sum(weights)), "receipts": 0}
        for y, weight in zip(years, weights, strict=True)
    ]


def cash(rows, pre):
    cumulative = -sum(r["preapproval_cash_cost"] for r in pre)
    npv = -sum(r["preapproval_cash_cost"] / (1+DISCOUNT)**(r["year"]-START) for r in pre)
    peak, prior_wc = -cumulative, 0
    for r in rows:
        wc = r["receipts"] * WC
        net = r["receipts"] - r["operating_and_capital_cash_before_wc"] - wc + prior_wc
        prior_wc = wc
        cumulative += net
        npv += net/(1+DISCOUNT)**(r["year"]-START)
        peak = max(peak,-cumulative)
        yield {
            **r, "net_cash": round(net), "cumulative_cash": round(cumulative),
            "peak_cash_required": round(peak), "npv_at_2027": round(npv),
        }


def supply(spec, case, first, plan):
    us = foreign = 0
    capacity = []
    for year, (requested_us, requested_foreign) in enumerate(zip(*plan, strict=True), first):
        ready = year >= case["robot_year"]
        group = "qualified" if ready else "manual"
        cap = spec[f"{group}_limit"]
        hours = spec[f"{group}_field_hours"]
        effort = spec["qualified_hours_for_new"] if ready else spec["field_hours_for_new"]
        us, foreign = (round(n*(1-case["churn"])) for n in (us,foreign))
        committed = (us+foreign)*spec["field_hours_retained"]
        available = max(0,min(cap, (hours-committed)//effort))
        new_us = min(requested_us, available, spec["us_sam"]-us)
        new_foreign = min(requested_foreign, available-new_us, spec["export_sam"]-foreign)
        us += new_us
        foreign += new_foreign
        actual = committed + effort*(new_us+new_foreign)
        assert new_us+new_foreign<=cap and actual<=hours
        capacity.append({
            "year": year, "ready_qualified_physical_work": ready, "field_hours_used": actual,
            "field_hours_available": hours,"new_us":new_us,"new_export":new_foreign,
            "new_site_ceiling": cap, "new_us_requested": requested_us, "new_export_requested": requested_foreign,
        })

    factors = {**P,"first_year":first,"working_capital_fraction_of_revenue":0}
    for cost, v in zip(simulate(factors,spec,case,[r["new_us"] for r in capacity],[r["new_export"] for r in capacity]),
                       capacity,strict=True):
        production = (spec["materials"]+spec["qualified_labor" if v["ready_qualified_physical_work"] else "manual_labor"])
        constant = (v["new_us"]+v["new_export"]*spec["export_price_fraction"])*spec["price"]
        revenue = cost["revenue_us"]+cost["revenue_non_us"]
        recurring = cost["variable_cash_cost"]+cost["fixed_cash_opex"]+cost["ongoing_cash_capex"]
        hardware = (v["new_us"]+v["new_export"])*production*case["cost_multiplier"]
        initial = constant*case["price_multiplier"]
        yield {
            **v,"us_retained_agreements":cost["us_active_end"],"foreign_retained_agreements":cost["non_us_active_end"],
            "field_delivery_receipts":round(initial),"ongoing_receipts":revenue, "fixed_and_retained_cash":recurring,
            "direct_manufacturing_and_installation_cash":round(hardware),
            "receipts":round(initial+revenue),"operating_and_capital_cash_before_wc":round(hardware+recurring),
        }


def operator_orders(spec, case, first, high):
    scale = case["new_account_multiplier"]
    if high:
        age = END-first+1
        survivors = sum(n*(1-case["churn"])**(age-index) for index,n in enumerate(spec["pace"][:age],1))
        scale = spec["series_target"]/survivors
    for new in spec["pace"]:
        yield ceil(new*scale) if high else round(new*scale)


def operator(spec, case, first, demands, sharing_rate):
    active = 0
    price, weight = case["price_multiplier"], case["cost_multiplier"]
    dedicated = spec["controller_fraction_dedicated"]
    achieved_dedicated_equivalent = dedicated*(1-sharing_rate) + spec["conditional_share"]*sharing_rate
    for age, requested in enumerate(demands):
        year = first+age
        ready = year>=case["robot_year"]
        maximum = spec["qualified_sites" if ready else "manual_sites"]
        remaining = round(active*(1-case["churn"]))
        new = min(maximum, requested, spec["us"]-remaining)
        end = remaining+new
        exposure = (active+end)/2
        active = end
        movements = floor(exposure*case["movements"])
        qualified_fte = exposure*operations.FTE*achieved_dedicated_equivalent
        attendant_fte = exposure*operations.FTE*spec["attendant_fraction"]
        personnel = qualified_fte*operations.QUALIFIED_FTE_COST + attendant_fte*operations.ATTENDANT_FTE_COST
        support = exposure*spec["annual_field_qualified" if ready else "annual_field_manual"]
        fixed = spec["first_opex"]*1.05**age
        mobilization = new*spec["field_capital"]
        total = (personnel+support+fixed+mobilization)*weight
        setup = new*spec["setup"]*price
        services = (exposure*spec["annual_fee"] + movements*spec["movement_fee"])*price
        yield {
            "year": year,"ready_qualified_physical_work":ready,"new_site_limit":maximum,"requested_sites":requested,
            "new_sites":new,"active_us_sites_end":active,"effective_site_years":exposure,"all_actual_movements":movements,
            "fraction_of_eligible_service_approved_to_pool_positions":sharing_rate if dedicated!=spec["conditional_share"] else 0,
            "qualified_controller_fte":round(qualified_fte,3),"attendant_fte":round(attendant_fte,3),
            "pay_and_coverage_cash":round(personnel*weight),"field_site_support_cash":round(support*weight),
            "onboarding_cash_capital":round(mobilization*weight),"allocated_common_cash":round(fixed*weight),
            "setup_receipts":round(setup),"contracted_and_movement_receipts":round(services),"receipts":round(setup+services),
            "operating_and_capital_cash_before_wc":round(total),
            "service_cash_per_movement_excluding_mobilization":round((personnel+support+fixed)*weight/movements,2) if movements else "",
        }


def year_2036(records, pre):
    now = next((r for r in records if r["year"]==END),{})
    previous = next((r["preapproval_cash_cost"] for r in pre if r["year"]==END), 0)
    return now, {
        "receipts_2036":now.get("receipts",0),"total_cash_cost_2036":now.get("operating_and_capital_cash_before_wc",0)+previous,
        "net_cash_2036":now.get("net_cash",0)-previous,"peak_capital_required":records[-1]["peak_cash_required"],
        "ten_paid_year_npv_at_2027":records[-1]["npv_at_2027"],
    }


def financials():
    names = ("supplier_market","supplier_summary","supplier_annual","supplier_preapproval",
             "operator_market","operator_summary","operator_annual","operator_preapproval","operator_dedicated_sensitivity")
    data = {name:[] for name in names}
    for offer,spec in P["suppliers"].items():
        keys = ("unit","annual_us_tam","us_sam","export_sam","price","annual_us_fee","initial_investment")
        data["supplier_market"].append({
            "offer":offer,**{field:spec[field] for field in keys},
            "annual_us_initial_fitout_tam":spec["annual_us_tam"]*spec["price"],
            "us_full_service_stock_fee_ceiling":spec["us_sam"]*spec["annual_us_fee"],
        })
        for label,case in P["cases"].items():
            ids = {"offer":offer,"case":label}
            first = spec["first"][label]
            target = spec["series_target"] if label.startswith("series_") else None
            plan = plan_account_sales(spec,case,END-first+1,active_target=target)
            pre = development(first,spec["initial_investment"]*case["cost_multiplier"])
            live = list(cash(supply(spec,case,first,plan),pre))
            current,summary = year_2036(live,pre)
            active = current.get("us_retained_agreements",0)
            data["supplier_summary"].append({
                **ids,"first_payable":first,"us_active_2036":active,"foreign_active_2036":current.get("foreign_retained_agreements",0),
                **summary,"series_target_sites_or_programs":target or "", "gap_to_series_target":max(0,target-active) if target else "",
            })
            data["supplier_annual"].extend({**ids,**r} for r in live)
            data["supplier_preapproval"].extend({**ids,**r} for r in pre)
    for offer,spec in P["operators"].items():
        data["operator_market"].append({
            "offer":offer,"unit":spec["unit"],"serviceable_us_site_stock":spec["us"],"later_international_sites":spec["foreign"],
            "center_and_site_annual_fee":spec["annual_fee"],"actual_movement_fee":spec["movement_fee"],
            "initial_handover_and_training_fee":spec["setup"],
            "annual_us_contract_ceiling_with_2400_movements_each":spec["us"]*(spec["annual_fee"]+2400*spec["movement_fee"]),
        })
        for label,case in P["cases"].items():
            ids = {"offer":offer,"case":label}
            first = spec["first"][label]
            high = label.startswith("series_")
            approved_share = .90 if high else .57 if label in ("central","physical_automation_delayed") else .28
            plan = list(operator_orders(spec,case,first,high))
            pre = development(first,spec["initial"]*case["cost_multiplier"])
            live = list(cash(operator(spec,case,first,plan,approved_share),pre))
            current,summary = year_2036(live,pre)
            active = current.get("active_us_sites_end",0)
            target = spec["series_target"] if high else None
            data["operator_summary"].append({
                **ids,"first_payable":first,"us_active_2036":active,"movement_volume_2036":current.get("all_actual_movements",0),
                "cost_per_movement_2036":current.get("service_cash_per_movement_excluding_mobilization",""),
                **summary,"series_target_sites_or_programs":target or "", "gap_to_series_target":max(0,target-active) if target else "",
            })
            no_pool = list(cash(operator(spec,case,first,plan,0),pre))
            data["operator_dedicated_sensitivity"].append({
                **ids,"payable_sites_2036":active,"independently_approved_pooling_fraction_assumption":
                    approved_share if spec["conditional_share"] != spec["controller_fraction_dedicated"] else 0,
                "ten_year_npv_as_planned":live[-1]["npv_at_2027"],"ten_year_npv_when_all_qualified_positions_dedicated":no_pool[-1]["npv_at_2027"],
                "additional_10_year_peak_financing":no_pool[-1]["peak_cash_required"]-live[-1]["peak_cash_required"],
            })
            data["operator_annual"].extend({**ids,**r} for r in live)
            data["operator_preapproval"].extend({**ids,**r} for r in pre)
    return data


def validation_budget():
    for name,count,unit in (
        ("approved scope and independent review of control, reversion and qualification",6,850000),
        ("two distinct representative fields instrumented and independently accepted",2,2100000),
        ("digital installation and approved environmental reference sites",3,1450000),
        ("staffed remote center proof and correlated continuity exercises",2,1730000),
        ("controller training, independent workload review and approved commissioning",4,610000),
        ("routine authority, mixed flight validation and original clearance ledger",6,460000),
    ):
        yield {"block":name,"count":count,"unit_constant_2026_usd":unit,"total_constant_2026_usd":count*unit}


def same_scope_caps(data):
    spec = (
        ("human_controller_digital_visual_and_bench","human_digital_rule_sites_with_named_users",(.13,.11,.89)),
        ("non_towered_weather_and_ifr_coordination_package","ordinary_non_towered_with_enhanced_coordination",(.35,.24,.51)),
        ("authorized_supervisory_machine_clearance_stack","supervised_machine_sites_by_end_2036",(0,0,.90)),
        ("separately_approved_machine_no_local_attendant_equipment","alternative_no_local_attendant",(0,0,.86)),
    )
    for idx,row in enumerate(adoption.deployment()):
        label=row["case"]
        active={r["offer"]:r["us_active_2036"] for r in data["supplier_summary"] if r["case"]==label}
        for offer,scope,fractions in spec:
            share=fractions[idx]
            qualifying=floor(active[offer]*share)
            assert qualifying<=row[scope],(offer,label,qualifying,row[scope])
            yield {
                "case":label,"offer":offer,"national_design_estimate":row[scope],"supported_contracts_across_all_owners":active[offer],
                "assumed_matched_private_site_fraction_with_actually_qualifying_work":share,"lead_matching_site_count":qualifying,
                "other_operators_public_buyers_or_external_sites_remaining":row[scope]-qualifying,
            }


def exception_fixture():
    _, _, _, moves = acceptance.example_inputs()
    records = (*moves, replace(moves[0], original_id="weather-abort", actual_arrival_or_departure=False,
                               exception_cause="weather"))
    return list(acceptance.exception_replay(records))


def main():
    data = financials()
    tables = {
        "airport_market_screen":list(inventory.inventory()),"approved_forecast":list(adoption.forecast()),
        "observed_remote_human_traffic":list(adoption.traffic()),"adoption_cases":list(adoption.deployment()),
        "runway_and_staff_workload":list(operations.movements()),"simultaneous_reversion":list(operations.supervisor_capacity()),
        "independent_and_shared_link_outages":list(operations.link_and_site_availability()),
        "qualified_role_costs":list(operations.cost_and_staff()),"ordinary_recurrence_precision":list(operations.confidence()),
        "whole_movement_automation":list(operations.operating_share()),"exception_ledger_fixture":exception_fixture(),"series_network_backcast":list(operations.candidate_trajectory()),
        "series_owner_funding":list(operations.high_service_funding()),"validation_budget":list(validation_budget()),
        "same_scope_supplier_allocation":list(same_scope_caps(data)),
        "synthetic_clearance_audit_cases":[{"scenario":key,**val} for key,val in acceptance.examples().items()], **data,
    }
    for name,records in tables.items():
        write_rows(HERE/"projections"/f"{name}.csv", records)


if __name__=="__main__":
    main()
