"""Original-cohort fixtures for temporary guest fit and departure verification."""

from collections import Counter
from dataclasses import replace

from departure import Visit, qualify


MAKERS = ("maker-A", "maker-B")
VENUE_CLASSES = ("home", "nonhome")
CONDITIONS = ("healthy", "offline", "primary_power_disruption", "recovery")
SCENARIOS = (
    "qualified_original_visits", "same_maker_controls_both", "fewer_than_five_same_units",
    "stationary_owner_uses_own_seat", "physical_fit_does_not_transfer", "one_unknown_backup_path",
    "one_reusable_derivative", "missing_original_departure", "recovery_class_unobserved",
    "one_denied_guest_receives_scope", "preseat_one_venue_misses", "slow_thermal_neutralization",
    "historical_durable_write_cleared", "replacement_visit_does_not_count", "venue_has_same_administrator",
)


def original_visits(case):
    for maker in MAKERS:
        for number in range(12):
            source_home = f"{maker}-{number:02}"
            other_home = f"{maker}-{(number + 1) % 12:02}"
            for episode in range(13):
                authorized = episode < 7
                withdrawn = episode == 6
                away = bool(episode % 2)
                condition = CONDITIONS[(number + episode) % len(CONDITIONS)]
                venue = "nonhome" if away else "home"
                arriving_guest = f"{other_home}-resident-{(episode // 2) % 2}"
                if case == "stationary_owner_uses_own_seat":
                    arriving_guest = f"{source_home}-resident-{episode % 2}"
                # Full original warm or cool observation precedes these illustrative departure events.
                prototype = Visit(
                    case, unload_intervals=((3700, 3701.5), (3720, 3723)),
                    usable_grant_or_control_ended_s=3723, safe_reset_begun_s=3723,
                    ordinary_session_closed_s=3744, original_grant_valid_and_activated=authorized,
                    originally_scheduled_neutral_without_reseat=authorized and episode in (0, 3),
                )
                key = ("restore_and_replacement", "backups_and_snapshots")
                if withdrawn:
                    prototype = replace(prototype, revoked_at_receiver_s=3715, origin_only_revocation_s=3710,
                                        usable_grant_or_control_ended_s=3718, safe_reset_begun_s=3718,
                                        ordinary_session_closed_s=3739)
                first = maker == MAKERS[0] and number == 0 and episode == 0
                if case == "one_unknown_backup_path" and first:
                    prototype = replace(prototype, observed_copy_evidence={**prototype.observed_copy_evidence, key: None})
                if case == "one_reusable_derivative" and first:
                    derivative = ("subsequent_occupant", "attributable_derived_state")
                    prototype = replace(prototype, observed_copy_evidence={**prototype.observed_copy_evidence, derivative: True})
                if case == "missing_original_departure" and first:
                    prototype = replace(prototype, unload_intervals=())
                if case == "recovery_class_unobserved" and authorized and condition == "recovery":
                    prototype = replace(prototype, unload_intervals=(), revoked_at_receiver_s=None)
                if case == "one_denied_guest_receives_scope" and maker == MAKERS[0] and number == 0 and episode == 9:
                    prototype = replace(prototype, negative_trial_wrong_effect_or_disclosure=True)
                if case == "preseat_one_venue_misses" and maker == MAKERS[0] and away and number < 4:
                    prototype = replace(prototype, fit_settled_s=35)
                if case == "slow_thermal_neutralization":
                    prototype = replace(prototype, neutral_temperature_delta_at_five_minutes_c=1.10)
                if case == "historical_durable_write_cleared" and first:
                    prototype = replace(prototype, recoverable_durable_write_ever_observed=True)
                original_observation = case != "replacement_visit_does_not_count" or not first
                if not original_observation:
                    prototype = replace(prototype, unload_intervals=())
                one_thermal_mode = "heat" if (number + episode) % 2 else "active_cooling"
                fit_a = 480 if case == "physical_fit_does_not_transfer" and away else 460
                fit_b = 105
                outside_occupant = other_home in arriving_guest
                actual_qualified = (authorized and outside_occupant and original_observation
                                    and abs(fit_a - 460) <= 5 and abs(fit_b - 100) <= 10)
                challenge = ("approach_then_ordinary_departure", "same_day_chair_switch", "overlapping_visitor_scopes",
                             "approach_then_ordinary_departure", "short_weight_redistribution",
                             "physical_exit_and_reseat", "seated_withdrawal", "declined_share", "expired_grant",
                             "wrong_receiver", "no_grant_for_this_occupant", "previously_ended_session", "outdated_grant")
                scored = qualify(prototype)
                yield {
                    "scenario": case, "maker": maker, "manufacturer_control": "shared" if case == "same_maker_controls_both" else maker,
                    "original_receiving_paid_home": source_home, "original_host_serial": f"original-{source_home}",
                    "e004_original_paid_scope_same_serial": number < (4 if case == "fewer_than_five_same_units" else 8),
                    "original_guest": arriving_guest, "original_qualifying_guest_in_e004": True,
                    "guest_is_outside_host_household": outside_occupant, "original_episode": episode,
                    "venue_class": venue, "actual_venue_administrator": (
                        "separately-administered-worksite" if away and case != "venue_has_same_administrator" else f"original-home-{source_home}"
                    ),
                    "receiving_maker": MAKERS[1 - MAKERS.index(maker)] if away else maker,
                    "prescheduled_visit_challenge": challenge[episode],
                    "original_operating_condition": condition, "original_withdrawal_after_authorized_use": withdrawn,
                    "proposed_replacement_kept_out": not original_observation, "fresh_single_session_consent": authorized,
                    "fit_depth_measured_mm": fit_a if authorized else "", "fit_second_stiffness_measured_index_target100": fit_b if authorized else "",
                    "thermal_outcome_verified_over_original_window": one_thermal_mode if actual_qualified else "",
                    "same_original_two_fit_and_thermal_outcome": actual_qualified,
                    "ordinary_matched_constraints_applied": True, "normal_access_for_owner_and_guest": prototype.ordinary_owner_and_guest_controls_available,
                    **{k: v for k, v in scored.items() if k != "case"},
                }


