"""Synthetic original-offer and paid service qualification for E-006."""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Domestic:
    maker: str
    original_homes: int = 12
    paid_days: int = 90
    adults_per_home: int = 2
    original_challenges: int = 20
    least_original_pass_fraction_by_home_and_mode: float = .95
    original_modes_on_same_item: bool = True
    weakest_thermal_lower_w: float = 10.7
    paired_physics: bool = True
    swaps_per_mode: int = 4
    measured_loaded_axes: int = 2
    two_postures_qualify: bool = True
    geometry_lower_mm: float = 5.3
    stiffness_lower_pct: float = 13.8
    ordinary_support_improves: bool = True
    safe_power_loss: bool = True


def domestic(paired, offers):
    if len({o.maker for o in offers}) < 2:
        return False
    for o in offers:
        original = (o.original_homes >= 10 and o.paid_days >= 90 and o.original_modes_on_same_item
                    and o.weakest_thermal_lower_w >= 10 and o.safe_power_loss
                    and o.least_original_pass_fraction_by_home_and_mode >= .9)
        if not original:
            return False
        if paired:
            if not (o.adults_per_home >= 2 and o.original_challenges >= 20 and o.paired_physics and o.swaps_per_mode >= 4):
                return False
        elif not (o.original_challenges >= 10 and o.measured_loaded_axes >= 2 and o.two_postures_qualify
                  and (o.geometry_lower_mm >= 5 or o.stiffness_lower_pct >= 15) and o.ordinary_support_improves):
            return False
    return True


@dataclass(frozen=True)
class Bench:
    operator: str
    installed_pairs: int = 12
    enrolled_adults: int = 22
    assigned_pairs: int = 112
    original_qualified_pairs: int = 104
    days: int = 90
    reversals_per_installed_unit: int = 2
    passed_paired_physics: bool = True
    safe_access_cleaning_outage_and_weather: bool = True
    opposing_direction_counts: tuple[int, int] = (56, 56)


def bench(operators):
    return len({o.operator for o in operators}) >= 2 and all(
        o.installed_pairs >= 10 and o.enrolled_adults >= 20 and o.assigned_pairs >= 100
        and o.original_qualified_pairs >= .9 * o.assigned_pairs and o.days >= 90
        and o.reversals_per_installed_unit >= 2 and o.passed_paired_physics and o.safe_access_cleaning_outage_and_weather
        and sum(o.opposing_direction_counts) == o.assigned_pairs and abs(o.opposing_direction_counts[0] - o.opposing_direction_counts[1]) <= 1
        for o in operators
    )


@dataclass(frozen=True)
class Transport:
    mode: str
    scopes_match_same_installed_paid_sample: bool = True
    approved_phases_egress_and_restraint: bool = True
    ordinary_support_improves: bool = True
    loaded_motion_lower_mm: float = 5.5
    loaded_stiffness_lower_pct: float = 11
    worst_operating_scope_fit_success: float = .94
    two_positions_per_original_vehicle: bool = True
    groups: int = 2
    stock_lower: float = .106
    sales_lower: float = .214
    original_thirty_minute_road_tests: int = 124
    paid_unique_journeys_by_two_operators: tuple[int, int] = (611, 589)
    least_original_thermal_attempts_per_airline: int = 52
    weakest_airline_mode_thermal_success: float = .94
    completed_paid_orbital_flights_last_24_months: int = 3
    distinct_noncrew_customers: int = 3
    original_passenger_flight_opportunities: int = 9
    weakest_orbital_mode_thermal_success: float = .92
    independent_thermal_and_actual_paid_use_verified: bool = True


def transport(t):
    common = (t.scopes_match_same_installed_paid_sample and t.approved_phases_egress_and_restraint
              and t.ordinary_support_improves and (t.loaded_motion_lower_mm >= 5 or t.loaded_stiffness_lower_pct >= 15)
              and t.worst_operating_scope_fit_success >= .9 and t.independent_thermal_and_actual_paid_use_verified)
    match t.mode:
        case "road":
            use = (t.two_positions_per_original_vehicle and t.groups >= 2 and t.stock_lower >= .10 and t.sales_lower >= .20
                   and t.original_thirty_minute_road_tests >= 100)
        case "airline":
            use = (t.groups >= 2 and sum(t.paid_unique_journeys_by_two_operators) >= 1000
                   and min(t.paid_unique_journeys_by_two_operators) >= 250 and t.least_original_thermal_attempts_per_airline >= 50
                   and t.weakest_airline_mode_thermal_success >= .9)
        case "orbital":
            use = (t.completed_paid_orbital_flights_last_24_months >= 3 and t.distinct_noncrew_customers >= 2
                   and t.original_passenger_flight_opportunities >= 8 and t.weakest_orbital_mode_thermal_success >= .9)
        case _:
            raise ValueError(f"Unsupported mode {t.mode!r}")
    return common and use


def profile(categories, holders, positives, negatives, independent_custody, account_free, actual_both_thermal_modes, original_support):
    return (len(set(categories)) >= 2 and holders >= 10 and positives >= 10 and negatives >= 5
            and independent_custody and account_free and actual_both_thermal_modes and original_support)


def fixtures():
    a, b = Domestic("one"), Domestic("two")
    facility, public = Bench("facility"), Bench("public")
    road, air, orbit = (Transport(x) for x in ("road", "airline", "orbital"))
    all_scopes = {
        "bed": domestic(True, (a, b)), "sofa": domestic(True, (a, b)), "recliner": domestic(False, (a, b)),
        "bench": bench((facility, public)), "road": transport(road), "airline": transport(air), "orbital": transport(orbit),
    }
    cases = (
        ("all_original_classes_valid", {}, True),
        ("same_domestic_oem_governs_both", {"bed": domestic(True, (a, replace(b, maker="one")))}, True),
        ("sofa_twenty_original_and_seventeen_passes", {"sofa": domestic(True, (a, replace(b, least_original_pass_fraction_by_home_and_mode=.85)))}, True),
        ("recliner_moved_without_better_occupied_support", {"recliner": domestic(False, (a, replace(b, ordinary_support_improves=False)))}, True),
        ("bench_replacing_nine_original_failed_sessions", {"bench": bench((facility, replace(public, original_qualified_pairs=96)))}, True),
        ("bench_missing_approved_power_loss_and_transfer", {"bench": bench((facility, replace(public, safe_access_cleaning_outage_and_weather=False)))}, True),
        ("road_new_sales_reach_target_but_stock_misses", {"road": transport(replace(road, stock_lower=.091))}, True),
        ("road_thermal_and_loaded_fit_on_different_trim", {"road": transport(replace(road, scopes_match_same_installed_paid_sample=False))}, True),
        ("airline_one_operator_under_paid_minimum", {"airline": transport(replace(air, paid_unique_journeys_by_two_operators=(950, 215)))}, True),
        ("airline_one_approved_phase_misses_loaded_fit", {"airline": transport(replace(air, worst_operating_scope_fit_success=.89))}, True),
        ("orbit_only_two_completed_flights", {"orbital": transport(replace(orbit, completed_paid_orbital_flights_last_24_months=2))}, True),
        ("profile_transfers_values_with_wrong_support", {}, False),
    )
    for name, gaps, physical_transfer in cases:
        scopes = {**all_scopes, **gaps}
        classes = tuple(k for k in ("bed", "sofa", "recliner") if scopes[k])
        yield {"case": name, **scopes, "all_seven_settings": all(scopes.values()), "qualified_domestic_class_count": len(classes),
               "private_profile_in_two_qualified_classes": profile(classes, 12, 11, 6, True, True, True, physical_transfer)}
