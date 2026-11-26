"""Deterministic E-116 staffing, separate capacity limits and scope scenarios."""

from math import comb

HOURS = 3600
QUALIFIED_FTE_COST = 205000
ATTENDANT_FTE_COST = 110000
FTE = HOURS * 1.2 / 1350


def movements():
    for seconds in (120, 180, 240, 300):
        for offered in (5, 9, 12, 16, 20):
            service = 3600 / seconds
            yield {
                "conflicting_resource_seconds_each": seconds, "hourly_offered_movements": offered,
                "raw_hourly_service_ceiling": service,
                "fraction_of_runway_time_claimed": round(offered / service, 3),
                "controller_minutes_routine": round(offered * 1.8, 1),
                "controller_minutes_with_fixed_12min_monitoring_and_four_min_exception": round(
                    offered * 1.8 + 12 + 4, 1
                ),
            }


def shortage(sites, p, desks):
    return sum(comb(sites, n) * p**n * (1-p)**(sites-n) for n in range(desks+1, sites+1))


def supervisor_capacity():
    for sites in (2, 4, 8):
        for desks in (1, 2, 3):
            if desks >= sites:
                continue
            for shared_shock in (0, .002, .005):
                p = shortage(sites, .02, desks)
                common = shared_shock + (1-shared_shock)*p
                yield {
                    "simultaneous_airports": sites, "immediately_available_qualified_positions": desks,
                    "site_urgency_independent_prob_per_observed_window": .02,
                    "assumed_all_site_shared_shock_per_window": shared_shock,
                    "independent_shortfall_fraction_per_window": round(p, 8),
                    "union_shortfall_fraction_including_shared_shock": round(common, 8),
                }


def link_and_site_availability():
    hours = 365 * 24
    for link in (.999, .9995, .9999):
        independent = (1-link)**2
        for common in (0, .0001, .0005):
            annual_fraction = common + (1-common)*independent
            yield {
                "each_link_available": link, "common_downtime_fraction": common,
                "joint_downtime_fraction": round(annual_fraction, 10),
                "expected_downtime_hours_full_calendar": round(hours*annual_fraction, 4),
                "expected_downtime_minutes_committed_service_in_uniform_proxy": round(HOURS*60*annual_fraction, 3),
            }


def cost_and_staff():
    models = (
        ("local_traditional", 1, 0, 200000),
        ("dedicated_remote", 1, 0, 260000),
        ("human_shared_conditional", .5, 0, 260000),
        ("attendant_shared_reversion_conditional", .35, 1, 260000),
        ("attendant_dedicated_reversion", 1, 1, 260000),
        ("no_tower_weather_coordination", 0, .35, 138000),
        ("no_attendant_conditional", .5, 0, 365000),
    )
    for model, desk, attendee, fixed in models:
        staffed = FTE * (desk*QUALIFIED_FTE_COST + attendee*ATTENDANT_FTE_COST)
        for annual in (200, 1200, 2400, 8000):
            yield {
                "architecture": model, "committed_hours": HOURS, "actual_annual_movements": annual,
                "equivalent_qualified_controller_fte": round(FTE*desk, 3),
                "equivalent_onsite_attendant_fte": round(FTE*attendee, 3),
                "controller_attendant_annual_cost": round(staffed),
                "facility_annual_cost": fixed, "annual_op_cost": round(staffed+fixed),
                "annual_cost_per_movement_before_equipment_capital": round((staffed+fixed)/annual, 2),
            }


def confidence():
    for n in (200, 2000, 20000, 200000):
        yield {
            "independent_observed_movements": n, "observed_failures": 0,
            "exact_one_sided_95_percent_upper_per_movement": round(1 - .05**(1/n), 9),
        }


