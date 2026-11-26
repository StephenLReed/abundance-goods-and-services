"""Write reproducible schedule, adoption, contracting and 10-year cash workbooks."""

from csv import DictReader
from dataclasses import asdict
import json
from math import ceil, floor
from pathlib import Path
import sys

import acceptance
import adoption
import operations
import schedule

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

P = json.loads((ROOT / "assumptions.json").read_text())
START, END = P["program_start"], 2036
DISCOUNT, WC = P["discount_rate"], P["working_capital_fraction_of_revenue"]


def pre_paid(first, cost):
    years = range(START, first)
    weights = list(range(3, 3+len(years)))
    return [{"year": y, "pre_paid_cost": round(cost*w/sum(weights)), "sales": 0}
            for y, w in zip(years, weights, strict=True)]


def cash(rows, pre):
    accumulation = -sum(r["pre_paid_cost"] for r in pre)
    present = -sum(r["pre_paid_cost"]/(1+DISCOUNT)**(r["year"]-START) for r in pre)
    peak, prior_working = -accumulation, 0
    for row in rows:
        working = row["receipts"]*WC
        net = row["receipts"]-row["operating_and_investment_cash"]-working+prior_working
        prior_working = working
        accumulation += net
        present += net/(1+DISCOUNT)**(row["year"]-START)
        peak = max(peak, -accumulation)
        yield {**row, "cash_net": round(net), "present_value_at_2027": round(present),
               "cumulative_cash": round(accumulation), "peak_financing": round(peak)}


