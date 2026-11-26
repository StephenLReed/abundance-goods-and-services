"""Resolve the prefit Ringball endpoints from frozen, independently reviewed records."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from math import isfinite
from statistics import median


START = date(2036, 7, 1)
END = date(2036, 12, 31)
EVIDENCE_CUTOFF = date(2038, 9, 30)


@dataclass(frozen=True)
class Event:
    planned_score: bool
    planned_signed_clearance_m: float | None
    reference_score: bool | None
    detector_score: bool | None
    elapsed_s: float | None
    partial_occlusion: bool = False
    rim_contact: bool = False
    reverse: bool = False
    measured_signed_clearance_m: float | None = None
    manual_override: bool = False


@dataclass(frozen=True)
class Panel:
    configuration: str
    evidence_date: date
    events: tuple[Event, ...]
    independent_blinded_synchronized_reference: bool
    first_events_preserved_and_rules_prefrozen: bool
    configuration_and_speed_equivalence_verified: bool

    def result(self):
        if not all((self.evidence_date <= EVIDENCE_CUTOFF,
                    self.independent_blinded_synchronized_reference,
                    self.first_events_preserved_and_rules_prefrozen,
                    self.configuration_and_speed_equivalence_verified)):
            return {"status": "unresolved_protocol"}
        if len(self.events) < 100:
            return {"status": "unresolved_incomplete", "observed": len(self.events)}
        events = self.events[:100]
        if sum(event.planned_score for event in events) != 50:
            return {"status": "unresolved_protocol"}
        near = {True: 0, False: 0}
        for event in events:
            clearance = event.planned_signed_clearance_m
            if clearance is not None and 0 < abs(clearance) <= .03:
                if (clearance > 0) != event.planned_score:
                    return {"status": "unresolved_protocol"}
                near[event.planned_score] += 1
        if (min(near.values()) < 10 or not all(any(getattr(event, feature) for event in events)
                for feature in ("partial_occlusion", "rim_contact", "reverse"))):
            return {"status": "unresolved_protocol"}

        known_scores = known_no_scores = known_correct = 0
        known_false_positive = known_false_negative = unusable = 0
        assigned = []
        measured_near = {True: 0, False: 0}
        near_known_correct = near_known_total = late_calls = 0
        timely_latencies = []
        possible_measured_near = {True: 0, False: 0}
        for event in events:
            timely = event.elapsed_s is not None and isfinite(event.elapsed_s) and 0 <= event.elapsed_s <= 1
            call = event.detector_score if timely else None
            unusable += call is None
            if call is not None:
                timely_latencies.append(event.elapsed_s)
            if event.detector_score is not None and event.elapsed_s is not None and event.elapsed_s > 1:
                late_calls += 1
            ref = event.reference_score
            measured = event.measured_signed_clearance_m
            measured_is_near = measured is not None and 0 < abs(measured) <= .03
            if ref is None:
                if measured_is_near:
                    possible_measured_near[measured > 0] += 1
                assigned.append((int(call is False), int(call is True)))
                continue
            known_scores += ref
            known_no_scores += not ref
            known_correct += call is ref
            known_false_positive += ref is False and call is True
            known_false_negative += ref is True and call is False
            if measured_is_near and (measured > 0) == ref:
                measured_near[ref] += 1
                near_known_total += 1
                near_known_correct += call is ref

        scores_needed = 50 - known_scores
        if not 0 <= scores_needed <= len(assigned):
            return {"status": "unresolved_actual_class_balance", "known_scores": known_scores,
                    "known_no_scores": known_no_scores, "ambiguous_reference": len(assigned)}
        bottom = known_correct + sum(no_score for no_score, _ in assigned)
        increments = sorted(score - no_score for no_score, score in assigned)
        low = bottom + sum(increments[:scores_needed])
        high = bottom + sum(increments[len(increments) - scores_needed:])
        maximum_near = {
            True: measured_near[True] + min(possible_measured_near[True], scores_needed),
            False: measured_near[False] + min(possible_measured_near[False], len(assigned) - scores_needed),
        }
        if min(maximum_near.values()) < 10:
            status = "unresolved_actual_near_edge_coverage"
        elif min(measured_near.values()) < 10:
            status = "unresolved_near_edge_reference"
        elif low >= 95:
            status = "pass"
        elif high < 95:
            status = "fail"
        else:
            status = "unresolved_reference"
        return {
            "status": status,
            "scored": len(events), "planned_near_scores": near[True], "planned_near_no_scores": near[False],
            "known_near_correct": near_known_correct, "known_near_total": near_known_total,
            "measured_near_scores": measured_near[True], "measured_near_no_scores": measured_near[False],
            "ambiguous_reference": len(assigned), "min_correct": low, "max_correct": high,
            "unusable_detector_calls": unusable, "known_false_positive": known_false_positive,
            "known_false_negative": known_false_negative, "late_calls": late_calls,
            "median_usable_call_latency_s": median(timely_latencies) if timely_latencies else None,
            "manual_overrides": sum(event.manual_override for event in events),
        }


@dataclass(frozen=True)
class Match:
    vehicle_and_cabin: str
    day: date
    evidence_date: date
    us_operated_human_occupied: bool
    verified_sustained_microgravity: bool
    approved_and_clear: bool
    play_and_scoring_independently_observed: bool
    first_team: tuple[str, str]
    second_team: tuple[str, str]
    rings: int
    deliberate_shots: int
    first_team_legal_passages: int
    second_team_legal_passages: int
    marked_clear_lane_m: float
    clear_ring_diameter_m: float
    ball_circumference_m: float
    ball_initial_kg: float
    regulation_or_mechanically_characterized_soft_ball: bool
    configuration: str = ""
    sensor_informed_live_calls: int = 0
    autonomous_physical_robot_final_live_calls: int = 0
    robot_onboard_and_received_cabin_measurements: bool = False

    def game(self):
        teams = self.first_team + self.second_team
        return (
            bool(self.vehicle_and_cabin) and START <= self.day <= END
            and self.day <= self.evidence_date <= EVIDENCE_CUTOFF
            and self.us_operated_human_occupied and self.verified_sustained_microgravity
            and self.approved_and_clear and self.play_and_scoring_independently_observed
            and len(self.first_team) == len(self.second_team) == 2 and all(teams) and len(set(teams)) == 4
            and self.rings == 1 and self.deliberate_shots >= 10
            and min(self.first_team_legal_passages, self.second_team_legal_passages) >= 1
        )

    def full(self):
        return (self.marked_clear_lane_m >= 6 and .40 <= self.clear_ring_diameter_m <= .44
                and .68 <= self.ball_circumference_m <= .70 and .410 <= self.ball_initial_kg <= .450
                and self.regulation_or_mechanically_characterized_soft_ball)


def resolve(matches, panels, *, record_complete=False):
    """A missing or contested record stays unresolved if it could change the endpoint."""
    configs = {panel.configuration: panel.result()["status"] for panel in panels}
    if len(configs) != len(panels) or "" in configs:
        raise ValueError("A frozen protocol may have only one first panel per named configuration.")
    cabins = defaultdict(list)
    for match in matches:
        if match.game():
            cabins[match.vehicle_and_cabin].append(match)

    has_game = has_full = has_sensors = has_robot = False
    possible_sensor = possible_robot = False
    by_cabin = {}

    def days(matches):
        return len({match.day for match in matches})

    for cabin, games in cabins.items():
        full = [match for match in games if match.full()]
        sensors = [match for match in full if match.configuration and match.sensor_informed_live_calls > 0]
        verified = [match for match in sensors if configs.get(match.configuration) == "pass"]
        possible = [match for match in sensors if configs.get(match.configuration) != "fail"]
        verified_robots = [match for match in verified if match.robot_onboard_and_received_cabin_measurements
                           and match.autonomous_physical_robot_final_live_calls > 0]
        possible_robots = [match for match in possible if match.robot_onboard_and_received_cabin_measurements
                           and match.autonomous_physical_robot_final_live_calls > 0]
        has_game |= days(games) >= 3
        has_full |= days(full) >= 3
        has_sensors |= days(full) >= 3 and days(verified) >= 2
        has_robot |= days(full) >= 3 and days(verified_robots) >= 2
        possible_sensor |= days(full) >= 3 and days(possible) >= 2
        possible_robot |= days(full) >= 3 and days(possible_robots) >= 2
        by_cabin[cabin] = {"playing_days": days(games), "full_days": days(full),
                           "validated_sensor_days": days(verified), "validated_robot_days": days(verified_robots)}

    def status(value, possible=False):
        return "pass" if value else "unresolved" if not record_complete or possible else "not_met"

    sensor = status(has_sensors, possible_sensor)
    return {
        "underlying_scaled_or_better_game": status(has_game), "full_without_detector_threshold": status(has_full),
        "full_with_validated_sensor_calls": sensor, "full_with_robot_final_calls": status(has_robot, possible_robot),
        "ordered_scaled": "superseded" if has_sensors else status(has_game) if sensor == "not_met" else "unresolved",
        "cabin_days": by_cabin,
    }
