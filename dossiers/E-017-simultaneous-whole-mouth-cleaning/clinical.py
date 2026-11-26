"""Exercise preregistered E-017 outcome gates using synthetic participant-level estimates."""
from dataclasses import dataclass, replace
from math import isfinite
from statistics import NormalDist

HARD_AND_GUM = ("whole_mouth", "gingival_margin")
TONGUE = ("whole_tongue", "anterior_tongue", "posterior_tongue")
CHEEKS = ("left_cheek", "right_cheek")


@dataclass(frozen=True)
class Estimate:
    region: str
    automated_minus_active: float
    standard_error: float
    comparator_improvement: float


@dataclass(frozen=True)
class ClinicalStudy:
    immediate: tuple[Estimate, ...]
    eight_week_residue: tuple[Estimate, ...]
    soft_interior: tuple[Estimate, ...]
    complete_weeks: int
    original_populations_and_versions: bool
    blinded_independent_outcomes: bool
    original_participants_retained_in_analysis: bool
    serious_tolerability_issue_unresolved: bool
    important_excess_harm: bool
    actual_tolerated_mucosal_care_observed: bool
    soft_optical_assay_valid: bool


def as_regions(rows, original_regions):
    parsed = {row.region: row for row in rows}
    if len(rows) != len(parsed) or set(parsed) != set(original_regions):
        raise ValueError("Require exactly one independently fitted record per original region")
    for row in rows:
        if not all(isfinite(v) for v in (row.automated_minus_active, row.standard_error, row.comparator_improvement)):
            raise ValueError("Region estimates and uncertainty must be finite")
        if row.standard_error <= 0:
            raise ValueError("Region standard errors must be positive")
    return parsed


def assess(study):
    z_legacy = NormalDist().inv_cdf(.975)
    # Illustrative simultaneous normal intervals. Real analyses must freeze the right
    # dependence and missing-data model before seeing outcomes.
    z_soft = NormalDist().inv_cdf(1 - .05 / (2 * (len(TONGUE) + len(CHEEKS))))
    immediate = as_regions(study.immediate, HARD_AND_GUM)
    residue = as_regions(study.eight_week_residue, HARD_AND_GUM)
    soft = as_regions(study.soft_interior, TONGUE + CHEEKS)

    def lower(row, z):
        return row.automated_minus_active - z * row.standard_error

    def upper(row, z):
        return row.automated_minus_active + z * row.standard_error

    source_ready = (
        study.original_populations_and_versions
        and study.blinded_independent_outcomes
        and study.original_participants_retained_in_analysis
        and not study.serious_tolerability_issue_unresolved
        and not study.important_excess_harm
    )
    parent_active = immediate["whole_mouth"].comparator_improvement >= 20
    parent_immediate = source_ready and parent_active and all(lower(row, z_legacy) > -10 for row in immediate.values())
    parent_residual = source_ready and study.complete_weeks >= 8 and all(
        upper(row, z_legacy) < 10 for row in residue.values()
    )
    soft_active = (soft["whole_tongue"].comparator_improvement >= 2
                   and all(soft[k].comparator_improvement >= 20 for k in CHEEKS))
    soft_endpoint = (
        source_ready
        and soft_active
        and study.actual_tolerated_mucosal_care_observed
        and study.soft_optical_assay_valid
        and all(lower(soft[k], z_soft) > -1 for k in TONGUE)
        and all(lower(soft[k], z_soft) > -10 for k in CHEEKS)
    )
    return {
        "parent_immediate_original_two_outcomes": parent_immediate,
        "parent_eight_week_residual_two_outcomes": parent_residual,
        "qualified_active_soft_comparator": soft_active,
        "all_original_soft_outcomes": soft_endpoint,
        "joint_original_clinical_evidence": parent_immediate and parent_residual and soft_endpoint,
    }


def examples():
    start = ClinicalStudy(
        immediate=(Estimate("whole_mouth", -1.1, 2.8, 25), Estimate("gingival_margin", -1.8, 2.5, 19)),
        eight_week_residue=(Estimate("whole_mouth", 3, 2, 0), Estimate("gingival_margin", 2.3, 2.3, 0)),
        soft_interior=(
            Estimate("whole_tongue", .04, .30, 2.5), Estimate("anterior_tongue", .03, .23, 1.1),
            Estimate("posterior_tongue", -.08, .25, 1.4), Estimate("left_cheek", -1, 2.1, 33),
            Estimate("right_cheek", -.5, 2.2, 28)
        ),
        complete_weeks=8,
        original_populations_and_versions=True,
        blinded_independent_outcomes=True,
        original_participants_retained_in_analysis=True,
        serious_tolerability_issue_unresolved=False,
        important_excess_harm=False,
        actual_tolerated_mucosal_care_observed=True,
        soft_optical_assay_valid=True,
    )

    def revise_region(region, **updates):
        return tuple(replace(row, **updates) if row.region == region else row for row in start.soft_interior)

    return {
        key: assess(study) for key, study in {
            "all_original_clinical_gates": start,
            "aggregate_tongue_passes_but_posterior_does_not": replace(
                start, soft_interior=revise_region("posterior_tongue", automated_minus_active=-.55)
            ),
            "optical_removal_with_no_independent_tolerated_care": replace(
                start, actual_tolerated_mucosal_care_observed=False
            ),
            "weak_cheek_control_keeps_comparison_unqualified": replace(
                start, soft_interior=revise_region("right_cheek", comparator_improvement=19.9)
            ),
            "original_eight_week_observation_missing": replace(start, complete_weeks=7),
            "unresolved_serious_event": replace(start, serious_tolerability_issue_unresolved=True)
        }.items()
    }


if __name__ == "__main__":
    import json

    print(json.dumps(examples(), indent=2))
