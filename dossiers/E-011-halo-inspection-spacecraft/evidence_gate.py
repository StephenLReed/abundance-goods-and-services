"""Synthetic acceptance checks for consented inspection of independent space infrastructure."""

from dataclasses import dataclass, replace
from datetime import date


ACCEPTANCE_DEADLINE = date(2036, 9, 30)


@dataclass(frozen=True)
class Inspection:
    case: str
    completion: date = date(2036, 9, 14)
    on_orbit_ship_length_m: float = 42.0
    united_states_operator_verified: bool = True
    orbit_altitude_km: float = 801
    inclination_degrees: float = 98.4
    original_ship_and_target_observed_concurrently: bool = True
    independent_cooperating_target_and_permission: bool = True
    flight_and_observation_authority_documented: bool = True
    evidence_from_the_carried_survey_instruments: bool = True
    original_primary_diagnostics_prespecified: int = 2
    original_primary_diagnostics_correct_or_conclusive: int = 1
    calibrated_scope_and_original_views_retained: bool = True
    original_orbital_vehicle_recovered_safely: bool = True
    documented_active_docking: bool = True
    identified_authorized_upmass_transferred_kg: float = 55
    documented_downmass_recovered_kg: float = 0
    texas_gulf_launch_and_original_ship_recovery_in_texas: bool = False
    approved_route_evidenced_for_this_flight: bool = True


def assess(x):
    authorized_diagnostic = (
        x.completion <= ACCEPTANCE_DEADLINE and x.united_states_operator_verified
        and 750 <= x.orbit_altitude_km <= 850 and 95 <= x.inclination_degrees <= 101
        and x.original_ship_and_target_observed_concurrently and x.independent_cooperating_target_and_permission
        and x.flight_and_observation_authority_documented and x.evidence_from_the_carried_survey_instruments
        and x.calibrated_scope_and_original_views_retained
        and 1 <= x.original_primary_diagnostics_correct_or_conclusive <= x.original_primary_diagnostics_prespecified
    )
    exact = authorized_diagnostic and x.on_orbit_ship_length_m >= 40 and x.original_orbital_vehicle_recovered_safely
    transferred = x.identified_authorized_upmass_transferred_kg > 0 or x.documented_downmass_recovered_kg > 0
    docked = exact and x.documented_active_docking and transferred
    texas = docked and x.texas_gulf_launch_and_original_ship_recovery_in_texas and x.approved_route_evidenced_for_this_flight
    return {"case":x.case,"original_diagnostic_opportunities":x.original_primary_diagnostics_prespecified,
            "original_verified_diagnostic_successes":x.original_primary_diagnostics_correct_or_conclusive,
            "matched_cooperating_target_evidence":authorized_diagnostic,"generic_recoverable_large_vessel_scope":exact,
            "same_mission_docked_transfer":docked,"same_mission_texas_route_and_transfer":texas}


def examples():
    a = Inspection("permitted_independent_target_diagnostic")
    yield assess(a)
    yield assess(replace(a,case="ordered_smaller_inspector",on_orbit_ship_length_m=3.6,original_orbital_vehicle_recovered_safely=False))
    yield assess(replace(a,case="detached_return_does_not_recover_qualifying_ship",original_orbital_vehicle_recovered_safely=False))
    yield assess(replace(a,case="target_authority_not_documented",independent_cooperating_target_and_permission=False))
    yield assess(replace(a,case="observed_views_do_not_support_original_diagnostic",original_primary_diagnostics_correct_or_conclusive=0))
    yield assess(replace(a,case="docking_without_recorded_transfer",identified_authorized_upmass_transferred_kg=0))
    yield assess(replace(a,case="claimed_texas_route_without_route_scope",texas_gulf_launch_and_original_ship_recovery_in_texas=True,approved_route_evidenced_for_this_flight=False))
    yield assess(replace(a,case="cooperating_target_in_lower_orbit",orbit_altitude_km=713))
    yield assess(replace(a,case="outside_approved_cutoff",completion=date(2036,10,1)))


