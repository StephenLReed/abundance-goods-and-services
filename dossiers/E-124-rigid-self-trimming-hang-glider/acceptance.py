"""Score an exact aircraft configuration, paid deliveries and completed flights."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Configuration:
    variation: str
    model: str
    launch_status_approved_and_commercially_available: bool
    main_wing_span_m: float
    main_wing_only_area_m2: float
    single_place_swept_rigid_unpowered: bool
    documentarily_tailless_without_horizontal_stabilizer_or_canard: bool
    prone_and_continuous_weight_shift_pitch: bool
    documented_passive_restoring_behavior_in_scope_with_no_active_commands: bool | None
    trim_kind: str
    active_setpoint_handling_override_and_degraded_state_independently_qualified: bool | None = None
    aerodynamic_roll_from_body_mass_shift_without_roll_surface: bool = False


@dataclass(frozen=True)
class Aircraft:
    serial: str
    delivered_configuration: str
    first_accepted_us_delivery: date | None
    ordinary_customer_or_club_acceptance: bool


@dataclass(frozen=True)
class Flight:
    flight: str
    serial: str
    claimed_configuration: str
    flight_date: date
    site: str
    qualified_pilot: str
    verified_independent_ordinary_us_use_in_this_exact_configuration: bool | None
    foot_launched: bool
    foot_landed: bool
    active_trim_enabled_and_employed: bool | None


def common_shape(c):
    return (
        c.launch_status_approved_and_commercially_available
        and c.single_place_swept_rigid_unpowered
        and 13.0 <= c.main_wing_span_m <= 14.0 and 14.0 <= c.main_wing_only_area_m2 <= 16.0
    )


def qualifies_shape(c, scope):
    if scope == "near_geometry":
        return True
    if not c.documentarily_tailless_without_horizontal_stabilizer_or_canard or not c.prone_and_continuous_weight_shift_pitch:
        return False
    passive = c.documented_passive_restoring_behavior_in_scope_with_no_active_commands
    if scope == "active":
        if c.trim_kind != "active_setpoint":
            return False
        active = c.active_setpoint_handling_override_and_degraded_state_independently_qualified
        if passive is False or active is False:
            return False
        return None if passive is None or active is None else True
    if scope == "passive_only_configuration" and c.trim_kind != "passive_or_mechanical":
        return False
    if scope == "pure_mass_roll" and not c.aerodynamic_roll_from_body_mass_shift_without_roll_surface:
        return False
    return passive


def score(configurations, aircraft, flights, *, source_complete):
    configs = {c.variation: c for c in configurations}
    airframes = {a.serial for a in aircraft}
    receipts = {(a.serial, a.delivered_configuration) for a in aircraft}
    if len(configs) != len(configurations) or len(receipts) != len(aircraft) or len({f.flight for f in flights}) != len(flights):
        raise ValueError("Use independent canonical configuration, aircraft and completed flight IDs")
    if any(a.delivered_configuration not in configs for a in aircraft):
        raise ValueError("Delivered configurations require an independent match")
    sales = defaultdict(set)
    for a in aircraft:
        if (a.first_accepted_us_delivery and a.first_accepted_us_delivery <= date(2036, 12, 31)
                and a.ordinary_customer_or_club_acceptance):
            sales[a.delivered_configuration].add(a.serial)
    in_flight = defaultdict(list)
    uncertain_use = set()
    for f in flights:
        if f.serial not in airframes or f.claimed_configuration not in configs:
            raise ValueError("Actual flight requires the known airframe and configuration")
        if f.flight_date.year != 2036 or not (f.foot_launched or f.foot_landed):
            continue
        if f.verified_independent_ordinary_us_use_in_this_exact_configuration is None:
            uncertain_use.add(f.claimed_configuration)
            continue
        if f.verified_independent_ordinary_us_use_in_this_exact_configuration:
            if f.site and f.qualified_pilot:
                in_flight[f.claimed_configuration].append(f)
            else:
                uncertain_use.add(f.claimed_configuration)
    result = {}
    for scope in ("near_geometry", "passive", "passive_only_configuration", "active", "pure_mass_roll"):
        qualifying_models = []
        unresolved = not source_complete
        detail = {}
        for key, c in configs.items():
            if not common_shape(c):
                continue
            shape = qualifies_shape(c, scope)
            if shape is None:
                unresolved = True
            if shape is not True:
                continue
            unresolved |= key in uncertain_use
            records = in_flight[key]
            if scope == "active":
                unresolved |= any(f.active_trim_enabled_and_employed is None for f in records)
                records = [f for f in records if f.active_trim_enabled_and_employed is True]
            both = [f for f in records if f.foot_launched and f.foot_landed]
            sites = len({f.site for f in both})
            pilots = len({f.qualified_pilot for f in both})
            counts = {"us_customer_aircraft": len(sales[key]), "flights_any_foot": len(records), "flights_both_foot": len(both),
                      "sites_both_foot": sites, "pilots_both_foot": pilots}
            detail[key] = counts
            if len(sales[key]) >= 20 and len(records) >= 100 and len(both) >= 30 and sites >= 3 and pilots >= 10:
                qualifying_models.append(key)
        result[scope] = {"qualifies": True if qualifying_models else None if unresolved else False,
                         "qualifying_configurations": sorted(qualifying_models), "configuration_counts": detail}
    return result
