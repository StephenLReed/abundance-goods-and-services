"""Audit matched near-shore acknowledgment evidence separately by observation stream."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from statistics import median

CAP_SECONDS = 300
STREAMS = {"drill", "natural"}


@dataclass(frozen=True)
class OriginalPair:
    original_id: str
    operator: str
    site: str
    quarter: int
    severity_class: str
    independently_matched_visibility_weather_scope_and_staffing: bool
    origin: str
    drone_ack_seconds: Fraction | None
    fixed_view_ack_seconds: Fraction | None
    additional_drone_harmful_crossing: bool = False


def capped(value):
    if value is None:
        return Fraction(CAP_SECONDS)
    if value < 0:
        raise ValueError("Acknowledgment cannot precede the original observable indication.")
    return min(Fraction(value),Fraction(CAP_SECONDS))


def evaluate(pairs, *, primary_stream, expected_original_counts, verified_paid_e193_water_parent,
             independent_randomized_or_preregistered_natural_design, reproduced_normal_visibility_and_exposure,
             independently_reviewed_matched_inference_and_public_original_sample, lower95_gain_seconds,
             direct_receiving_clocks_and_named_acknowledgments_verified,
             no_additional_missed_handoff_or_other_material_harm_verified,
             independently_verified_parent_machine_detection=False, followup_aid=None,
             independently_verified_fixed_view_alternative=False):
    if primary_stream not in STREAMS:
        raise ValueError("Specify the original primary observation stream.")
    rows = list(pairs)
    if (len({r.original_id for r in rows})!=len(rows)
            or any(not r.original_id or not r.severity_class or r.origin not in STREAMS for r in rows)):
        raise ValueError("Reconcile original paired opportunities and their study streams.")
    primary = [r for r in rows if r.origin == primary_stream]
    cells = Counter((r.operator,r.site,r.quarter) for r in primary)
    counts = Counter((r.operator,r.quarter) for r in primary)
    evidence = (verified_paid_e193_water_parent and independent_randomized_or_preregistered_natural_design
                and reproduced_normal_visibility_and_exposure and independently_reviewed_matched_inference_and_public_original_sample
                and direct_receiving_clocks_and_named_acknowledgments_verified and cells==expected_original_counts
                and len({r.site for r in primary})>=4 and len({r.operator for r in primary})>=2
                and set(counts)=={(r.operator,q) for r in primary for q in (2,3)}
                and all(n>=50 for n in counts.values())
                and all({r.quarter for r in primary if r.site==site}=={2,3} for _,site,_ in cells)
                and all(r.independently_matched_visibility_weather_scope_and_staffing for r in primary))
    drone = [capped(r.drone_ack_seconds) for r in primary]
    fixed = [capped(r.fixed_view_ack_seconds) for r in primary]
    treated, comparator = (median(drone),median(fixed)) if primary else (None,None)
    delta = comparator-treated if primary else None
    if delta is not None and lower95_gain_seconds is not None and lower95_gain_seconds>delta:
        raise ValueError("Reported lower bound exceeds the observed delay improvement.")
    drone_misses = sum(r.drone_ack_seconds is None or r.drone_ack_seconds > CAP_SECONDS for r in primary)
    control_misses = sum(r.fixed_view_ack_seconds is None or r.fixed_view_ack_seconds > CAP_SECONDS for r in primary)
    no_additional_harm = (no_additional_missed_handoff_or_other_material_harm_verified
                          and not any(r.additional_drone_harmful_crossing for r in rows)
                          and drone_misses<=control_misses)
    if not evidence or lower95_gain_seconds is None or comparator in (None,0):
        main = None
    else:
        main = delta>=15 and delta/comparator>=Fraction(1,5) and lower95_gain_seconds>0 and no_additional_harm
    return dict(exact=main,primary_observed_stream=primary_stream,natural_pair_count=sum(r.origin=="natural" for r in rows),
                drill_pair_count=sum(r.origin=="drill" for r in rows),same_stream_strata=counts,
                drone_median_seconds=treated,comparator_median_seconds=comparator,
                absolute_gain_seconds=delta,cap_seconds=CAP_SECONDS,drone_misses=drone_misses,
                comparator_misses=control_misses,
                more_rapid_correct_physical_aid=(aid_status(followup_aid, {r.original_id for r in primary}, primary_stream)
                                                if main else main),
                independent_machine_detection=bool(verified_paid_e193_water_parent and independently_verified_parent_machine_detection),
                ordered_fixed_view=main is False and independently_verified_fixed_view_alternative)


@dataclass(frozen=True)
class AidReview:
    original_pair_ids: frozenset[str]
    source_stream: str
    comparator_clinically_correct_aid_median_seconds: Fraction
    drone_clinically_correct_aid_median_seconds: Fraction
    independent_safe_original_target_and_censoring: bool


def aid_status(review, expected, stream):
    if (review is None or not review.independent_safe_original_target_and_censoring
            or review.source_stream != stream or review.original_pair_ids != expected):
        return None
    normal = review.comparator_clinically_correct_aid_median_seconds
    drone = review.drone_clinically_correct_aid_median_seconds
    if normal <= 0 or drone < 0:
        raise ValueError("Invalid elapsed time for the original correct-aid outcomes.")
    return drone <= normal*Fraction(4,5)
