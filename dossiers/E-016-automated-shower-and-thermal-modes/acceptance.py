"""Score independently measured, synthetic E-016 acceptance records."""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class WaterInterval:
    duration_s: int
    lowest_c: float
    highest_c: float


@dataclass(frozen=True)
class Water:
    profile: str
    observed_profile: str
    target_c: float
    ready_s: int
    start_s: int
    stabilization_s: int
    end_s: int
    last_supplied_s: int
    source: str
    last_drip_s: int
    occupied_flow_s: int
    outlet_intervals: tuple[WaterInterval, ...]
    authorized: bool
    instrumented_original_outlet: bool
    local_stop_worked: bool
    independent_protection_worked: bool
    prewarming_reached_person: bool = False
    unwanted_reset: bool = False
    case_specific_start: bool = False
    readiness_witnessed: bool = False
    departure_witnessed: bool = False
    timer_limit_s: int | None = None


def water_scope(event):
    recorded_seconds = sum(interval.duration_s for interval in event.outlet_intervals)
    within_target_seconds = sum(
        interval.duration_s
        for interval in event.outlet_intervals
        if event.target_c - 1 <= interval.lowest_c <= interval.highest_c <= event.target_c + 1
    )
    physical = (
        event.authorized
        and event.observed_profile == event.profile
        and event.instrumented_original_outlet
        and event.local_stop_worked
        and event.independent_protection_worked
        and not event.prewarming_reached_person
        and not event.unwanted_reset
        and 0 <= event.start_s - event.ready_s <= 30
        and 0 <= event.stabilization_s <= 30
        and event.end_s > event.start_s + event.stabilization_s
        and 0 <= event.last_supplied_s - event.end_s <= 10
        and 0 < event.occupied_flow_s <= event.end_s - event.start_s - event.stabilization_s
        and recorded_seconds <= event.occupied_flow_s
        and all(interval.duration_s > 0 for interval in event.outlet_intervals)
        and 10 * within_target_seconds >= 9 * event.occupied_flow_s
    )
    automatic = physical and not event.case_specific_start
    real_trigger = (
        automatic
        and event.source == "local_readiness_and_departure"
        and event.readiness_witnessed
        and event.departure_witnessed
        and event.timer_limit_s is not None
        and event.last_supplied_s < event.timer_limit_s
    )
    return {
        "automatic_water": automatic,
        "one_deliberate_start_water": physical and event.case_specific_start,
        "real_trigger_and_departure": real_trigger,
    }


@dataclass(frozen=True)
class AirInterval:
    start_s: int
    end_s: int
    lowest_c: float
    highest_c: float
    lowest_rh: float
    highest_rh: float


@dataclass(frozen=True)
class Air:
    mode: str
    original_shell: str
    authorized_request: bool
    empty_for_reference: bool
    independently_metered: bool
    local_protection_passed: bool
    containment_passed: bool
    baseline_recovery_passed: bool
    max_warmup_s: int
    target_c: float
    seat_zone: tuple[AirInterval, ...]


def air_scope(event):
    if not (
        event.authorized_request
        and event.empty_for_reference
        and event.independently_metered
        and event.local_protection_passed
        and event.containment_passed
        and event.baseline_recovery_passed
    ):
        return False
    if event.mode == "humid" and 40 <= event.target_c <= 45:
        low_c, high_c, low_rh, high_rh = event.target_c - 2, event.target_c + 2, 80, 100
        limit = min(900, event.max_warmup_s)
    elif event.mode == "dry":
        low_c, high_c, low_rh, high_rh = 70, float("inf"), 10, 25
        limit = event.max_warmup_s
    else:
        return False

    # Each interval contains conservative extrema across all registered seated-zone points.
    # Missing time and any out-of-range interval break the continuous reference run.
    start = None
    end = 0
    for interval in event.seat_zone:
        if not 0 <= end <= interval.start_s < interval.end_s:
            return False
        consecutive = end == interval.start_s
        end = interval.end_s
        if not (
            low_c <= interval.lowest_c <= interval.highest_c <= high_c
            and low_rh <= interval.lowest_rh <= interval.highest_rh <= high_rh
        ):
            start = None
            continue
        if start is None or not consecutive:
            start = interval.start_s
        if start <= limit and end - start >= 600:
            return True
    return False


