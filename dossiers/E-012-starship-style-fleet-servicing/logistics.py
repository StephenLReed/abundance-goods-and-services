"""E-012 source replay, independent demand and synthetic depot inventory accounting."""

import csv
from math import ceil, floor
from pathlib import Path


INSPECTION = Path(__file__).resolve().parent.parent / "E-011-halo-inspection-spacecraft/projections/approved_outcome_forecast_reference.csv"
SOURCE_STATES = {
    "restricted": (.03,.0793,.006840716796809948,.01,.15,.025,.61,.40,.61),
    "central": (.10,.165,.0346945416090458,.05,.35,.08,.69,.60,.72),
    "fast_transfer": (.25,.3397,.1342294710313056,.15,.60,.21,.82,.72,.85),
}


def source_forecast():
    with INSPECTION.open(newline="") as stream:
        prior = {r["case"]:float(r["external_reference_exact_fleet_docked_cargo"]) for r in csv.DictReader(stream)}
    for name,(extern,p_si,p_geom_early,g_direct,g_carrier,broad_pilot,retain,full,small) in SOURCE_STATES.items():
        direct = extern*g_direct
        carrier = extern*g_carrier
        union_gate = g_direct+g_carrier-g_direct*g_carrier
        either = extern*union_gate
        exact_pilot = prior[name]*retain
        station = carrier*full
        alternate = (extern-either)*small
        assert station<=min(exact_pilot,carrier) and exact_pilot<=broad_pilot and alternate+either<=extern
        yield {"case":name,"external_original_fleet_direct":direct,"external_original_fleet_heavy_supported_resident":carrier,
               "external_original_fleet_either_heavy":either,"external_original_same_fleet_pilot":exact_pilot,
               "any_qualified_near_polar_depot_pilot":broad_pilot,"external_original_fleet_110_depot_jobs":station,
               "external_original_matched_resident_alternative_ordered":alternate,
               "external_original_heavy_given_early_si":p_geom_early*union_gate/p_si,
               "external_original_heavy_without_early_si":(extern-p_geom_early)*union_gate/(1-p_si),
               "external_original_heavy_share_of_ordered_pair":either/(either+alternate)}


def demand():
    for case,us,ex,suitable,conversion,depot,local,direct,shared in (
        ("base",850,1210,.028,.34,0,5,0,1),
        ("central",2700,3600,.035,.47,14,22,3,4),
        ("series_high",6500,9200,.05,.65,110,72,18,14),
    ):
        for market, assets, multiplier in (("us",us,1),("outside_us",ex,.91)):
            need = round(assets*suitable*conversion)
            needs = round(depot*multiplier),round(local*multiplier),round(direct*multiplier)
            assert sum(needs)<=need
            yield {"case":case,"market":market,"independent_prepared_opt_in_assets":assets,
                   "annual_fraction_with_candidate_physical_work":suitable,"expected_buying_fraction_of_suitable_requests":conversion,
                   "annual_eligible_paid_opportunities":need,"target_depot_supported_jobs":needs[0],
                   "target_independently_deployed_resident_jobs":needs[1],"target_direct_heavy_jobs":needs[2],
                   "target_shared_cargo_missions_sold":round(shared*multiplier)}


POOL_TARGETS = (38,31,24,17)
# These describe service queues, with no navigational elements or identities of actual clients.
NETWORKS = {
    "single_hub_long_turnaround": {
        "tenders":(3,3,2,2),"cycle_days":(24,26,34,40),"availability":(.82,.80,.75,.73),"reliability":(.88,.86,.82,.79),
        "opening_kits":(12,12,8,6),"carrier":{2:True,4:True,6:False,8:True,10:True,12:True},
    },
    "distributed_stores_and_resident_tenders": {
        "tenders":(4,4,3,3),"cycle_days":(19,21,24,26),"availability":(.89,.87,.85,.84),"reliability":(.94,.93,.92,.91),
        "opening_kits":(15,13,10,9),"carrier":{2:True,4:True,6:False,8:True,10:True,12:True},
    },
    "distributed_with_two_extra_missed_supply_flights": {
        "tenders":(4,4,3,3),"cycle_days":(19,21,24,26),"availability":(.89,.87,.85,.84),"reliability":(.94,.93,.92,.91),
        "opening_kits":(7,6,4,4),"carrier":{2:False,4:False,6:False,8:True,10:True,12:True},
    },
    "distributed_and_one_unavailable_pool": {
        "tenders":(4,4,3,0),"cycle_days":(19,21,24,26),"availability":(.89,.87,.85,.84),"reliability":(.94,.93,.92,.91),
        "opening_kits":(15,13,10,9),"carrier":{2:True,4:True,6:False,8:True,10:True,12:True},
    },
}