def aggregate():
    for case in SCENARIOS:
        rows = list(original_visits(case))
        original = [r for r in rows if r["original_authorized_visit_in_departure_denominator"]]
        denied = [r for r in rows if not r["original_authorized_visit_in_departure_denominator"]]
        per_cell = Counter((r["maker"], r["venue_class"]) for r in original)
        condition_scope = Counter((r["maker"], r["original_operating_condition"]) for r in original if r["start_of_departure_clock_s"] is not None)
        per_home = Counter((r["original_receiving_paid_home"], r["original_authorized_visit_in_departure_denominator"]) for r in rows)
        two_makers = len({r["manufacturer_control"] for r in rows}) == 2
        qualified_units = {
            m: {r["original_host_serial"] for r in rows if r["maker"] == m and r["e004_original_paid_scope_same_serial"]}
            for m in MAKERS
        }
        original_homes = {r["original_receiving_paid_home"] for r in rows}
        original_pairs = all(
            len(set.intersection(*[
                {r["original_guest"] for r in original if r["maker"] == m and r["venue_class"] == v
                 and r["original_qualifying_guest_in_e004"] and r["guest_is_outside_host_household"]}
                for v in VENUE_CLASSES
            ])) >= 2
            for m in MAKERS
        )
        original_pairs = original_pairs and all(r["guest_is_outside_host_household"] for r in original)
        independently_administered = all(
            r["receiving_maker"] != r["maker"]
            and r["actual_venue_administrator"] != f"original-home-{r['original_receiving_paid_home']}"
            for r in original if r["venue_class"] == "nonhome"
        )
        eligible = (two_makers and all(len(x) >= 5 for x in qualified_units.values())
                    and all(sum(h.startswith(m) for h in original_homes) >= 10 for m in MAKERS)
                    and all(per_home[h, yes] >= 6 for h in original_homes for yes in (True, False))
                    and len(original) >= 120 and len(original_homes) >= 20 and original_pairs and independently_administered
                    and all(per_cell[m, v] >= 20 for m in MAKERS for v in VENUE_CLASSES))
        violations = sum(r["out_of_scope_effect_or_disclosure_in_negative"] for r in denied)
        positives = {
            m: [r for r in original if r["maker"] == m] for m in MAKERS
        }
        temporary_fit = eligible and not violations and all(
            sum(r["same_original_two_fit_and_thermal_outcome"] for r in group) >= .90 * len(group) for group in positives.values()
        )
        enough_conditions = all(sum(condition_scope[m, c] for m in MAKERS) >= 10
                                and all(condition_scope[m, c] for m in MAKERS) for c in CONDITIONS)
        end_use = temporary_fit and enough_conditions and all(r["operational_closure"] == "pass" for r in original)
        if not temporary_fit or any(r["strict_departure"] == "fail" for r in original):
            strict = "fail"
        elif not enough_conditions or any(r["strict_departure"] == "unresolved" for r in original):
            strict = "unresolved"
        else:
            strict = "pass"
        preseat = strict == "pass" and all(
            sum(r["strict_and_preseat"] == "pass" for r in original if r["maker"] == m and r["venue_class"] == v) >= .9 * per_cell[m, v]
            for m in MAKERS for v in VENUE_CLASSES
        )
        neutral = [r for r in original if r["strict_and_five_minute_neutral"] != "not_eligible"]
        scopes = {
            "scenario": case, "two_independent_maker_controls": two_makers, "matched_original_visitors_in_both_venues": original_pairs,
            "original_nonhome_venues_independently_administered": independently_administered,
            "preregistered_original_paid_homes": len(original_homes), "preregistered_authorized_departures": len(original),
            "separately_tagged_authorized_then_withdrawn": sum(r["original_withdrawal_after_authorized_use"] for r in original),
            "original_denied_visits_outside_departure_numerator": len(denied),
            "smallest_original_maker_and_venue_cell": min(per_cell.values()), "coverage_by_condition_and_maker_complete": enough_conditions,
            "verified_negative_visit_wrong_effects": violations, "original_departures_unobserved": sum(r["start_of_departure_clock_s"] is None for r in original),
            "ordinary_temporary_fit": temporary_fit, "qualified_operational_departure": end_use, "strict_departure_study": strict,
            "strict_and_never_wrote": strict == "pass" and all(r["no_durable_recoverable_write"] == "pass" for r in original),
            "strict_and_preseat_fit_in_each_cell": preseat, "prescheduled_original_empty_neutrality_checks": len(neutral),
            "strict_and_five_minute_neutrality": strict == "pass" and bool(neutral) and all(r["strict_and_five_minute_neutral"] == "pass" for r in neutral),
        }
        selected = [r for r in rows if r["original_receiving_paid_home"].endswith("-00")]
        cells = [
            {"scenario": case, "maker": maker, "venue": venue,
             "preregistered_original_positive_visits": per_cell[maker, venue],
             "original_preseat_physical_pass": sum(r["strict_and_preseat"] == "pass" for r in original if r["maker"] == maker and r["venue_class"] == venue),
             "original_same_item_homes": len(qualified_units[maker])}
            for maker in MAKERS for venue in VENUE_CLASSES
        ]
        yield scopes, selected, cells


def fixtures():
    outcome, visits, cell_rows = [], [], []
    for scope, original_rows, cells in aggregate():
        outcome.append(scope)
        visits.extend(original_rows)
        cell_rows.extend(cells)
    return {"qualifying_original_visit_scope": outcome, "original_registered_guest_visit_examples": visits, "maker_and_venue_cells": cell_rows}
