"""Synthetic two-person tests and power estimates for E-006 furniture categories."""

from dataclasses import dataclass, replace
from math import sqrt
from statistics import mean, stdev


SAMPLE_SIZE = 12
ONE_SIDED_95_T_11DF = 1.795885


@dataclass(frozen=True)
class PairedTrial:
    case: str
    setting: str
    seat_a: str = "original-frame-001-left"
    seat_b: str = "original-frame-001-right"
    independently_measured_both_loaded: bool = True
    verified_geometry_and_posture: bool = True
    original_inactive_baselines_used: bool = True
    cleaning_startup_and_safe_passive_use: bool = True
    minutes_in_stabilized_window: int = 20
    signed_occupant_change_left_warm: float = 11.4
    signed_occupant_change_left_cool: float = -11.5
    signed_occupant_change_right_warm: float = 11.3
    signed_occupant_change_right_cool: float = -11.4
    left_stiffness_gain_pct: float = 17.9
    right_stiffness_gain_pct: float = 18.1
    absolute_microclimate_interference_left_c: float = .34
    absolute_microclimate_interference_right_c: float = .33
    absolute_support_interference_left_pct: float = 3.8
    absolute_support_interference_right_pct: float = 4.0
    cooling_medium_degrees_below_room: float = 1.3
    refrigeration_observed: bool = True
    tested_both_reversals_on_original_installation: bool = True


def bounds(center, spacing):
    # Synthetic independent repetitions of a measurement mean, never actual units or patients.
    values = [center + spacing * (i - (SAMPLE_SIZE - 1) / 2) for i in range(SAMPLE_SIZE)]
    margin = ONE_SIDED_95_T_11DF * stdev(values) / sqrt(SAMPLE_SIZE)
    return mean(values) - margin, mean(values) + margin


def assess(t):
    thermal_min = min(bounds(x, .16)[0] for x in (
        t.signed_occupant_change_left_warm, -t.signed_occupant_change_left_cool,
        t.signed_occupant_change_right_warm, -t.signed_occupant_change_right_cool,
    ))
    support_min = min(bounds(x, .28)[0] for x in (t.left_stiffness_gain_pct, t.right_stiffness_gain_pct))
    thermal_cross_max = max(bounds(x, .020)[1] for x in (
        t.absolute_microclimate_interference_left_c, t.absolute_microclimate_interference_right_c,
    ))
    support_cross_max = max(bounds(x, .10)[1] for x in (
        t.absolute_support_interference_left_pct, t.absolute_support_interference_right_pct,
    ))
    frame_a, place_a = t.seat_a.rsplit("-", 1)
    frame_b, place_b = t.seat_b.rsplit("-", 1)
    same_frame = frame_a == frame_b and place_a != place_b
    thermal = same_frame and t.independently_measured_both_loaded and t.original_inactive_baselines_used and t.minutes_in_stabilized_window >= 20 and thermal_min >= 10
    fit = same_frame and t.independently_measured_both_loaded and t.verified_geometry_and_posture and support_min >= 15
    interference = thermal_cross_max <= .5 and support_cross_max <= 5
    qualified = thermal and fit and interference and t.cleaning_startup_and_safe_passive_use and t.tested_both_reversals_on_original_installation
    return {
        "case": t.case, "setting": t.setting, "two_original_places_on_same_frame": same_frame,
        "one_sided_95_weakest_original_heat_transfer_lower_w": round(thermal_min, 6),
        "one_sided_95_weakest_original_stiffness_gain_lower_pct": round(support_min, 6),
        "one_sided_95_worst_adjacent_microclimate_upper_c": round(thermal_cross_max, 6),
        "one_sided_95_worst_adjacent_stiffness_upper_pct": round(support_cross_max, 6),
        "minimum_simultaneous_opposing_thermal_delivery": thermal, "loaded_independent_tangent_stiffness": fit,
        "occupied_separation": interference, "independently_measured_paired_bench_or_domestic_function": qualified,
        "paired_function_plus_actual_two_degree_below_ambient_cooling": qualified and t.refrigeration_observed and t.cooling_medium_degrees_below_room >= 2,
    }


def trial_fixtures():
    standard = PairedTrial("bed_qualified", "bed")
    yield assess(standard)
    yield assess(replace(standard, case="paired_sofa_with_below_ambient", setting="sofa", cooling_medium_degrees_below_room=2.4))
    yield assess(replace(standard, case="bench_shared_heater_leakage", setting="bench", absolute_microclimate_interference_left_c=.49))
    yield assess(replace(standard, case="bench_shared_frame_redistributes_load", setting="bench", absolute_support_interference_right_pct=4.9))
    yield assess(replace(standard, case="same_label_but_wrong_heat_flow", signed_occupant_change_left_cool=4.9))
    yield assess(replace(standard, case="mean_delivers_ten_but_bound_misses", signed_occupant_change_right_warm=10.1))
    yield assess(replace(standard, case="safety_fallback_unavailable", cleaning_startup_and_safe_passive_use=False))
    yield assess(replace(standard, case="matched_profiles_but_separate_items", seat_b="other-frame-001-right"))
    yield assess(replace(standard, case="same_place_reported_twice", seat_b=standard.seat_a))
    yield assess(replace(standard, case="no_paired_reversal", tested_both_reversals_on_original_installation=False))


def power_example(warm_delivery_efficiency=.85, cooling_cop=1.5, support_motor_w=15, motor_duty=.12):
    heat = 10
    extra_warm_electricity = heat / warm_delivery_efficiency
    cooling_electricity = heat / cooling_cop
    support_electricity = 2 * support_motor_w * motor_duty
    total = extra_warm_electricity + cooling_electricity + support_electricity
    return {
        "paired_electrical_draw_before_standby_w": total,
        "eight_hour_nominal_energy_wh": 8 * total,
        "cold_loop_thermal_rejection_w": heat + cooling_electricity,
        "allowable_effective_interzone_conductance_at_3w_limit_and_6c_w_per_k": 3 / 6,
    }
