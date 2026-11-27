"""Sensitivity for observational timing and venue evidence, without equipment settings."""

from itertools import product
from math import ceil, log, sqrt
from statistics import NormalDist


def audited_timing():
    for feature_lead, p95_elapsed, uncertainty in product((85,100,140,180,250),(75,110,145),(10,22,35)):
        margin=feature_lead-p95_elapsed-uncertainty
        yield dict(empirical_feature_to_lower_onset_ms=feature_lead,empirical_p95_end_to_end_ms=p95_elapsed,
                   uncertainty_margin_ms=uncertainty,illustrative_residual_ms=margin,
                   nonnegative_empirical_response_margin=margin>=0)


def observed_events():
    for exposure, prevalence, recall, false in product((2000,12000,40000,80000),(.003,.005,.01),(.88,.9,.95),(.005,.01,.02)):
        positives=exposure*prevalence
        hits=positives*recall
        unnecessary=exposure*(1-prevalence)*false
        yield dict(original_exposures=exposure,natural_prevalence=prevalence,observed_recall_assumption=recall,
                   benign_unnecessary_trigger_or_alert_assumption=false,original_expected_positive_count=round(positives,4),
                   expected_benign_indications=round(unnecessary,4),expected_positive_predictive_value=round(hits/(hits+unnecessary),7),
                   natural_exposure_for_200_expected=ceil(200/prevalence))


def contrast_precision():
    z=NormalDist().inv_cdf(.95)
    for baseline, gain, per_arm, design in product((.12,.22,.38),(.15,.2,.28,.38),(120,240,480,800),(1,1.35,1.7)):
        p=baseline*(1-gain)
        absolute=baseline-p
        lower=absolute-z*sqrt(design*(p*(1-p)+baseline*(1-baseline))/per_arm)
        yield dict(original_runs_per_arm=per_arm,relative_reduction_assumption=gain,matched_base_composite_rate=baseline,
                   modeled_predictive_composite=p,design_effect=design,one_sided_lower_absolute_gain=round(lower,7),
                   both_numeric_physical_targets=lower>0 and gain>=.20)


def rare_failures():
    for upper,design in product((.005,.001,.0001),(1,1.45,1.9)):
        n=ceil(log(.05)/log(1-upper))
        yield dict(conditional_independent_upper_target=upper,independent_equivalent_units_needed=n,
                   original_needed_at_assumed_dependence=ceil(n*design),variance_multiplier_sensitivity=design)
