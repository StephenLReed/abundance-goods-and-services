"""Replay independent servicing demand, delivered capacity and ten-year cash cases."""

import json
from math import ceil, floor
from pathlib import Path
import sys

import logistics
import service_gate


HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows
P = json.loads((HERE/"assumptions.json").read_text())
TARGET = P["reference_year"]
SCOPES = {"resident":"target_independently_deployed_resident_jobs","depot":"target_depot_supported_jobs",
          "direct":"target_direct_heavy_jobs","cargo":"target_shared_cargo_missions_sold"}


def commercial_limit(o, demand):
    if o["pathway"] in SCOPES:
        return demand[SCOPES[o["pathway"]]]
    assets = demand["independent_prepared_opt_in_assets"]
    return round(assets*.18) if o["unit"].startswith("approved service-ready") else assets


def approved_slots(o,c,opening,markets,year,booked,retained,monthly_limit):
    pathway = o["pathway"]
    years = year-opening
    scope_growth = min(1,.55+.092*years)
    ready = year>=c["robotic_year"]
    limit = floor((o["first_available_slots"]+years*o["available_slot_growth"])*c["external_throughput"])
    flight_limit = ceil(sum(r["target_shared_cargo_missions_sold"] for r in markets)*scope_growth)
    needed = ceil(sum(booked)/o["attempts_per_slot"])
    purchases = flights = 0
    if pathway=="resident":
        retained=floor(retained*o["launched_asset_retention"])
        purchases=min(max(0,needed-retained),floor(limit*(1 if ready else .65)))
        retained+=purchases
        physical = retained * o["attempts_per_slot"]
    elif pathway=="depot":
        # All independently counted depot business requires two successful round trips first.
        needed=ceil(sum(booked)/(o["attempts_per_slot"]*c["carrier_delivery_fraction"]))
        flights=min(limit,flight_limit,max(3,needed))
        returned=floor(flights*c["carrier_delivery_fraction"])
        physical=min(o["attempts_per_slot"]*returned,floor(monthly_limit/c["conclusive_fraction"])) if returned>=2 else 0
    elif pathway in ("direct","cargo"):
        flights=min(limit,flight_limit,needed)
        physical = flights * o["attempts_per_slot"]
    else:
        physical=limit
    return ready,retained,purchases,flights,physical


def annual(o,c,case_name,market,monthly_limit):
    opening=o["operating_launch_year"]+c["start_delay"]
    through=TARGET-opening
    factor=o["high_sold"]/(o["central_bookings"][through]*c["conclusive_fraction"]) if case_name=="series_high" else c["demand_multiplier"]
    prior=retained=0
    total=npv=-o["development"]*c["cash_multiplier"]
    max_deficit=-total
    for y,w in enumerate(o["central_bookings"],opening):
        years=y-opening
        maturity=min(1,.55+.092*years)
        domestic=round(w*factor)
        export=round(domestic*o["exports_per_domestic"]) if years>=2 else 0
        requested=(domestic,export)
        ceilings=(o["us_sam"],o["export_sam"])
        demand = [min(q,ceil(min(ceiling,commercial_limit(o,f))*maturity)) for q,ceiling,f in zip(requested,ceilings,market,strict=True)]
        ready,retained,new_units,flights,physical=approved_slots(o,c,opening,market,y,demand,retained,monthly_limit)
        booked_us=min(demand[0],physical)
        booked_ex=min(demand[1],physical-booked_us)
        success = c["carrier_delivery_fraction"] if o["pathway"] == "cargo" else c["conclusive_fraction"]
        verified_u=round(booked_us*success)
        verified_ex=round(booked_ex*success)
        held=booked_us+booked_ex-verified_u-verified_ex
        revenue=o["fee"]*c["price_multiplier"]*(verified_u+verified_ex*o["export_price_factor"])
        allocated=(flights+new_units)*o["cost_per_asset_or_charter"]*c["cash_multiplier"]
        unit=(o["automated_cost"] if ready else o["conventional_cost"])+o["supplied_parts_and_ops"]
        variable=unit*(booked_us+booked_ex)*c["cash_multiplier"]
        fixed=o["fixed_start"]*(1+o["fixed_growth"])**years*c["cash_multiplier"]
        cash_before_wc=allocated+variable+fixed
        wc=revenue*P["working_capital"]
        cash=revenue-cash_before_wc-(wc-prior)
        prior=wc
        total+=cash
        npv+=cash/(1+P["discount"])**(years+1)
        max_deficit=max(max_deficit,-total)
        yield {"year":y,"ready_and_qualified_physical_automation":ready,"proposed_bookings_us":domestic,"proposed_bookings_export":export,
               "executable_scope_attempts":physical,"accepted_original_attempts_us":booked_us,"accepted_original_attempts_export":booked_ex,
               "verified_us_paid_completions":verified_u,"verified_export_paid_completions":verified_ex,"inconclusive_or_failed_attempts":held,
               "external_launch_or_carrier_bookings":flights,"new_resident_tenders_commissioned":new_units,
               "resident_tenders_retained_and_commissioned":retained,"allocated_charters_and_tender_cash":round(allocated),
               "attempt_and_operating_cash":round(variable),"fixed_cash":round(fixed),
               "total_cash_cost_before_net_working_capital":round(cash_before_wc),"year_end_working_capital":round(wc),
               "global_paid_revenue":round(revenue),"net_cash":round(cash),"cumulative_cash":round(total),
               "financing_needed_max_to_date":round(max_deficit),"npv_including_development":round(npv)}


