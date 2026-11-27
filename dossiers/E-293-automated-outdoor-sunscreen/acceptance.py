"""Audit real product placement, original consent, and distinct exposure limits."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from math import inf
from statistics import median

MIN_COVERAGE_DELTA = -Fraction(1,20)
MIN_MASS_RATIO = Fraction(19,20)


@dataclass(frozen=True)
class OriginalSession:
    original_id: str
    operator: str
    site: str
    quarter: int
    actual_time_to_end_seconds_including_recovery: Fraction | None
    lawful_same_labeled_product_and_zone: bool
    participant_withdrew_or_aborted: bool
    stopped_within_authorized_procedure: bool
    independently_accepted_real_formulation_and_placement: bool
    exposure_and_excluded_zones: bool | None
    attended_or_witnessed_actual_scope: bool

    def individually_accepted(self):
        return (self.lawful_same_labeled_product_and_zone and not self.participant_withdrew_or_aborted
                and self.independently_accepted_real_formulation_and_placement and self.exposure_and_excluded_zones is True
                and self.attended_or_witnessed_actual_scope and self.actual_time_to_end_seconds_including_recovery is not None)


@dataclass(frozen=True)
class AggregateReview:
    cohort_original_ids: frozenset[str]
    prespecified_absolute_safety_observation_verified: bool
    real_product_nondestructive_method_calibrated_and_validated: bool
    independent_same_scope_trained_reference: bool
    adjudicated_consented_skin_zones_weather_tones_and_cleaning: bool
    documented_comparator_deposition_mass_mg: Fraction
    documented_equipment_deposition_mass_mg: Fraction
    point_difference_in_coverage: Fraction
    coverage_one_sided_lower_95: Fraction | None


def evaluate(rows, review, *, original_site_counts, independently_verified_parent_rail,
             independently_verified_ordinary_comparable_original_scope,
             mechanism, independent_human_or_assisted_alternative_verified=False):
    """An alternative fixture may use the same material test with an independently qualifying service frame."""
    if mechanism not in {"rail", "other_physical_automation"}:
        raise ValueError("Specify the exact mechanism assessed in this frozen frame.")
    sessions = list(rows)
    ids = {p.original_id for p in sessions}
    if (len(ids)!=len(sessions) or any(not p.original_id or p.quarter not in (2,3) for p in sessions)
            or any(p.actual_time_to_end_seconds_including_recovery is not None
                   and p.actual_time_to_end_seconds_including_recovery<0 for p in sessions)):
        raise ValueError("Reconcile the original sessions, observation periods and nonnegative elapsed times.")
    original = Counter((r.operator,r.site,r.quarter) for r in sessions)
    actual = Counter((r.operator,r.site,r.quarter) for r in sessions if r.individually_accepted())
    established = (bool(sessions) and original==original_site_counts and independently_verified_ordinary_comparable_original_scope
                   and len({p.site for p in sessions})>=4 and len({p.operator for p in sessions})>=2
                   and {r.quarter for r in sessions}=={2,3})
    parent_verified = independently_verified_parent_rail if mechanism=="rail" else True
    times = [p.actual_time_to_end_seconds_including_recovery
             if p.individually_accepted() else inf for p in sessions]
    elapsed = median(times) if times else None
    individual_gate = (bool(sessions) and sum(actual.values())*10 >= len(sessions)*9
                       and all(actual[key]*10 >= n*9 for key,n in original.items()))
    known_exposure_breach = any(p.exposure_and_excluded_zones is False
                                or (p.participant_withdrew_or_aborted and not p.stopped_within_authorized_procedure) for p in sessions)
    all_limits_verified = bool(sessions) and all(p.exposure_and_excluded_zones is True for p in sessions)
    complete_review = (review is not None and review.cohort_original_ids==ids
                       and review.prespecified_absolute_safety_observation_verified
                       and review.real_product_nondestructive_method_calibrated_and_validated
                       and review.independent_same_scope_trained_reference
                       and review.adjudicated_consented_skin_zones_weather_tones_and_cleaning)
    status = None
    mass_ratio = None
    if parent_verified is False or known_exposure_breach:
        status = False
    elif established and parent_verified and all_limits_verified and complete_review:
        baseline_mass = review.documented_comparator_deposition_mass_mg
        device_mass = review.documented_equipment_deposition_mass_mg
        lower = review.coverage_one_sided_lower_95
        if (baseline_mass<0 or device_mass<0 or not -1<=review.point_difference_in_coverage<=1
                or (lower is not None and lower>review.point_difference_in_coverage)):
            raise ValueError("Invalid independent comparator mass or placement bounds.")
        mass_ratio = Fraction(device_mass,baseline_mass) if baseline_mass else None
        if mass_ratio is not None and lower is not None:
            status = (individual_gate and elapsed<=120 and mass_ratio>=MIN_MASS_RATIO and lower>=MIN_COVERAGE_DELTA)
    exact = status if mechanism=="rail" else None
    return dict(exact_rail=exact,physically_automated_placement=status,
                ordered_assisted=exact is False and independent_human_or_assisted_alternative_verified,
                placement_accepted_count=sum(actual.values()),original_opportunities=len(sessions),
                known_exposure_breach=known_exposure_breach,all_absolute_limits_verified=all_limits_verified,
                inclusive_median_seconds=elapsed,mass_ratio=mass_ratio)
