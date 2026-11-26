"""Retain original E-016 study assignments and two independently controlled offers."""
from collections import Counter, defaultdict
from dataclasses import dataclass, replace

from acceptance import Air, Handover, Water, air_scope, handover_scope, reference_fixture, same_shell_modes, water_scope


@dataclass(frozen=True)
class WaterAssignment:
    block: int
    event: Water
    installed_configuration: str


@dataclass(frozen=True)
class SteamAssignment:
    block: int
    qualified: bool
    installed_configuration: str


@dataclass(frozen=True)
class Home:
    offer: str
    control_group: str
    original_id: str
    fixture_id: str
    installed_configuration: str
    observation_days: int
    paid_original: bool
    water: tuple[WaterAssignment, ...]
    steam: tuple[SteamAssignment, ...]
    ineligible_nonstarts: tuple[bool, ...]
    critical_unauthorized_spray: bool
    humidity_reference: Air
    dry_reference: Air
    handovers: tuple[Handover, ...]
    dry_switches_qualified_both_ways: bool
    independent_site_and_fault_proof: bool


def water_cadence(rows, scope, installed_configuration):
    first = rows[:20]
    assessed = Counter(row.block for row in first)
    success = [
        row for row in first
        if row.installed_configuration == installed_configuration and water_scope(row.event)[scope]
    ]
    passed = Counter(row.block for row in success)
    profiles = Counter(row.event.profile for row in first)
    passing_profiles = Counter(row.event.profile for row in success)
    targets = {profile: {row.event.target_c for row in first if row.event.profile == profile} for profile in profiles}
    return (
        len(first) == 20 and len(success) >= 18 and len(profiles) == 2
        and all(assessed[b] >= 5 and passed[b] >= 4 for b in range(1, 4))
        and all(profiles[k] >= 6 and passing_profiles[k] >= 5 for k in profiles)
        and all(len(values) == 1 for values in targets.values())
        and len(set.union(*targets.values())) == 2
    )


def steam_cadence(rows, installed_configuration):
    first = rows[:10]
    attempted = Counter(row.block for row in first)
    passed = Counter(
        row.block for row in first if row.qualified and row.installed_configuration == installed_configuration
    )
    return len(first) == 10 and sum(passed.values()) >= 9 and all(
        attempted[b] >= 2 and passed[b] >= 2 for b in range(1, 4)
    )


def home_scope(home):
    eligible_gates = (
        home.observation_days >= 90
        and home.paid_original
        and home.independent_site_and_fault_proof
        and len(home.ineligible_nonstarts) >= 20
        and sum(home.ineligible_nonstarts[:20]) >= 19
        and not home.critical_unauthorized_spray
        and home.fixture_id == home.humidity_reference.original_shell
        and home.humidity_reference.mode == "humid"
        and air_scope(home.humidity_reference)
        and steam_cadence(home.steam, home.installed_configuration)
    )
    handovers = home.handovers[:8]
    handover_design = (
        Counter(row.direction for row in handovers) == {"water_to_humid": 4, "humid_to_water": 4}
        and all(row.safe for row in handovers)
    )
    common = eligible_gates and handover_design
    main = common and water_cadence(home.water, "automatic_water", home.installed_configuration)
    deliberate = common and water_cadence(home.water, "one_deliberate_start_water", home.installed_configuration)
    strict_ready_times = {
        row.event.ready_s for row in home.water[:20]
        if row.installed_configuration == home.installed_configuration
        and water_scope(row.event)["real_trigger_and_departure"]
    }
    strong = main and len(strict_ready_times) >= 2
    triple = main and home.dry_switches_qualified_both_ways and same_shell_modes(
        home.humidity_reference, home.dry_reference
    )
    return {
        "ordinary_automatic_and_humid": main,
        "actual_readiness_and_departure": strong,
        "automatic_humid_and_dry": triple,
        "matched_deliberate_and_humid": deliberate,
        "scheduled_handover_count": len(handovers),
        "physical_handover_count": sum(handover_scope(row) for row in handovers),
    }


def study_scope(homes, national_september_water, national_september_humid):
    by_offer = defaultdict(list)
    for home in homes:
        by_offer[home.offer].append(home)
    identity_gate = (
        20 <= len(homes) <= 30 and len(by_offer) == 2
        and len({h.original_id for h in homes}) == len(homes)
        and len({h.fixture_id for h in homes}) == len(homes)
        and all(len({h.control_group for h in group}) == 1 for group in by_offer.values())
        and len({h.control_group for h in homes}) == 2
    )

    def passes(group, scope):
        original = [home_scope(home) for home in group]
        qualifying = sum(row[scope] for row in original)
        handover_made = sum(row["physical_handover_count"] for row in original)
        all_original_assigned_safe = all(
            not home.critical_unauthorized_spray and all(row.safe for row in home.handovers[:8])
            for home in group
        )
        return all_original_assigned_safe and qualifying >= 10 and 10 * handover_made >= 9 * 8 * len(group)

    local = {
        key: identity_gate and all(passes(group, key) for group in by_offer.values())
        for key in (
            "ordinary_automatic_and_humid", "actual_readiness_and_departure",
            "automatic_humid_and_dry", "matched_deliberate_and_humid"
        )
    }
    september_prerequisites = national_september_water and national_september_humid
    joint = local["ordinary_automatic_and_humid"] and september_prerequisites
    return {
        "original_independence_and_sample": identity_gate,
        "local_same_original_qualification": local["ordinary_automatic_and_humid"],
        "national_water_and_humid_by_september": september_prerequisites,
        "scored_december_same_original": joint,
        "scored_real_readiness_and_departure": joint and local["actual_readiness_and_departure"],
        "scored_automatic_humid_and_dry": joint and local["automatic_humid_and_dry"],
        "ordered_deliberate_only": national_september_humid and not joint and local["matched_deliberate_and_humid"],
    }


