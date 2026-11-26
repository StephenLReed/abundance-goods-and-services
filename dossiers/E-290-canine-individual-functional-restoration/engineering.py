"""Approved forecasts and transparent tail-candidate timing sensitivities."""

from itertools import product


def approved_forecast():
    for case, age, restored, exact, moderate in (
            ("restricted", 5.674000, .051066, .002194, 29.704823),
            ("central", 18.707000, .636038, .119510, 50.168864),
            ("fast_transfer", 49.720000, 7.955200, 5.263316, 70.764042)):
        yield dict(scenario=case, upstream_verified_age30_pct=age, sustained_restoration_at30_pct=restored,
                   sustained_restoration_at34_pct=exact, ordered_moderate_improvement_pct=moderate)


def availability():
    for candidates, estimated_individual_response, common_access_loss in product((0,5,20,50,100),(.001,.002,.01,.015),(0,.30)):
        success = 1 - (1-estimated_individual_response)**candidates
        yield dict(hypothetical_verified_eligible_candidates=candidates,
                   hypothetical_per_animal_qualified_response=estimated_individual_response,
                   common_access_loss=common_access_loss, one_or_more_if_independent=round(success,8),
                   one_or_more_with_common_loss_stress=round(success*(1-common_access_loss),8))


def variance():
    """Illustrative four-domain repeat readings, independent of clinical thresholds."""
    for baseline, after, session_sd in product((5,9), (26,35,50), (5,10,15)):
        mean_difference = after-baseline
        # Two readings per phase, equal and independent error adds the variances of the two means.
        yield dict(baseline_mean_percentile_points=baseline, after_mean_percentile_points=after,
                   selected_single_test_sd_pp=session_sd, observed_difference_pp=mean_difference,
                   difference_divided_by_test_only_se=round(mean_difference/session_sd,4),
                   normal_reference_lower95_one_sided_pp=round(mean_difference-1.644854*session_sd,4))
