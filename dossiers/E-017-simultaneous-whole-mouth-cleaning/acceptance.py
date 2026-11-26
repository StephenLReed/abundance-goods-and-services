"""Score synthetic E-017 physical concurrence with original elapsed time."""
from collections import defaultdict
from dataclasses import dataclass, replace
from math import isfinite

TREATMENT_GROUPS = (
    ("upper_teeth", "lower_teeth"),
    ("upper_gingival_margin", "lower_gingival_margin"),
    ("tongue", "left_cheek", "right_cheek"),
)
REGIONS = frozenset(region for group in TREATMENT_GROUPS for region in group)


@dataclass(frozen=True)
class Segment:
    start_ms: int
    end_ms: int
    region: str
    normalized_effective_rate: float
    measured_relevant_work: bool = True


@dataclass(frozen=True)
class Cycle:
    purposeful_handling_ms: int
    safe_withdrawal_ms: int
    stable_single_insertion: bool
    hand_guided_or_finished: bool
    one_hand_supported_without_direction: bool
    secondary_user_side_instrument: bool
    original_hardware_and_fit_verified: bool
    bench_equivalence_and_sensor_sensitivity_verified: bool
    safety_and_tolerance_verified: bool
    independent_region_treatment_verified: bool
    original_measured_work: tuple[Segment, ...]


def working_traces(event):
    """Keep only independently verified physical work, with no double counting by region."""
    by_region = defaultdict(list)
    for period in event.original_measured_work:
        if period.region not in REGIONS:
            raise ValueError(f"Unknown preregistered region {period.region}")
        if not event.purposeful_handling_ms <= period.start_ms < period.end_ms <= event.safe_withdrawal_ms:
            raise ValueError("A treatment interval is outside the original elapsed session")
        if not isfinite(period.normalized_effective_rate) or period.normalized_effective_rate < 0:
            raise ValueError("Use finite nonnegative measured work")
        if period.measured_relevant_work and period.normalized_effective_rate > 0:
            by_region[period.region].append(period)
    for region, periods in by_region.items():
        periods.sort(key=lambda item: item.start_ms)
        if any(left.end_ms > right.start_ms for left, right in zip(periods, periods[1:])):
            raise ValueError(f"Overlapping records for {region} count treatment twice")
    return by_region


def common_runs(traces):
    boundaries = sorted({t for periods in traces.values() for p in periods for t in (p.start_ms, p.end_ms)})
    start = None
    accumulated = defaultdict(float)
    for left, right in zip(boundaries, boundaries[1:]):
        work = {
            region: next((p.normalized_effective_rate for p in traces.get(region, ())
                          if p.start_ms <= left and right <= p.end_ms), 0)
            for region in REGIONS
        }
        if all(work.values()):
            if start is None:
                start = left
            for region, amount in work.items():
                accumulated[region] += amount * (right - left) / 1000
        elif start is not None:
            yield start, left, dict(accumulated)
            start = None
            accumulated.clear()
    if start is not None:
        yield start, boundaries[-1], dict(accumulated)


def cycle_score(event, region_effect_minimum):
    """Measured work units are pre-normalized by region and compared within each group."""
    elapsed = event.safe_withdrawal_ms - event.purposeful_handling_ms
    traces = working_traces(event)
    full_dose = {
        region: sum(p.normalized_effective_rate * (p.end_ms - p.start_ms) / 1000 for p in traces.get(region, ()))
        for region in REGIONS
    }
    groups = tuple(tuple(sorted(group)) for group in TREATMENT_GROUPS)
    full_group_dose = [sum(full_dose[r] for r in group) for group in groups]
    runs = list(common_runs(traces))
    qualifying = [
        (start, end)
        for start, end, dose in runs
        if end-start >= 5000
        and all(dose[r] >= region_effect_minimum[r] for r in REGIONS)
        and all(sum(dose[r] for r in group) >= .20 * total for group, total in zip(groups, full_group_dose, strict=True))
    ]
    original_verified_effect = (
        event.original_hardware_and_fit_verified
        and event.bench_equivalence_and_sensor_sensitivity_verified
        and event.safety_and_tolerance_verified
        and event.independent_region_treatment_verified
        and all(full_dose[region] >= region_effect_minimum[region] for region in REGIONS)
    )
    same_insertion = (
        event.stable_single_insertion and not event.hand_guided_or_finished
        and event.one_hand_supported_without_direction and not event.secondary_user_side_instrument
    )
    strict = 0 < elapsed <= 240_000 and original_verified_effect and same_insertion and bool(qualifying)
    return {
        "first_handling_to_safe_withdrawal_ms": elapsed,
        "longest_credible_all_group_overlap_ms": max((end-start for start, end, _ in runs), default=0),
        "longest_qualifying_shared_dose_ms": max((end-start for start, end in qualifying), default=0),
        "compact_one_cycle_automated_regions": 0 < elapsed <= 240_000 and original_verified_effect and same_insertion,
        "compact_concurrent_score": strict,
        "strictly_under_one_minute": strict and elapsed < 60_000,
        "four_minute_matched_multistep_physical_scope": 0 < elapsed <= 240_000 and original_verified_effect
    }


def reference_cycle():
    spans = ((11000, 41000), (13000, 39000), (14000, 31000))
    periods = [
        Segment(start, end, region, 1)
        for (start, end), regions in zip(spans, TREATMENT_GROUPS, strict=True)
        for region in regions
    ]
    return Cycle(5000, 62000, True, False, True, False, True, True, True, True, tuple(periods))


def examples():
    original = reference_cycle()
    # The numbers are synthetic normalized reference units and define no hardware/user settings.
    minimum = dict.fromkeys(REGIONS, 1.0)
    late = tuple(
        replace(p, start_ms=37000, end_ms=54000) if p.region in TREATMENT_GROUPS[2] else p
        for p in original.original_measured_work
    )
    no_work = tuple(
        replace(p, measured_relevant_work=False) if p.region == "left_cheek" else p
        for p in original.original_measured_work
    )
    low_overlap_dose = tuple(
        Segment(p.start_ms, 39000, p.region, .15) if p.region in TREATMENT_GROUPS[2] else p
        for p in original.original_measured_work
    ) + tuple(Segment(39000, 59000, region, 1.0) for region in TREATMENT_GROUPS[2])
    return {
        name: cycle_score(row, minimum) for name, row in {
            "full_17_seconds": original,
            "physical_regions_treated_with_only_two_seconds_common": replace(original, original_measured_work=late),
            "same_timer_but_no_measured_left_cheek_work": replace(original, original_measured_work=no_work),
            "continuous_overlap_with_too_small_a_fraction_of_delivered_work": replace(
                original, original_measured_work=low_overlap_dose
            ),
            "same_result_with_manual_reposition": replace(original, hand_guided_or_finished=True),
            "same_result_with_secondary_tool": replace(original, secondary_user_side_instrument=True),
            "exactly_sixty_seconds_from_first_handling": replace(original, safe_withdrawal_ms=65000),
            "safety_or_original_fit_unverified": replace(original, original_hardware_and_fit_verified=False)
        }.items()
    }


if __name__ == "__main__":
    import json

    print(json.dumps(examples(), indent=2))