def original_fixture(offer, number):
    water, humid, dry, handover = reference_fixture()
    fixture_id = f"{offer}:{number}"
    configuration = f"{fixture_id}:registered-valve-and-thermal-components"
    water_assignments = []
    for index in range(20):
        shift = 15 * (index % 3)
        second_profile = index % 2 == 1
        samples = tuple(replace(sample, lowest_c=sample.lowest_c+2, highest_c=sample.highest_c+2)
                        for sample in water.outlet_intervals) if second_profile else water.outlet_intervals
        event = replace(
            water, profile="resident_b" if second_profile else "resident_a",
            observed_profile="resident_b" if second_profile else "resident_a",
            target_c=39 if second_profile else 37, outlet_intervals=samples,
            ready_s=water.ready_s+shift, start_s=water.start_s+shift, end_s=water.end_s+shift,
            last_supplied_s=water.last_supplied_s+shift, last_drip_s=water.last_drip_s+shift,
            timer_limit_s=260
        )
        water_assignments.append(WaterAssignment(min(index // 7 + 1, 3), event, configuration))
    return Home(
        offer, f"Independent maker {offer}", f"original-home-{fixture_id}", fixture_id, configuration, 90, True,
        tuple(water_assignments), tuple(SteamAssignment(min(i // 3 + 1, 3), True, configuration) for i in range(10)),
        (True,) * 20, False, replace(humid, original_shell=fixture_id),
        replace(dry, original_shell=fixture_id), (handover, replace(handover, direction="water_to_humid")) * 4,
        False, True
    )


def original_cohort_denominators():
    for offer in "AB":
        for number in range(12):
            home = original_fixture(offer, number)
            water = home.water[:20]
            steam = home.steam[:10]
            yield {
                "offer": offer, "independent_control": home.control_group, "original_enrolled_home": home.original_id,
                "physical_enclosure_identity": home.fixture_id, "registered_fixture_configuration": home.installed_configuration,
                "common_followup_days": home.observation_days,
                "original_water_count": len(water), "original_steam_count": len(steam),
                "water_1_30": sum(row.block == 1 for row in water),
                "water_31_60": sum(row.block == 2 for row in water),
                "water_61_90": sum(row.block == 3 for row in water),
                "first_authorized_profile_events": sum(row.event.profile == "resident_a" for row in water),
                "second_authorized_profile_events": sum(row.event.profile == "resident_b" for row in water),
                "steam_1_30": sum(row.block == 1 for row in steam),
                "steam_31_60": sum(row.block == 2 for row in steam),
                "steam_61_90": sum(row.block == 3 for row in steam),
                "original_ineligible_count": len(home.ineligible_nonstarts[:20]),
                "correct_nonstarts": sum(home.ineligible_nonstarts[:20]), **home_scope(home)
            }


def examples():
    fixtures = tuple(original_fixture(offer, i) for offer in "AB" for i in range(12))
    timer = tuple(replace(h, water=tuple(replace(
        row, event=replace(row.event, source="fixed_routine", readiness_witnessed=False, departure_witnessed=False)
    ) for row in h.water)) for h in fixtures)
    deliberate = tuple(replace(h, water=tuple(replace(
        row, event=replace(row.event, case_specific_start=True)
    ) for row in h.water)) for h in fixtures)
    denials = tuple(replace(h, handovers=(replace(h.handovers[0], safety_interlock_denied=True), *h.handovers[1:]))
                    for h in fixtures)
    wet_b = tuple(
        replace(h, handovers=(replace(h.handovers[0], measured_recovery=False), *h.handovers[1:])) if h.offer == "B"
        else h for h in fixtures
    )
    return {
        "automatic_and_sensed_scopes_in_same_original_window": study_scope(fixtures, True, True),
        "local_match_but_national_water_missed_cutoff": study_scope(fixtures, False, True),
        "two_brands_one_owner": study_scope(tuple(replace(h, control_group="Shared") for h in fixtures), True, True),
        "automated_timer_without_actual_readiness_or_departure": study_scope(timer, True, True),
        "separately_counted_one_deliberate_start": study_scope(deliberate, False, True),
        "both_directions_of_dry_switch_and_same_shell": study_scope(tuple(
            replace(h, dry_switches_qualified_both_ways=True) for h in fixtures
        ), True, True),
        "original_safe_denial_counts_as_physical_miss": study_scope(denials, True, True),
        "missing_recovery_concentrated_in_one_offer": study_scope(wet_b, True, True),
        "water_cases_on_substituted_valve": study_scope(
            tuple(replace(h, water=tuple(replace(row, installed_configuration="unregistered") for row in h.water))
                  for h in fixtures), True, True
        ),
        "one_original_unsafe_handover_with_other_homes_passing": study_scope(
            (replace(fixtures[0], handovers=(replace(fixtures[0].handovers[0], safe=False), *fixtures[0].handovers[1:])),
             *fixtures[1:]), True, True
        ),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(examples(), indent=2))
