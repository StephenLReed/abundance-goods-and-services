"""Audit assignment patterns, experimental priority cues and editorial quality."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Desk:
    independent_controller: str
    market: str
    original_pairs: int
    high_field_reports: int
    routine_field_reports: int
    high_remote_priority: int
    routine_remote_priority: int
    matched_event_frame_independently_verified: bool

    def counts(self, field):
        return (self.high_field_reports, self.routine_field_reports) if field else (
            self.high_remote_priority, self.routine_remote_priority)


@dataclass(frozen=True)
class Quality:
    original_major_events: int
    original_salient_facts: int
    facts_correct_and_present: int
    unresolved_material_errors_after_24_hours: int
    assigned_missing_items_retained_independent_adjudication: bool

    def qualifies(self):
        return (self.original_major_events >= 90 and self.original_salient_facts >= self.original_major_events
                and .9 * self.original_salient_facts <= self.facts_correct_and_present <= self.original_salient_facts
                and self.unresolved_material_errors_after_24_hours == 0
                and self.assigned_missing_items_retained_independent_adjudication)


@dataclass(frozen=True)
class Audience:
    adults_per_arm: tuple[int, int, int]
    randomized_matched_conditions_and_original_strata: bool
    field_difference: float
    field_simultaneous_lower: float
    explicit_priority_difference: float
    explicit_priority_simultaneous_lower: float

    def qualifies(self, field):
        diff, lower = (self.field_difference, self.field_simultaneous_lower) if field else (
            self.explicit_priority_difference, self.explicit_priority_simultaneous_lower)
        return (len(self.adults_per_arm) == 3 and min(self.adults_per_arm) >= 400
                and self.randomized_matched_conditions_and_original_strata and .10 <= diff <= 1 and 0 < lower <= diff)


def qualifies(desks, adjusted_positive, trial, quality, *, field=True):
    if (len({d.independent_controller for d in desks}) < 3 or len({d.market for d in desks}) < 2
            or any(d.original_pairs < 30 or not d.matched_event_frame_independently_verified for d in desks)
            or not adjusted_positive or not trial.qualifies(field) or not all(q.qualifies() for q in quality)
            or len(quality) != 2):
        return False
    tallies = [(*d.counts(field), d.original_pairs) for d in desks]
    if any(not (0 <= high <= total and 0 <= routine <= total) for high, routine, total in tallies):
        return False
    size = sum(total for _, _, total in tallies)
    return (sum(high for high, _, _ in tallies) >= .60 * size and
            sum(routine for _, routine, _ in tallies) <= .35 * size and
            sum(high - routine >= .20 * total for high, routine, total in tallies) >= 2)
