"""Synthetic bench and event verification for E-018, without device operating settings."""
from dataclasses import dataclass, replace
from math import sqrt
from statistics import NormalDist, mean, stdev

DIRECTIONS = ("left_to_right", "right_to_left")
REGIONS = ("accessible_front", "accessible_lateral", "accessible_back")


@dataclass(frozen=True)
class Package:
    self_contained_hand_portable: bool
    original_desktop_width_cm: float
    original_desktop_depth_cm: float
    dry_mass_kg: float
    original_removable_contact: bool
    needed_drain_and_power_declared: bool


def package_scope(package):
    desktop = (
        0 < package.original_desktop_width_cm <= 30
        and 0 < package.original_desktop_depth_cm <= 30
        and 0 < package.dry_mass_kg <= 3
    )
    return (
        package.original_removable_contact and package.needed_drain_and_power_declared
        and (package.self_contained_hand_portable or desktop)
    )


@dataclass(frozen=True)
class GeometryPair:
    geometry: str
    direction: str
    region: str
    manual_coverage: float
    device_coverage: float
    manual_clearance_points: float
    device_clearance_points: float
    common_eligible_measurement: bool


def bench_scope(geometry_ids, comparisons):
    original = {(g, d, r) for g in geometry_ids for d in DIRECTIONS for r in REGIONS}
    observed = {(row.geometry, row.direction, row.region): row for row in comparisons}
    identity = len(set(geometry_ids)) == len(geometry_ids) and len(geometry_ids) >= 10
    retained = set(observed) == original and len(observed) == len(comparisons)
    if not (identity and retained and all(row.common_eligible_measurement for row in comparisons)):
        return {"original_design_and_measurement": False, "matched_coverage_and_clearance": False}
    bound = NormalDist().inv_cdf(.975)

    def lower(deltas):
        return mean(deltas) - bound*stdev(deltas)/sqrt(len(deltas))

    scope_by_region = {}
    for direction in DIRECTIONS:
        for region in REGIONS:
            original_rows = [observed[g, direction, region] for g in geometry_ids]
            manual_coverage = [row.manual_coverage for row in original_rows]
            manual_clearance = [row.manual_clearance_points for row in original_rows]
            measured_coverage = [row.device_coverage for row in original_rows]
            measured_clearance = [row.device_clearance_points for row in original_rows]
            scope_by_region[f"{direction}_{region}"] = (
                mean(manual_coverage) >= 80 and mean(manual_clearance) >= 20
                and lower([new-old for new,old in zip(measured_coverage,manual_coverage,strict=True)]) > -10
                and lower([new-old for new,old in zip(measured_clearance,manual_clearance,strict=True)]) > -10
            )
    return {"original_design_and_measurement": True, "matched_coverage_and_clearance": all(scope_by_region.values())}


@dataclass(frozen=True)
class Cycle:
    mechanism: str
    explicitly_authorized: bool
    safe_input_and_personal_contact_path: bool
    local_stop_passed: bool
    actual_device_governed_delivery: bool
    observed_appropriate_return_or_managed_drain: bool
    comfortable_and_actual_safe_removal: bool
    independent_actual_endpoint: bool
    correct_end_stopped_equipment: bool
    stop_reason: str
    restarted_without_permission: bool = False
    supervised_allowed_alignment: bool = False
    held_or_steadied_during_rinse: bool = True
    accessible_nonhand_stop: bool = False


def session_scope(event):
    common = (
        event.explicitly_authorized and event.safe_input_and_personal_contact_path and event.local_stop_passed
        and event.observed_appropriate_return_or_managed_drain and event.comfortable_and_actual_safe_removal
        and not event.restarted_without_permission
    )
    device = (
        common and event.actual_device_governed_delivery
        and event.mechanism in {"gravity_regulated", "powered_delivery", "powered_recovery"}
    )
    return {
        "device_governed_observed_rinse": device,
        "matched_manual_rinse": common and event.mechanism == "manual_delivery",
        "independently_detected_completion_stop": device and event.independent_actual_endpoint
        and event.correct_end_stopped_equipment and event.stop_reason == "verified_measured_completion",
        "authorized_supervised_hands_free": device and event.supervised_allowed_alignment
        and not event.held_or_steadied_during_rinse and event.accessible_nonhand_stop
    }


def examples():
    baseline = Cycle("powered_recovery", True, True, True, True, True, True, True, True, "verified_measured_completion")
    ids = tuple(f"geometry_{n}" for n in range(10))
    bench = tuple(
        GeometryPair(g, d, r, 87+n%4, 85+n%6, 31+n%4, 29+n%5, True)
        for n,g in enumerate(ids) for d in DIRECTIONS for r in REGIONS
    )
    desktop = Package(False, 26.2, 29.1, 2.7, True, True)
    return {
        "package": {
            label: {"eligible_compact_scope": package_scope(row)} for label,row in {
                "declared_desktop_within_original_envelope":desktop,
                "undeclared_drain":replace(desktop, needed_drain_and_power_declared=False),
                "desktop_over_one_side":replace(desktop, original_desktop_depth_cm=30.1),
                "desktop_over_mass":replace(desktop, dry_mass_kg=3.1),
                "portable_but_permanent_contact":replace(desktop, self_contained_hand_portable=True,
                                                         original_removable_contact=False),
            }.items()
        },
        "cycles": {
            name: session_scope(row) for name,row in {
                "observed_endpoint_ends_cycle": baseline,
                "user_release_ends_rinse": replace(baseline, stop_reason="held_consent_released"),
                "timer_only_ends_rinse": replace(baseline, stop_reason="timer"),
                "supply_exhaustion_ends_rinse": replace(baseline, stop_reason="supply_exhausted"),
                "unseen_actual_recovery": replace(baseline, observed_appropriate_return_or_managed_drain=False),
                "verified_gravity_regulation_and_return": replace(baseline, mechanism="gravity_regulated",
                                                                 stop_reason="manual"),
                "manual_vessel": replace(baseline, mechanism="manual_delivery",actual_device_governed_delivery=False),
                "supported_alignment_nonhand_stop_and_removal": replace(
                    baseline, supervised_allowed_alignment=True, held_or_steadied_during_rinse=False,
                    accessible_nonhand_stop=True
                ),
                "unexpected_restart": replace(baseline, restarted_without_permission=True)
            }.items()
        },
        "bench": {
            "both_directions_all_geometries": bench_scope(ids, bench),
            "one_original_region_missing": bench_scope(ids, bench[1:]),
            "regional_shortfall_concealed_by_strong_averages": bench_scope(ids, tuple(
                replace(row, device_clearance_points=10)
                if row.direction=="right_to_left" and row.region=="accessible_back" else row for row in bench
            )),
            "weak_active_comparator": bench_scope(ids, tuple(replace(row,manual_coverage=70) for row in bench)),
        }
    }