def supply(spec, c, first, requests):
    home = abroad = 0
    caps = []
    for year, (asked_us, asked_ex) in enumerate(zip(*requests, strict=True), first):
        robotic = year >= c["robot_year"]
        qualified = "qualified" if robotic else "manual"
        cap = spec[f"{qualified}_site_cap"]
        hours = spec[f"{qualified}_hours"]
        work = spec["qualified_install_hours" if robotic else "install_hours"]
        home, abroad = (round(value*(1-c["churn"])) for value in (home, abroad))
        retained = (home+abroad)*spec["hourly_retained_annual"]
        possible = max(0, min(cap, (hours-retained)//work))
        us = min(asked_us, possible, spec["us_sam"]-home)
        ex = min(asked_ex, possible-us, spec["export_sam"]-abroad)
        home += us
        abroad += ex
        assert us+ex <= cap and retained+work*(us+ex) <= hours
        caps.append({
            "year": year, "qualified_physical_robotics": robotic, "fields_supported_us": home, "fields_supported_abroad": abroad,
            "requests_for_us": asked_us, "requests_for_abroad": asked_ex, "new_us": us, "new_abroad": ex,
            "commissioning_hard_cap": cap, "field_capacity_hours": hours, "field_hours_used": retained+work*(us+ex),
        })
    term = {**P, "first_year": first, "working_capital_fraction_of_revenue": 0}
    volume = ([r[k] for r in caps] for k in ("new_us","new_abroad"))
    for row, base in zip(simulate(term,spec,c,*volume),caps,strict=True):
        price = spec["price"]*c["price_multiplier"]*(base["new_us"]+base["new_abroad"]*spec["export_price_fraction"])
        labor = spec["qualified_assembly" if base["qualified_physical_robotics"] else "manual_assembly"]
        construction = (spec["materials"]+labor)*(base["new_us"]+base["new_abroad"])*c["cost_multiplier"]
        retained = row["revenue_us"]+row["revenue_non_us"]
        overhead = row["ongoing_cash_capex"]+row["fixed_cash_opex"]+row["variable_cash_cost"]
        yield {
            **base, "equipment_and_installation_receipts": round(price), "annual_service_receipts":retained,
            "production_and_field_install_cash":round(construction), "yearly_support_and_capex":overhead,
            "receipts":round(price+retained), "operating_and_investment_cash":round(construction+overhead),
        }


def orders(spec,c,first,target):
    rate = c["new_account_multiplier"]
    if target:
        t = END-first+1
        surviving = sum(n*(1-c["churn"])**(t-i) for i,n in enumerate(spec["demand_pace"][:t],1))
        rate = target/surviving
    return [ceil(n*rate) if target else round(n*rate) for n in spec["demand_pace"]]


def service(spec,c,first,new_work):
    active = 0
    penalty = c["cost_multiplier"]
    for age, request in enumerate(new_work):
        year = first+age
        ready = year>=c["robot_year"]
        cap_sites = spec["qualified_launch_cap" if ready else "manual_launch_cap"]
        cap_dates = spec["qualified_event_cap" if ready else "manual_event_cap"]
        existing = round(active*(1-c["churn"]))
        reached = min(request,cap_sites,spec["us_venue_stock"]-existing)
        ended = existing+reached
        slots = (active+ended)/2
        active = ended
        sought = floor(slots*spec["annual_events_per_customer"]*c["events_multiplier"])
        committed = min(cap_dates,sought)
        completed = floor(committed*spec["readiness_per_reserved_date"])
        unmet = committed-completed
        fixed_pool = ceil(committed/spec["events_per_pool"]) * spec["pool_contract_year_cost"]
        payout = completed*(spec["contract_price"]+spec["price_per_attendee"]*spec["billable_attendees"])
        service_retainer = spec["retainer"]*slots
        cash_direct = completed*(spec["vehicle_and_fuel_per_event"]+spec["qualified_handlers" if ready else "manual_handlers"])
        backup = unmet*spec["common_fallback_cost"]
        field_capital = reached*(spec["field_mobilization"]+spec["coaching_and_dispatch_equipment_investment"])
        overhead = slots*spec["cost_per_active_site"] + spec["fixed_first_opex"]*(1.045**age)
        total = (cash_direct+fixed_pool+backup+field_capital+overhead)*penalty
        yield {
            "year":year,"qualified_physical_robotics":ready,"onboarded_venues":reached,"new_venue_cap":cap_sites,
            "retained_venues_end":active,"requested_venues":request,"requested_dates":sought,"committed_dates":committed,
            "date_capacity":cap_dates,"ordinary_completed_events":completed,"ground_substitutions_or_failed_dates":unmet,
            "dedicated_regional_event_pools":ceil(committed/spec["events_per_pool"]),
            "event_receipts":round(payout*c["price_multiplier"]),"retainer_receipts":round(service_retainer*c["price_multiplier"]),
            "flight_ground_and_field_operations":round(cash_direct*penalty),"annual_standby_capacity_cost":round(fixed_pool*penalty),
            "fallback_and_missed_outcomes_cash":round(backup*penalty),"site_mobilization_capital":round(field_capital*penalty),
            "general_ops_staff_and_site_cost":round(overhead*penalty),"receipts":round((payout+service_retainer)*c["price_multiplier"]),
            "operating_and_investment_cash":round(total),
            "service_cost_per_fulfilled_original_excluding_growth":round((total-field_capital*penalty)/completed,2) if completed else "",
        }


def end_year(f,pre):
    r=next((r for r in f if r["year"]==END),{})
    during_dev=next((r["pre_paid_cost"] for r in pre if r["year"]==END),0)
    return r, {
        "receipts_2036":r.get("receipts",0),"cost_2036_before_working":r.get("operating_and_investment_cash",0)+during_dev,
        "cash_2036":r.get("cash_net",0)-during_dev,"peak_financing":f[-1]["peak_financing"],
        "ten_paid_year_npv_at_2027":f[-1]["present_value_at_2027"],
    }


def business():
    names=("supplier_market","supplier_summary","supplier_cash","supplier_prepaid",
           "event_service_market","event_service_summary","event_service_cash","event_service_prepaid")
    data={k:[] for k in names}
    for offer,spec in P["suppliers"].items():
        keys=("unit","annual_us_tam","us_sam","export_sam","price","annual_us_fee","initial_investment")
        data["supplier_market"].append({
            "offer":offer,**{k:spec[k] for k in keys},"nominal_us_annual_installation_tam":spec["annual_us_tam"]*spec["price"],
            "annual_recurring_us_stock_ceiling":spec["us_sam"]*spec["annual_us_fee"],
        })
        for case,c in P["cases"].items():
            ids={"offer":offer,"case":case}
            first=spec["first"][case]
            target=spec["series_target"] if case.startswith("series_") else None
            request=plan_account_sales(spec,c,END-first+1,active_target=target)
            pre=pre_paid(first,spec["initial_investment"]*c["cost_multiplier"])
            flow=list(cash(supply(spec,c,first,request),pre))
            latest, totals=end_year(flow,pre)
            us=latest.get("fields_supported_us",0)
            data["supplier_summary"].append({
                **ids,"first_paid":first,"us_fields_2036":us,"global_outside_us_fields_2036":latest.get("fields_supported_abroad",0),
                **totals,"series_target":target or "","series_gap":max(0,target-us) if target else "",
            })
            data["supplier_cash"].extend({**ids,**r} for r in flow)
            data["supplier_prepaid"].extend({**ids,**r} for r in pre)
    for offer,spec in P["services"].items():
        stock=spec["us_venue_stock"]
        dates=round(stock*spec["annual_events_per_customer"])
        fee=spec["contract_price"]+spec["price_per_attendee"]*spec["billable_attendees"]
        data["event_service_market"].append({
            "offer":offer,"unit":spec["unit"],"us_candidate_venues":stock,"later_other_countries_venues":spec["later_foreign_venues"],
            "candidate_annual_us_event_dates":dates,"fee_for_completed_event_excluding_retainer":fee,
            "retainer_per_qualified_site_year":spec["retainer"],"nominal_us_event_and_capacity_tam":dates*fee+stock*spec["retainer"],
        })
        for case,c in P["cases"].items():
            ids={"offer":offer,"case":case}
            first=spec["first"][case]
            target=spec["series_target_venues"] if case.startswith("series_") else None
            pre=pre_paid(first,spec["initial_investment"]*c["cost_multiplier"])
            flow=list(cash(service(spec,c,first,orders(spec,c,first,target)),pre))
            latest, totals=end_year(flow,pre)
            us=latest.get("retained_venues_end",0)
            data["event_service_summary"].append({
                **ids,"first_paid":first,"us_venues_2036":us,
                "completed_original_events_2036":latest.get("ordinary_completed_events",0),
                "cost_per_fulfilled_event_2036":latest.get("service_cost_per_fulfilled_original_excluding_growth",""),
                **totals,"series_target_venues":target or "","series_gap":max(0,target-us) if target else "",
            })
            data["event_service_cash"].extend({**ids,**r} for r in flow)
            data["event_service_prepaid"].extend({**ids,**r} for r in pre)
    return data


def validation_budget():
    for name,count,unit in (
        ("independent operating and site coordination, separate guest and heavy cargo paths",4,815000),
        ("released location instrument, manifests, field movement and battery telemetry",2,1930000),
        ("six approved small waves, payload and matched ground exercises",6,640000),
        ("two representative full rehearsal days, separate cargo and backup",2,1820000),
        ("independent timing, access, weather, cancellation and duty review",4,515000),
    ):
        yield {"scope":name,"quantity":count,"dollars_per":unit,"total":count*unit}


def operator_overlaps(finance):
    reach=list(adoption.access())
    central=next(r for r in reach if r["case"]=="central")
    high=next(r for r in reach if r["case"]=="series_high")
    for name, case, cap, friction in (
        ("permitted_venue_terminal_and_modular_access_fitout","central",central["dedicated_eligible_venues"],.014),
        ("high_throughput_air_and_heavy_cargo_site_equipment","series_high",high["dedicated_eligible_venues"],.87),
    ):
        row=next(r for r in finance["supplier_summary"] if (r["offer"],r["case"])==(name,case))
        matched=min(cap, floor(row["us_fields_2036"]*friction))
        yield {"offer":name,"case":case,"retained_us_agreements":row["us_fields_2036"],"assumed_same_scope_fraction":friction,
               "lead_independently_matched_venues":matched,"unassigned_target_venues":cap-matched}


def upstream(id,path):
    folder=next(ROOT.parent.glob(f"{id}-*"))
    with (folder/"projections"/path).open() as f:
        return {int(r["year"]):r for r in DictReader(f)}


def sponsor_budget(e113,e114,e115):
    last=list(adoption.series_backcast(e113,e114,e115))[-1]
    events=last["linked_completed_events_upper_target"]
    dates=last["minimum_dates_to_underwrite_at_81_percent_independent_completion"]
    regions=last["regional_parallelizable_fleet_pools"]
    venues=last["approved_venue_terminal_pairs"]
    spec=P["services"]["pilotless_guest_air_and_uncrewed_cargo"]
    fee=spec["contract_price"]+spec["price_per_attendee"]*spec["billable_attendees"]
    for label, discount, cost, manual in (
        ("qualified_and_high_volume_contracts", .94, .90, False),
        ("same_roster_with_conventional_physical_work", .94, 1.05, True),
    ):
        field=spec["manual_handlers"] if manual else spec["qualified_handlers"]
        direct=(events*(spec["vehicle_and_fuel_per_event"]+field)
                +(dates-events)*spec["common_fallback_cost"])*cost
        program_fixed=(regions*spec["pool_contract_year_cost"]+venues*spec["cost_per_active_site"]+spec["fixed_first_opex"])*cost
        receipts=(events*fee+venues*spec["retainer"])*discount
        need=direct+program_fixed
        supply=P["suppliers"]["high_throughput_air_and_heavy_cargo_site_equipment"]
        yield {
            "case":label,"national_venue_pairs":venues,"contracted_event_dates":dates,"completed_qualifying_events":events,
            "guest_and_cargo_transport_handling_and_recovery":round(direct),
            "availability_site_and_network_operations":round(program_fixed),
            "gross_cost_before_major_owner_site_capital":round(need),
            "assumed_private_host_revenue":round(receipts),"additional_sponsor_cash_needed":round(max(0,need-receipts)),
            "break_even_cost_per_completed_event_before_owner_site_capital":round(need/events,2),
            "separately_financed_site_equipment_at_list":venues*supply["price"],
        }


def main():
    e113=upstream("E-113","series_access_backcast.csv")
    e114=upstream("E-114","series_rollout_and_short_fleet_link.csv")
    e115=upstream("E-115","national_roof_service_backcast.csv")
    schedules=[(p,schedule.assign(p)) for p in schedule.cases()]
    finance=business()
    tables={
        "approved_weights":list(adoption.forecast()),"matched_market_cases":list(adoption.access()),
        "series_event_site_and_fleet_backcast":list(adoption.series_backcast(e113,e114,e115)),
        "assigned_aircraft_readiness":list(operations.ready_tail_confidence()),
        "separate_event_date_recurrence":list(operations.recurrence()),
        "guest_pad_fleet_sizing":list(operations.flight_screens()),"approved_energy_and_turn":list(operations.reference_energy()),
        "schedule_assumptions": [asdict(p) for p,_ in schedules],
        "joint_schedule_outcomes":[schedule.summary(p,rows) for p,rows in schedules],
        "joint_scheduled_resource_slots":[r for _,rows in schedules for r in rows],
        "cargo_loading_and_air_leg_limits":list(operations.cargo_options()),"example_distinct_equipment_manifest":list(operations.content_manifest()),
        "ground_vehicle_capacity":list(operations.surface_options()),"validation_budget":list(validation_budget()),
        "supplier_series_overlap":list(operator_overlaps(finance)),
        "high_national_sponsor_and_owner_budget":list(sponsor_budget(e113,e114,e115)),
        "synthetic_event_acceptance":[{"fixture":k,**r} for k,r in acceptance.examples().items()],
        **finance,
    }
    for table,rows in tables.items():
        write_rows(ROOT/"projections"/f"{table}.csv",rows)


if __name__=="__main__":
    main()