@dataclass(frozen=True)
class Visit:
    key: str
    completion: date
    configuration: str = "signed-carrier-config-a"
    same_approved_station_program: bool = True
    manifested_approved_route_and_whole_ship_return: bool = True
    arrived_and_docked: bool = True
    qualified_cargo_deposited: bool = True
    qualified_downmass_recovered: bool = False
    independent_available_passenger_positions: int = 20
    authorized_passenger_configuration: bool = True
    noncrew_at_launch_at_station_and_recovered: tuple[str, ...] = ()
    direct_economic_cost_including_vehicle_reserve: int | None = 4_100_000
    cancelled_or_failed: bool = False


def read_repeat(visits, annual_overhead, has_original_primary_diagnostic):
    window = date(2035, 10, 1)
    original = [v for v in visits if window <= v.completion <= ACCEPTANCE_DEADLINE]
    unique = len({v.key for v in original}) == len(original)
    completed = [v for v in original if not v.cancelled_or_failed and v.same_approved_station_program
                 and v.manifested_approved_route_and_whole_ship_return and v.arrived_and_docked]
    repeated = (has_original_primary_diagnostic and unique and len(completed) >= 2
                and len({v.configuration for v in completed}) == 1
                and all(v.authorized_passenger_configuration and v.independent_available_passenger_positions >= 20 for v in completed)
                and any(v.qualified_cargo_deposited and v.qualified_downmass_recovered for v in completed)
                and any(len(set(v.noncrew_at_launch_at_station_and_recovered)) >= 4 for v in completed))
    cost_covered = all(v.direct_economic_cost_including_vehicle_reserve is not None for v in original)
    high = None
    if completed and cost_covered:
        overhead = annual_overhead + sum(v.direct_economic_cost_including_vehicle_reserve for v in original if v not in completed)
        high = max(v.direct_economic_cost_including_vehicle_reserve + overhead / len(completed) for v in completed)
    return {"original_scheduled_records":len(original),"recovered_approved_and_docked_completed_flights":len(completed),
            "separate_missing_or_failed_attempts":len(original)-len(completed),"unique_original_missions":unique,
            "actual_repeat_passenger_and_cargo_scope":repeated,"all_in_worst_scored_flight_real_2026":high,
            "qualified_each_completed_flight_at_or_below_eight_million":repeated and high is not None and high<=8_000_000,
            "non_scored_canon_comparator_four_million":4_000_000}


def repeat_examples():
    a = Visit("f001", date(2036,3,1), qualified_downmass_recovered=True,
              noncrew_at_launch_at_station_and_recovered=("p1","p2","p3","p4"))
    b = Visit("f002", date(2036,8,1))
    unsuccessful = Visit("f003", date(2036,6,1), cancelled_or_failed=True,
                         direct_economic_cost_including_vehicle_reserve=1_800_000)
    variants = (
        ("two_original_recovered_missions_with_both_cargo_and_participants",(a,b,unsuccessful),3_600_000,True),
        ("more_than_eight_million_on_one_original_completed_flight",(a,replace(b,direct_economic_cost_including_vehicle_reserve=5_600_000),unsuccessful),3_600_000,True),
        ("cargo_each_way_but_on_distinct_flights",(replace(a,qualified_downmass_recovered=False),replace(b,qualified_downmass_recovered=True,qualified_cargo_deposited=False)),2_000_000,True),
        ("records_of_two_legs_count_same_mission_twice",(a,replace(b,key=a.key)),2_000_000,True),
        ("four_rider_claim_contains_a_duplicate",(replace(a,noncrew_at_launch_at_station_and_recovered=("p1","p2","p3","p3")),b),2_000_000,True),
        ("later_ship_has_different_configuration",(a,replace(b,configuration="build-b")),2_000_000,True),
        ("second_airframe_recovery_outside_texas",(a,replace(b,manifested_approved_route_and_whole_ship_return=False)),2_000_000,True),
        ("missing_cancelled_mission_cost_retained",(a,b,replace(unsuccessful,direct_economic_cost_including_vehicle_reserve=None)),2_000_000,True),
        ("no_same_program_original_diagnostic",(a,b),2_000_000,False),
    )
    for case, original, overhead, diagnostic in variants:
        yield {"case":case,**read_repeat(original,overhead,diagnostic)}