@dataclass(frozen=True)
class Handover:
    direction: str
    interval_s: int | None
    frozen_limit_s: int
    actual_new_outlet_and_mode: bool
    measured_recovery: bool
    safe: bool
    safety_interlock_denied: bool = False


def handover_scope(event):
    return (
        event.direction in {"water_to_humid", "humid_to_water"}
        and event.safe
        and not event.safety_interlock_denied
        and event.actual_new_outlet_and_mode
        and event.measured_recovery
        and event.interval_s is not None
        and 0 <= event.interval_s <= event.frozen_limit_s
    )


def same_shell_modes(humid, dry):
    return (
        humid.mode == "humid"
        and dry.mode == "dry"
        and humid.original_shell == dry.original_shell
        and air_scope(humid)
        and air_scope(dry)
    )


def reference_fixture():
    water = Water(
        profile="resident_a",
        observed_profile="resident_a",
        target_c=37,
        ready_s=26,
        start_s=32,
        stabilization_s=9,
        end_s=191,
        last_supplied_s=193,
        source="local_readiness_and_departure",
        last_drip_s=207,
        occupied_flow_s=150,
        outlet_intervals=(WaterInterval(142, 36.5, 37.4), WaterInterval(8, 37.6, 38.2)),
        authorized=True,
        instrumented_original_outlet=True,
        local_stop_worked=True,
        independent_protection_worked=True,
        readiness_witnessed=True,
        departure_witnessed=True,
        timer_limit_s=215,
    )
    steam_intervals = (AirInterval(710, 1010, 41.3, 44.1, 83.2, 95.7),
                       AirInterval(1010, 1310, 41.1, 44.7, 80.0, 96.0))
    humid = Air("humid", "original_shell_1", True, True, True, True, True, True, 900, 43, steam_intervals)
    dry = Air("dry", "original_shell_1", True, True, True, True, True, True, 2100, 74,
              (AirInterval(1890, 2490, 72, 76, 13, 22),))
    handover = Handover("humid_to_water", 281, 300, True, True, True)
    return water, humid, dry, handover


def examples():
    water, humid, dry, handover = reference_fixture()
    steam_intervals = humid.seat_zone
    return {
        "water": {
            name: water_scope(row) for name, row in {
                "real_readiness_early_departure": water,
                "timer_alone": replace(water, source="fixed_routine", readiness_witnessed=False,
                                       departure_witnessed=False),
                "same_physics_deliberate_start": replace(water, case_specific_start=True),
                "wrong_profile_with_accurate_temperature": replace(water, observed_profile="resident_b"),
                "unapproved_body_facing_prewarm": replace(water, prewarming_reached_person=True),
                "reported_target_with_out_of_range_actual_water": replace(water, target_c=39),
                "outlet_sample_missing_for_original_occupied_time": replace(
                    water, outlet_intervals=(WaterInterval(125, 36.5, 37.4),)
                ),
                "late_supplied_flow_followed_by_drips": replace(water, last_supplied_s=202),
                "reported_setting_without_outlet_measurement": replace(water, instrumented_original_outlet=False),
            }.items()
        },
        "air": {
            "continuous_humid_reference": air_scope(humid),
            "identical_duration_but_measurement_gap": air_scope(
                replace(humid, seat_zone=(steam_intervals[0], replace(steam_intervals[1], start_s=1011, end_s=1311)))
            ),
            "warm_air_with_inadequate_humidity": air_scope(
                replace(humid, seat_zone=(steam_intervals[0], replace(steam_intervals[1], lowest_rh=79)))
            ),
            "humid_goal_met_with_unverified_containment": air_scope(replace(humid, containment_passed=False)),
            "same_original_shell_with_valid_dry_reference": same_shell_modes(humid, dry),
            "valid_dry_reference_in_other_shell": same_shell_modes(
                humid, replace(dry, original_shell="original_shell_2")
            ),
        },
        "handover": {
            "safe_measured_handover": handover_scope(handover),
            "safe_denial_is_a_physical_miss": handover_scope(
                replace(handover, actual_new_outlet_and_mode=False, safety_interlock_denied=True)
            ),
            "ready_status_with_unverified_recovery": handover_scope(replace(handover, measured_recovery=False)),
            "recovery_after_frozen_deadline": handover_scope(replace(handover, interval_s=301)),
        },
    }


if __name__ == "__main__":
    import json

    print(json.dumps(examples(), indent=2))
