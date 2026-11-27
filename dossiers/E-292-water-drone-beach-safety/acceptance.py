"""Audit matched near-shore acknowledgment evidence separately by observation stream."""

from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from statistics import median

CAP_SECONDS = 300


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


def evaluate(pairs, *, primary_stream, expected_original_cells, verified_paid_e193_water_parent,
             independent_randomized_or_preregistered_natural_design, reproduced_normal_visibility_and_exposure,
             peer_reviewed_matched_inference_and_public_original_sample, lower95_gain_seconds,
             direct_receiving_clocks_and_named_acknowledgments_verified,
             no_additional_missed_handoff_or_other_material_harm_verified):
    if primary_stream not in {"drill","natural"}:
        raise ValueError("Specify the original primary observation stream.")
    rows = list(pairs)
    if (len({r.original_id for r in rows})!=len(rows)
            or any(not r.original_id or not r.severity_class or r.origin not in {"drill","natural"} for r in rows)):
        raise ValueError("Reconcile original paired opportunities and their study streams.")
    primary = [r for r in rows if r.origin == primary_stream]
    cells = {(r.operator,r.site,r.quarter) for r in primary}
    counts = Counter((r.operator,r.quarter) for r in primary)
    evidence = (verified_paid_e193_water_parent and independent_randomized_or_preregistered_natural_design
                and reproduced_normal_visibility_and_exposure and peer_reviewed_matched_inference_and_public_original_sample
                and direct_receiving_clocks_and_named_acknowledgments_verified and cells==expected_original_cells
                and len({r.site for r in primary})>=4 and len({r.operator for r in primary})>=2
                and {r.quarter for r in primary}=={2,3} and all(n>=50 for n in counts.values())
                and all(r.independently_matched_visibility_weather_scope_and_staffing for r in primary))
    drone = [capped(r.drone_ack_seconds) for r in primary]
    fixed = [capped(r.fixed_view_ack_seconds) for r in primary]
    treated, comparator = (median(drone),median(fixed)) if primary else (None,None)
    delta = comparator-treated if primary else None
    if delta is not None and lower95_gain_seconds is not None and lower95_gain_seconds>delta:
        raise ValueError("Reported lower bound exceeds the observed delay improvement.")
    no_additional_harm = (no_additional_missed_handoff_or_other_material_harm_verified
                          and not any(r.additional_drone_harmful_crossing for r in rows)
                          and sum(t>=CAP_SECONDS for t in drone)<=sum(t>=CAP_SECONDS for t in fixed))
    if not evidence or lower95_gain_seconds is None or comparator in (None,0):
        main = None
    else:
        main = delta>=15 and delta/comparator>=Fraction(1,5) and lower95_gain_seconds>0 and no_additional_harm
    return dict(exact=main,primary_observed_stream=primary_stream,natural_pair_count=sum(r.origin=="natural" for r in rows),
                drill_pair_count=sum(r.origin=="drill" for r in rows),same_stream_strata=counts,
                drone_median_seconds=treated,comparator_median_seconds=comparator,
                absolute_gain_seconds=delta,cap_seconds=CAP_SECONDS)