def matched_diagnostics():
    # Independent contracted inspection scope. Every miss stays against its scheduled primary aspect.
    observations = (
        ("operator_telemetry", 8,5,4,0,3,5,21,.10),
        ("station_or_hosted_observation",8,7,6,2,5,3,19,.43),
        ("dedicated_small_inspector",8,8,7,3,7,1,12,1.10),
        ("recoverable_large_on_existing_carrier_route",8,7,6,3,6,2,16,3.75),
    )
    for offer, planned, observed, calibrated, direct_truth, independently_conclusive, misses, elapsed, cost_m in observations:
        assert independently_conclusive + misses == planned and independently_conclusive <= calibrated <= observed <= planned
        yield {"offer":offer,"original_primary_objectives":planned,"observed":observed,"calibrated_with_original_comparison":calibrated,
               "direct_owner_truth_observations":direct_truth,"independently_conclusive_diagnostics":independently_conclusive,
               "original_missed_or_unresolved":misses,"synthetic_scoped_delivery_days":elapsed,
               "synthetic_campaign_cost_real_2026":round(cost_m*1e6),"cost_per_independently_conclusive_diagnostic":round(cost_m*1e6/independently_conclusive)}


@dataclass(frozen=True)
class PrimaryAspect:
    objective: str
    planned_view_ids: tuple[str, ...]
    observed_view_ids: tuple[str, ...]
    declared_feature_width_mm: float
    worst_approved_calibrated_mm_per_sample: float
    minimum_samples_required_for_resolution: int
    independently_calibrated_observation: bool = True
    test_truth_or_independent_adjudication_matches: bool = True
    owner_delivery_deadline_met: bool = True


def primary_aspect(x):
    # A simple sufficiency gate on recorded evidence, independent of spacecraft guidance.
    planned = set(x.planned_view_ids)
    observed = set(x.observed_view_ids)
    enough = x.worst_approved_calibrated_mm_per_sample * x.minimum_samples_required_for_resolution <= x.declared_feature_width_mm
    covered = planned <= observed
    return {"original_primary_objective":x.objective,"original_views_planned":len(planned),
            "original_views_usable":len(planned & observed),"late_or_missing_views":len(planned-observed),
            "predeclared_feature_width_mm":x.declared_feature_width_mm,
            "worst_measured_calibration_mm_per_optical_sample":x.worst_approved_calibrated_mm_per_sample,
            "measured_sample_adequacy":enough,"independently_adjudicated_result":bool(planned) and enough and covered
            and x.independently_calibrated_observation and x.test_truth_or_independent_adjudication_matches and x.owner_delivery_deadline_met}


def primary_aspect_examples():
    a=PrimaryAspect("declared_external_panel_state",("view-a","view-b"),("view-a","view-b"),18,3,5)
    yield primary_aspect(a)
    yield primary_aspect(replace(a,objective="extra_view_does_not_replace_original",observed_view_ids=("view-a","view-c")))
    yield primary_aspect(replace(a,objective="resolved_image_does_not_prove_declared_status",test_truth_or_independent_adjudication_matches=False))
    yield primary_aspect(replace(a,objective="nominal_image_has_insufficient_feature_samples",worst_approved_calibrated_mm_per_sample=4))
    yield primary_aspect(replace(a,objective="evidence_late_under_original_owner_schedule",owner_delivery_deadline_met=False))
