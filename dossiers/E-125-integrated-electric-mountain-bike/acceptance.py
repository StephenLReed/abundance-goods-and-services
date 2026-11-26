"""Score shipping eMTB configurations against nested tests and actual deliveries."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from math import isfinite


@dataclass(frozen=True)
class Bike:
    configuration: str
    independent_product_line: str
    ordinary_us_production_full_suspension_electric_trail_bike: bool
    integrated_battery_sealed_mid_drive_belt_no_derailleur: bool
    stock_replaceable_padded_saddle_and_hand_brakes: bool
    no_standalone_cockpit_display: bool
    no_external_mechanical_control_cable_runs: bool
    internal_frame_brake_hoses: bool
    could_see_any_display: bool
    could_see_any_hose_endpoint: bool
    rear_lift_evidence_in_factory_trail_mode: bool | None


@dataclass(frozen=True)
class Delivery:
    serial: str
    configuration: str
    first_ordinary_us_customer_acceptance: date | None
    physically_delivered_new: bool


@dataclass(frozen=True)
class Observation:
    configuration: str
    assist_mode: str
    factory_fresh_normal_start_without_grade_opt_in: bool
    declared_downhill_grade_percent: float
    sustained_grade_seconds: float
    measured_drive_output_downhill_w: float
    matched_level_output_w: float
    one_sided_measurement_uncertainty_w: float
    actual_drive_output_and_independent_protocol_verified: bool
    verified_level_speed_cadence_rider_torque_match_brakes_released_below_assist_speed_cap: bool


def outcome(obs):
    numbers = (obs.declared_downhill_grade_percent, obs.sustained_grade_seconds, obs.measured_drive_output_downhill_w,
               obs.matched_level_output_w, obs.one_sided_measurement_uncertainty_w)
    if not all(isfinite(n) for n in numbers) or obs.one_sided_measurement_uncertainty_w < 0:
        raise ValueError("Invalid physical observation")
    if not (obs.actual_drive_output_and_independent_protocol_verified
            and obs.verified_level_speed_cadence_rider_torque_match_brakes_released_below_assist_speed_cap
            and obs.declared_downhill_grade_percent <= -4 and obs.sustained_grade_seconds >= 5):
        return None
    upper = obs.measured_drive_output_downhill_w + obs.one_sided_measurement_uncertainty_w
    lower = obs.measured_drive_output_downhill_w - obs.one_sided_measurement_uncertainty_w
    if obs.matched_level_output_w - obs.one_sided_measurement_uncertainty_w <= 0:
        return None
    return True if upper <= 5 else False if lower > 5 else None


def coherent_test(results):
    if all(x is None for x in results):
        return None
    if any(x is False for x in results):
        return False if not any(x is True for x in results) else None
    return True


def capacity(lines):
    selected = sorted(lines.items(), key=lambda row: (-row[1], row[0]))
    best = [(name, count) for name, count in selected if count >= 50]
    return len(best) >= 2 and sum(count for _, count in best) >= 500, selected


def score(bikes, sold, observations, *, source_complete):
    configs = {c.configuration: c for c in bikes}
    if len(configs) != len(bikes) or len({b.serial for b in sold}) != len(sold):
        raise ValueError("Use canonical delivered bike IDs and stock configurations")
    receipts = Counter()
    for d in sold:
        if d.configuration not in configs:
            raise ValueError("Delivered bike has unresolved shipping revision")
        if d.physically_delivered_new and d.first_ordinary_us_customer_acceptance and d.first_ordinary_us_customer_acceptance.year == 2036:
            receipts[d.configuration] += 1
    verified = defaultdict(list)
    for obs in observations:
        if obs.configuration not in configs:
            raise ValueError("No stock configuration for tested firmware and hardware")
        verified[obs.configuration].append(obs)

    scopes = ("core", "cockpit_and_saddle", "factory_anti_lift", "selectable_or_default", "full_factory_default",
              "no_visible_display", "no_visible_hoses", "literal_both")
    known = {scope: defaultdict(int) for scope in scopes}
    plausible = {scope: defaultdict(int) for scope in scopes}
    for bike in bikes:
        if not (bike.ordinary_us_production_full_suspension_electric_trail_bike and bike.independent_product_line
                and bike.integrated_battery_sealed_mid_drive_belt_no_derailleur):
            continue
        cfg = bike.configuration
        number = receipts[cfg]
        clean = (
            bike.stock_replaceable_padded_saddle_and_hand_brakes and bike.no_standalone_cockpit_display
            and bike.no_external_mechanical_control_cable_runs and bike.internal_frame_brake_hoses
        )
        obs = verified[cfg]
        defaults = [outcome(o) for o in obs if o.factory_fresh_normal_start_without_grade_opt_in]
        lift = bike.rear_lift_evidence_in_factory_trail_mode
        modes = defaultdict(list)
        for o in obs:
            modes[o.assist_mode].append(outcome(o))
        selectable = max((coherent_test(r) for r in modes.values()), key=lambda x: {True: 2, None: 1, False: 0}[x], default=None)
        default = coherent_test(defaults)
        stable = clean and lift is not False
        states = (
            (True, True), (clean, clean), (clean and lift is True, stable),
            (clean and lift is True and selectable is True, stable and selectable is not False),
            (clean and lift is True and default is True, stable and default is not False),
            (clean and lift is True and default is True and not bike.could_see_any_display,
             stable and default is not False and not bike.could_see_any_display),
            (clean and lift is True and default is True and not bike.could_see_any_hose_endpoint,
             stable and default is not False and not bike.could_see_any_hose_endpoint),
            (clean and lift is True and default is True and not bike.could_see_any_hose_endpoint and not bike.could_see_any_display,
             stable and default is not False and not bike.could_see_any_hose_endpoint and not bike.could_see_any_display),
        )
        for scope, (yes, maybe) in zip(scopes, states):
            line = bike.independent_product_line
            if yes:
                known[scope][line] = max(known[scope][line], number)
            if maybe:
                plausible[scope][line] = max(plausible[scope][line], number)
    result = {}
    for scope in scopes:
        pass_actual, delivered = capacity(known[scope])
        could_pass, _ = capacity(plausible[scope])
        result[scope] = {"qualifies": True if pass_actual else None if could_pass or not source_complete else False,
                         "verified_deliveries_for_best_configuration_by_line": delivered}
    return result
