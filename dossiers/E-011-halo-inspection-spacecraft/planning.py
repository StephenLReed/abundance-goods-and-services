"""Reproduce E-011 source probabilities and independently scoped program demand."""

from math import ceil, floor


# Frozen inputs from the approved E-009/E-011 source replay. The external branches
# are reported for provenance and never enter portfolio paid demand or capacity.
STATES = {
    "restricted": ((.018,.0613,.0918,.141,.6879),
                   (.11217485166816,.078655293095972,.051189927922285,.033667221825810,.019934539238967),
                   .20,.40,.76,.60),
    "central": ((.04,.125,.146,.187,.502),
                (.262344423655739,.19360611730253,.137476612706418,.09080370942813,.056282030423819),
                .40,.65,.88,1.00),
    "fast_transfer": ((.093,.2467,.193,.1936,.2737),
                      (.485785632015410,.360970438807752,.261880514429154,.175857393265315,.113926190528691),
                      .65,.85,.95,1.27),
}
OTHER_TIMING = (.73,.65,.55,.45,.34)
DOCK = (.78,.73,.67,.61,.55)
TEXAS = (.42,.36,.31,.25,.21)
REPEAT = (.34,.29,.23,.18,.14)
COST = (.25,.22,.17,.13,.10)


def weighted(values, weights):
    return sum(x*w for x,w in zip(values,weights,strict=True))


def forecast():
    for case,(weights,geometry,main,p_given_fleet,small_given_no_main,factor) in STATES.items():
        # The external geometry inputs reproduce the historical forecast only.
        exact = [g*p_given_fleet for g in geometry]
        other = [(1-m)*q for m,q in zip(exact,OTHER_TIMING,strict=True)]
        scale = (main-weighted(exact,weights))/weighted(other,weights)
        broad = [m+r*scale for m,r in zip(exact,other,strict=True)]
        dock = [m*min(1,d*factor) for m,d in zip(exact,DOCK,strict=True)]
        texas = [d*t*factor for d,t in zip(dock,TEXAS,strict=True)]
        repeated = [t*r*factor for t,r in zip(texas,REPEAT,strict=True)]
        economical = [r*c*factor for r,c in zip(repeated,COST,strict=True)]
        small = (1-main)*small_given_no_main
        assert abs(weighted(broad,weights)-main)<1e-12
        yield {"case":case,"generic_large_inspection_main":main,
               "external_reference_exact_fleet_inspection":weighted(exact,weights),
               "external_reference_exact_fleet_docked_cargo":weighted(dock,weights),
               "external_reference_exact_fleet_texas_route":weighted(texas,weights),
               "external_reference_exact_fleet_repeat_passenger":weighted(repeated,weights),
               "external_reference_exact_fleet_at_eight_million":weighted(economical,weights),
               "ordered_matched_small_inspection":small,
               "generic_given_broad_si_by_2030_in_approved_replay":weighted(broad[:2],weights[:2])/sum(weights[:2]),
               "generic_given_no_broad_si_by_2030_in_approved_replay":weighted(broad[2:],weights[2:])/sum(weights[2:]),
               "large_share_of_qualified_ordered_pair":main/(main+small)}


def demand():
    for case, us, outside, task, buyer, independent_optical, hosted, small, large, station, flights_large, flights_station in (
        ("base",820,1050,.095,.44,.58,6,9,1,0,1,0),
        ("central",2300,3150,.13,.66,.70,29,66,8,3,4,2),
        ("series_high",6400,8900,.19,.83,.78,205,368,48,14,16,7),
    ):
        for market, assets, multiplier in (("us",us,1),("outside_us",outside,.94)):
            demand = round(assets*task*buyer)
            physical = round(demand*independent_optical)
            tx = round(hosted*multiplier),round(small*multiplier),round(large*multiplier),round(station*multiplier)
            assert sum(tx)<=physical
            yield {"case":case,"market":market,"eligible_cooperating_independently_operated_assets":assets,
                   "annual_rate_of_screened_actionable_anomalies_or_scheduled_tasks":task,"buyer_conversion_among_screened_requests":buyer,
                   "paying_annual_diagnostic_needs_including_remote_work":demand,"independent_optical_or_physical_eligible_share":independent_optical,
                   "conclusive_physical_diagnostics_demand_ceiling":physical,
                   "series_or_case_need_hosted_plus_station_observation":tx[0],"series_or_case_need_dedicated_small":tx[1],
                   "series_or_case_need_survey_from_large_carrier":tx[2],"series_or_case_need_station_docked_campaign":tx[3],
                   "paid_external_large_carrier_flights_reference":round(flights_large*multiplier),
                   "paid_docked_carrier_flights_reference":round(flights_station*multiplier)}


def program_cost():
    for name,entry,attempt_cancel,annual_shared,yearly_slots in (
        ("risk_and_reflight_stress",43_000_000,7_800_000,57_500_000,3),
        ("independent_base_program",26_400_000,4_000_000,32_000_000,4),
        ("fast_repeat_carrier",8_600_000,2_400_000,17_400_000,6),
        ("aggressive_reuse_reference",5_800_000,1_500_000,13_500_000,8),
    ):
        for failed in range(min(3,yearly_slots-1)+1):
            completed = yearly_slots-failed
            allocated = (annual_shared+failed*attempt_cancel)/completed
            unit = entry+allocated
            yield {"case":name,"original_slots":yearly_slots,"failed_or_cancelled":failed,"completed_recovered_flights":completed,
                   "all_in_variable_per_completed_real_2026":entry,"annual_fixed_and_shared":annual_shared,
                   "cost_per_failed_or_cancelled_attempt":attempt_cancel,"cost_per_completion_after_allocation":round(unit),
                   "all_in_program_outlay":round(unit*completed),"at_or_below_original_eight_million":unit<=8e6,
                   "excess_above_unscored_four_million_reference":round(unit-4e6)}


def payload_access():
    # Procurement sensitivities, not trajectory models or operator claims.
    for mode, slots, covered, completion, ready, reimbursed, target in (
        ("fixed_host_operator_scope",60,3,.84,.90,610_000,205),
        ("dedicated_small_cooperating_client",44,5,.87,.91,1_380_000,368),
        ("existing_large_carrier_contract",16,4,.88,.89,4_650_000,48),
        ("independently_docked_carrier_contract",7,2,.87,.92,18_900_000,14),
    ):
        success = floor(slots * covered * completion * ready)
        requests = success/ready
        needed = ceil(target/(covered*completion*ready))
        yield {"mode":mode,"authorized_slots_or_reusable_cycle_equivalents":slots,"compatible_original_diagnostic_opportunities_per_slot":covered,
               "expected_fraction_of_scheduled_slots_delivering":completion,"conditional_fraction_of_conclusive_diagnostics":ready,
               "qualified_annual_diagnostic_capacity_at_stated_assumptions":success,
               "aggregate_attempted_diagnostic_reference":ceil(requests),"average_contract_price_real_2026":reimbursed,
               "needed_conclusive_outcomes_series_high":target,"minimum_slot_equivalents_at_assumed_completion_and_use":needed,
               "reference_additional_slots_needed":max(0,needed-slots)}
