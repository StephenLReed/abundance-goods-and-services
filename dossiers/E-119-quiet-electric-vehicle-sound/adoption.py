"""E-119 source probabilities and explicitly overlapping technical delivery scopes."""

from math import ceil

FORECAST = (
    ("conservative",1.000,85.812,38.615,.922,.080,84.890,12.178,2.010,.094),
    ("central",4.000,95.920,67.144,4.760,1.000,91.160,3.560,.520,1.085),
    ("rapid",18.000,98.910,86.052,17.360,8.640,81.550,.890,.200,9.580),
)


def approved():
    fields = ("track authority_tire_only practical_quiet qualifying_more_than_half_bev_deliveries natural_incl_literal "
              "literal strict_order_with_alert other louder_or_unresolved literal_share_against_with_alert").split()
    yield from (dict(zip(fields, row, strict=True)) for row in FORECAST)


def market(e118):
    cases = (
        ("base",2950000,.42,0,0,0,8),
        ("central",6200000,.62,0,0,0,23),
        ("series_high",25800000,.94,.75,.84,.72,62),
        ("series_current_sound_rules_continued",25800000,.94,.04,0,0,62),
    )
    for case,bev,quiet,natural,tire_motion,literal,lines in cases:
        basis = "series_high" if case.startswith("series_") else case
        vehicle_flow = e118[basis]["all_new_us_deliveries_across_disjoint_private_and_shared"]
        assert 0<=literal<=min(natural,tire_motion) and max(natural,tire_motion)<=quiet<=1 and bev<=vehicle_flow
        yield {
            "case":case,"all_light_duty_deliveries_from_e118_planning_screen":vehicle_flow,
            "annual_us_passenger_bev_deliveries":bev,
            "fully_verified_quiet_deliveries_without_default_exterior_entertainment":round(bev*quiet),
            "quiet_deliveries_with_existing_or_separately_lawful_active_alert":round(bev*(quiet-natural)),
            "natural_or_fully_literal_deliveries_with_no_intentional_sound_source":round(bev*natural),
            "tire_only_while_moving_variants_with_scope_specific_authority":round(bev*tire_motion),
            "literal_full_ready_reverse_and_forward_deliveries":round(bev*literal),
            "quiet_evidence_matched_model_lines_planning_count":lines,
            "qualifying_delivery_majority_in_that_scenario":quiet>.5,
            "need_separately_verified_sound_authority":bool(literal or tire_motion),
        }


def series_rollout(e118):
    for year,aspiration,quiet,literal,lines,sites,annual_cars_per_release in (
        (2028,3.8,.42,0,10,3,.21),(2029,6.4,.50,0,14,4,.24),(2030,9.1,.61,0,19,6,.27),
        (2031,13.2,.73,0,26,7,.36),(2032,16.2,.81,.12,35,9,.40),(2033,19.0,.87,.25,43,13,.42),
        (2034,21.6,.91,.43,50,22,.43),(2035,24.0,.93,.60,55,32,.45),(2036,25.8,.94,.72,62,33,.57),
    ):
        all_vehicles = e118[year]
        assert aspiration*1e6 <= all_vehicles
        yield {
            "year":year,"all_light_duty_deliveries_upper_context_from_e118":all_vehicles,
            "projected_annual_passenger_bev_deliveries":round(aspiration*1e6),
            "quiet_passenger_bev_deliveries":round(aspiration*1e6*quiet),
            "full_literal_special_scope_deliveries":round(aspiration*1e6*literal),
            "separately_documented_model_line_programs":lines,"total_platform_release_groups_for_full_literal":sites if literal else 0,
            "installed_eligible_capacity_for_literal_in_release_groups":round(sites*annual_cars_per_release*1e6) if literal else 0,
            "minimum_platform_groups_after_five_percent_capacity_loss":ceil(aspiration*literal/(annual_cars_per_release*.95)),
            "rollback_volume_if_legal_gate_missing":round(aspiration*1e6*literal),
        }