def finance(economy, capacity):
    national={(r["case"],r["market"]):r for r in economy}
    round_trips = {r["case"]:r["completed_original_pools_year_to_date"] for r in capacity if r["month"]==12}
    totals, cases, terms = [], [], []
    for label,o in P["offers"].items():
        fields="unit us_tam us_sam export_sam fee cost_per_asset_or_charter attempts_per_slot".split()
        terms.append({"offer":label,**{k:o[k] for k in fields},"us_tam_at_list":o["us_tam"]*o["fee"]})
        for name,c in P["cases"].items():
            ref={"launch_or_preparation_downturn":"base","physical_automation_delayed":"central"}.get(name,name)
            market=[national[ref,k] for k in ("us","outside_us")]
            limits=round_trips["distributed_stores_and_resident_tenders"] if name=="series_high" else round_trips["single_hub_long_turnaround"]
            rows=list(annual(o,c,name,market,limits))
            y=next(r for r in rows if r["year"]==TARGET)
            info={"offer":label,"case":name}
            totals.extend({**info,**r} for r in rows)
            high=o["high_sold"] if name=="series_high" else 0
            cases.append({**info,"first_cash_program_year":rows[0]["year"],
                          "first_paid_calendar_year_if_any":next((r["year"] for r in rows if r["global_paid_revenue"]),""),
                          "2036_us_verified_outcomes":y["verified_us_paid_completions"],"2036_other_verified_outcomes":y["verified_export_paid_completions"],
                          "2036_global_paid_receipts":y["global_paid_revenue"],"2036_cash_spend_before_working_capital":y["total_cash_cost_before_net_working_capital"],
                          "2036_net_cash":y["net_cash"],"peak_financing_needed":rows[-1]["financing_needed_max_to_date"],
                          "10_year_npv":rows[-1]["npv_including_development"],"desired_high_us_paid_outcomes":high or "",
                          "share_missing_to_business_high":max(0,high-y["verified_us_paid_completions"]) if high else ""})
    return {"annual_cash":totals,"cash_summary":cases,"market_terms":terms}


def supply_gap(demand, cases):
    high=next(r for r in demand if r["case"]=="series_high" and r["market"]=="us")
    required=delivered=0
    for r in cases:
        o=P["offers"][r["offer"]]
        if r["case"]!="series_high" or o["pathway"] not in ("resident","depot","direct"):
            continue
        asked=high[SCOPES[o["pathway"]]]
        confirmed=r["2036_us_verified_outcomes"]
        required+=asked
        delivered+=confirmed
        yield {"distinct_contract_scope":o["pathway"],"target_unique_completed_physical_jobs":asked,
               "lead_offer_physically_completed":confirmed,"remainder_for_other_providers":asked-confirmed}
    yield {"distinct_contract_scope":"whole_modeled_disjoint_scope","target_unique_completed_physical_jobs":required,
           "lead_offer_physically_completed":delivered,"remainder_for_other_providers":required-delivered}


def pilot_funder():
    for case,first,overhead,per_round,per_job in (
        ("shared_subscale_customer_pilot",68e6,8.5e6,17.2e6,1.15e6),
        ("independent_pilot_reference",112e6,12.8e6,22.4e6,1.65e6),
        ("high_funding_and_overrun",160e6,19.3e6,31.8e6,2.40e6),
    ):
        total=npv=0
        for year,launches,cargo,jobs in zip(range(2031,2041),(0,0,1,2,3,3,3,4,4,4),(0,0,0,2,2,2,2,3,3,3),
                                         (0,0,0,10,13,14,17,20,24,27),strict=True):
            initial=first * {2031:.4,2032:.35,2033:.25}.get(year,0)
            assert launches>=cargo
            cash=initial+overhead+launches*per_round+jobs*per_job
            total+=cash
            npv+=cash/1.12**(year-2030)
            yield {"funded_case":case,"year":year,"original_booked_round_trips":launches,"actual_completed_cargo_round_trips":cargo,
                   "verified_jobs":jobs,"foundation_and_capability_cost":round(initial),"total_2026_annual_spend":round(cash),
                   "average_annual_cash_per_verified_job":round(cash/jobs) if jobs else "",
                   "cumulative_funding_real_2026":round(total),"discounted_funding_at_2030":round(npv)}


def main():
    demand=list(logistics.demand())
    flows=list(logistics.depot_flow())
    pools=[r for r in flows if r["independent_pool"]!="summary"]
    capacity=[{k:v for k,v in r.items() if k!="independent_pool"} for r in flows if r["independent_pool"]=="summary"]
    funding=finance(demand,capacity)
    tables={"approved_source_forecast_reference":list(logistics.source_forecast()),"fixed_original_job_cases":list(service_gate.samples()),
            "depot_pool_monthly":pools,"depot_round_trip_and_downmass_accounting":capacity,
            "direct_large_workload_sensitivity":list(logistics.direct_workload()),"matched_fixed_job_comparison":list(logistics.matched_work()),
            "cooperating_customer_adoption":demand,"series_high_provider_shortfall":list(supply_gap(demand,funding["cash_summary"])),
            "subscale_pilot_ten_year_funding":list(pilot_funder()),**funding}
    for key,rows in tables.items():
        write_rows(HERE/"projections"/f"{key}.csv",rows)


if __name__=="__main__":
    main()