def operating_share():
    for case, requests, no_movement, reversion, human_steps, missing_proof in (
        ("qualification_boundary", 209, 9, 12, 6, 2),
        ("qualification_misses_one", 209, 9, 12, 6, 3),
        ("high_ready_site", 2520, 120, 70, 64, 16),
        ("high_with_common_communications_and_visibility_event", 2520, 120, 142, 98, 31),
    ):
        actual = requests - no_movement
        assisted = actual - reversion - human_steps - missing_proof
        yield {
            "case": case, "eligible_attempts": requests, "no_movement_attempts_separate": no_movement,
            "all_actual_movements": actual, "reverted_and_moved_within_original_envelope": reversion,
            "individualized_human_clearance_steps_on_actual_movements": human_steps,
            "missing_proof_of_every_machine_clearance": missing_proof, "fully_machine_origin_eligible": assisted,
            "actual_fully_machine_fraction": round(assisted/actual, 6),
            "meets_90_percent_share": 10*assisted >= 9*actual,
        }


def candidate_trajectory():
    # Local aircraft traffic, staffing and finance are independently sized per site.
    for year, machine, human, standalone, centers, pending_no_local in (
        (2029, 0, 8, 24, 0, 0), (2030, 0, 14, 31, 0, 0), (2031, 3, 23, 40, 1, 0),
        (2032, 10, 39, 53, 3, 0), (2033, 26, 63, 68, 7, 0), (2034, 51, 91, 78, 13, 1),
        (2035, 96, 118, 96, 24, 3), (2036, 96, 128, 104, 24, 6),
    ):
        assert machine <= 4*centers
        yield {
            "year": year, "supervised_automation_sites_commissioned": machine,
            "qualified_human_digital_sites_separate_control_roles": human,
            "untowered_sites_with_qualified_coordination_separate": standalone,
            "segregated_reversion_regional_pools": centers,
            "released_no_onsite_program_sites_separate_from_primary": pending_no_local,
            "onsite_attendant_fte_at_3600_hours": round(machine*FTE, 1),
            "reversion_pool_fte_two_qualified_desks_per_center": round(centers*2*FTE, 1),
            "potential_full_year_actual_movements_at_2400_site": machine*2400,
            "potential_full_year_ifr_at_26_percent": round(machine*2400*.26),
        }


def high_service_funding():
    for case, remote_slots, manual_attendant, common_cost, airport_capital in (
        ("two_desks_with_credentialed_staff", 2, 110000, 260000, 2800000),
        ("physical_automation_delayed", 2, 110000, 315000, 3200000),
        ("dedicated_controller_per_site", 4, 110000, 260000, 2800000),
    ):
        premises, centers = 96, 24
        reversion = centers*remote_slots*FTE*QUALIFIED_FTE_COST
        attendance = premises*FTE*manual_attendant
        gross = reversion+attendance+premises*common_cost
        annual_traffic = premises*2400
        fbo = premises * 425000
        municipal_or_anchor = premises * 300000
        variable_charge = annual_traffic*53
        replacement = airport_capital * .08 / (1-1.08**-15)
        yield {
            "case": case, "deployed_airports": premises, "regional_centers": centers,
            "airport_update_capital_total_in_initial_owner_scope": premises*airport_capital,
            "independent_controller_cost": round(reversion), "all_airport_attendant_cost": round(attendance),
            "field_path_capture_and_maintenance_cost": premises*common_cost, "annual_steady_ops": round(gross),
            "annual_all_movement_charge_dollars": round(gross/annual_traffic, 2),
            "airport_tenant_and_operator_availability_total": fbo, "anchor_or_public_availability_total": municipal_or_anchor,
            "per_movement_receipts_at_53": variable_charge,
            "required_anchor_per_site_with_other_contract_amounts": round((gross-fbo-variable_charge)/premises, 2),
            "illustrative_annual_capital_recovery_per_site_at_8_percent_and_15_years": round(replacement),
            "anchor_per_site_including_illustrative_capital_recovery": round((gross-fbo-variable_charge)/premises+replacement),
            "gross_surplus_before_capex_and_reserve_at_example_finance": round(fbo+municipal_or_anchor+variable_charge-gross),
        }