def depot_flow():
    # Each batch contains original queued jobs plus distinct standby requests that can be fulfilled.
    for case,terms in NETWORKS.items():
        stocks=list(terms["opening_kits"])
        totals=[0]*4
        attempted=[0]*4
        aggregate_awaiting_return=0
        down_verified=0
        delivery=0
        lost=0
        for month in range(1,13):
            available_ship = terms["carrier"].get(month)
            new_kits = (15,12,10,8) if available_ship else (0,)*4
            if available_ship:
                delivery += 1
            elif available_ship is False:
                lost += 1
            aggregate_awaiting_return += 130
            for i,(t,day,avail,success,target) in enumerate(zip(terms["tenders"],terms["cycle_days"],terms["availability"],terms["reliability"],POOL_TARGETS,strict=True)):
                stocks[i]+=new_kits[i]
                annual_capacity=365*t*avail/day
                monthly_attempts=floor(annual_capacity*month/12)-floor(annual_capacity*(month-1)/12)
                # Authorize refilled tools for a batch only as work on original signed queue entries.
                original_remaining_target=target-totals[i]
                capacity=min(stocks[i],monthly_attempts,ceil(original_remaining_target/success))
                prior=attempted[i]
                attempted[i]+=capacity
                completions=min(original_remaining_target,round(attempted[i]*success)-round(prior*success))
                totals[i]+=completions
                stocks[i]-=capacity
                aggregate_awaiting_return+=60*completions
                yield {"case":case,"month":month,"independent_pool":i+1,"annual_unique_completed_target":target,
                       "captured_model_hardware_and_orbital_availability":monthly_attempts,
                       "new_manifested_kits_received":new_kits[i],"verified_starts_from_original_or_standby_requests":capacity,
                       "verified_distinct_completed_this_month":completions,"completed_original_pool_year_to_date":totals[i],
                       "kit_inventory_at_pool_close":stocks[i]}
            shipped=min(2300,aggregate_awaiting_return) if available_ship else 0
            aggregate_awaiting_return-=shipped
            down_verified+=shipped
            yield {"case":case,"month":month,"independent_pool":"summary","annual_unique_completed_target":sum(POOL_TARGETS),
                   "original_cargo_flights_planned_to_date":sum(k<=month for k in terms["carrier"]),
                   "independently_accepted_cargo_round_trips_to_date":delivery,"known_missed_cargo_round_trips_to_date":lost,
                   "counted_downmass_custody_at_earth_kg_to_date":down_verified,"downmass_still_pending_kg":aggregate_awaiting_return,
                   "completed_original_pools_year_to_date":sum(totals),"distinct_pools_with_actual_work":sum(n>0 for n in totals),
                   "unfilled_verified_jobs_against_full_year_target":sum(POOL_TARGETS)-sum(totals)}


def direct_workload():
    for count in (10,110,220):
        for completions in (1,3,5):
            for realised in (.72,.87,1):
                launches=ceil(ceil(count/completions)/realised)
                yield {"unique_jobs_required":count,"completed_jobs_per_successful_flight":completions,
                       "assumed_fraction_of_booked_external_flights_delivering":realised,"separately_approved_bookings_needed":launches,
                       "external_carrier_only_cash_at_canon_four_million":launches*4_000_000,
                       "external_carrier_only_cash_at_independent_budget_18m":launches*18_000_000}


def matched_work():
    original = (8,6,2)
    for mode, attempts, outcomes, elapsed, cost, new_replacements in (
        ("independent_resident_tenders",(7,6,2),(6,5,1),(23,29,37),(16.5e6,15.8e6,9.3e6),0),
        ("depot_supported_tenders",(8,6,2),(7,5,2),(19,22,30),(22.2e6,18.7e6,11.8e6),0),
        ("direct_large_carrier",(8,5,2),(6,4,1),(25,30,45),(46.8e6,39.7e6,20.6e6),0),
        ("new_asset_and_separate_retirement",(0,0,0),(0,0,0),(0,0,0),(0,0,0),16),
    ):
        for task,wanted,tried,closed,days,cash in zip(("restoration","module_exchange","verified_removal"),
                                                    original,attempts,outcomes,elapsed,cost,strict=True):
            assert 0<=closed<=tried<=wanted
            yield {"case":mode,"original_task":task,"original_preauthorized_requests":wanted,"actual_attempts":tried,
                   "verified_completed_same_original_clients":closed,"original_unattempted":wanted-tried,
                   "original_attempted_but_unverified":tried-closed,"median_down_time_for_completed_jobs_days":days if closed else "",
                   "allocated_cost_including_failures_real_2026":round(cash),
                   "allocated_cost_per_original_completed_job":round(cash/closed) if closed else "",
                   "separately_delivered_replacement_assets_in_whole_case":new_replacements}
