"""Score original fruit and preparation outcomes at independently operating venues."""

from collections import Counter
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Attempt:
    fruit_id: str
    source_lot: str
    outside_curve_cm: float
    independently_verified_exact_sweet_seedless_grade: bool
    ripe_intact_eligible_and_frozen_original: bool
    minutes: float | None
    pulp_retained_ratio: float
    sanitation_ok_and_no_human_steadying: bool
    no_peel_or_detached_fragment: bool
    longest_new_crack_mm: float
    measured_depth_of_qualifying_new_crack_mm: float
    compression_discoloration_pulp_share: float
    inspected_at_delivery_and_after_four_hours: bool

    def passes(self, *, exact=False):
        values=(self.outside_curve_cm,self.pulp_retained_ratio,self.longest_new_crack_mm,
                self.measured_depth_of_qualifying_new_crack_mm,self.compression_discoloration_pulp_share)
        return (all(isfinite(x) for x in values) and self.ripe_intact_eligible_and_frozen_original
                and self.outside_curve_cm >= (60.96 if exact else 40)
                and (not exact or self.independently_verified_exact_sweet_seedless_grade)
                and self.minutes is not None and isfinite(self.minutes) and 0 < self.minutes <= 5
                and self.pulp_retained_ratio >= .95 and self.sanitation_ok_and_no_human_steadying
                and self.no_peel_or_detached_fragment and not (self.longest_new_crack_mm >= 10
                      and self.measured_depth_of_qualifying_new_crack_mm >= 3)
                and self.compression_discoloration_pulp_share <= .02
                and self.inspected_at_delivery_and_after_four_hours)


@dataclass(frozen=True)
class Venue:
    operator: str
    installation: str
    enrolled_attempts: tuple[Attempt,...]
    actual_original_matched_human_reference_count: int
    ten_reference_fruits_in_each_of_three_matched_lots: bool
    independent_and_permitted_food_service_and_frozen_cohorts: bool
    unmodified_general_device_without_specific_fixture: bool
    unrelated_preparation_tasks_independently_verified: int
    ordinary_paying_weeks: int
    paid_original_first_cohort_independently_spans_period: bool

    def qualifies(self, *, exact=False, general=False, paid=False):
        lots=Counter(fruit.source_lot for fruit in self.enrolled_attempts)
        n=len(self.enrolled_attempts)
        return (self.independent_and_permitted_food_service_and_frozen_cohorts
                and n>=50 and len({f.fruit_id for f in self.enrolled_attempts})==n
                and sum(n>=10 for n in lots.values())>=3
                and self.actual_original_matched_human_reference_count>=50 and self.ten_reference_fruits_in_each_of_three_matched_lots
                and (not general or self.unmodified_general_device_without_specific_fixture
                     and self.unrelated_preparation_tasks_independently_verified>=3)
                and (not paid or (self.ordinary_paying_weeks>=12 and self.paid_original_first_cohort_independently_spans_period))
                and sum(row.passes(exact=exact) for row in self.enrolled_attempts)>=.90*n)


def qualifies(venues, *, exact=False, general=False, paid=False):
    originals = [f.fruit_id for v in venues for f in v.enrolled_attempts]
    return (len(venues)>=(3 if paid else 2) and len(set(originals))==len(originals)
            and len({v.operator for v in venues})==len({v.installation for v in venues})==len(venues)
            and all(v.qualifies(exact=exact,general=general,paid=paid) for v in venues))
