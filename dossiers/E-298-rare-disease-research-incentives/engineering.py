"""Initial E-298 sensitivities for original study starts and compute-specific attribution."""

from itertools import product
from math import ceil, sqrt
from statistics import NormalDist


def comparison():
    z=NormalDist().inv_cdf(.95)
    for per_arm,control,treatment,design_effect in product((75,100,200,400),(.20,.35),(.30,.45),(1,1.5)):
        difference=treatment-control
        if difference<=0:
            continue
        se=sqrt(design_effect*(treatment*(1-treatment)+control*(1-control))/per_arm)
        lower=difference-z*se
        yield dict(original_proposals_per_arm=per_arm,expected_otherwise_funded_start_share=control,
                   expected_dual_award_start_share=treatment,selected_design_effect=design_effect,
                   modeled_difference_points=round(100*difference,6),
                   modeled_relative_improvement=round(difference/control,6),
                   illustrative_one_sided_lower_points=round(100*lower,6),
                   cost_per_additional_start_at_6M=round(6000000/(per_arm*difference),2),
                   illustrative_passes_effect_gates=difference+1e-12>=.10
                   and difference/control+1e-12>=.30 and lower>0)


def compute_attribution():
    """Independent staggered compute access is required to interpret this decomposition."""
    for broad_additional, compute_net_additional in product((5,10,20,40),(1,2.5,5,10)):
        if compute_net_additional>broad_additional:
            continue
        fraction=compute_net_additional/broad_additional
        yield dict(estimated_additional_starts_at_equal_original_scale=broad_additional,
                   assumed_compute_dependent_additional_starts_under_equal_funding=compute_net_additional,
                   attributable_share=round(fraction,6),clears_compute_attribution_point_threshold=fraction>=.25)


def original_forecast():
    for label, resource, broad, board, grant in (
        ("low", .55, .1705, .01131751, .6636),
        ("central", .77, .4235, .05845791, .4612),
        ("high", .92, .7176, .21629524, .22592),
    ):
        yield dict(approved_sensitivity=label, sustained_paid_compute=resource,
                   conditional_effect=round(broad/resource, 6), main_unconditional=broad,
                   exact_qualifying_board_and_effect=board, ordered_grant_led=grant)


def power_sensitivity():
    """Normal approximation for planning only. Refit from institution-level pilot data."""
    z = NormalDist().inv_cdf(.95) + NormalDist().inv_cdf(.80)
    for early, deferred, design_effect, bottleneck in product((.45, .50, .56), (.30, .34), (1.2, 1.5, 1.8), (.35, .50, .60)):
        subgroup_per_arm = ceil(z*z*design_effect*(early*(1-early)+deferred*(1-deferred))/(early-deferred)**2)
        original = 2*ceil(subgroup_per_arm/bottleneck)
        yield dict(early_start_share=early, deferred_start_share=deferred, design_effect=design_effect,
                   bottleneck_share=bottleneck, compute_originals_per_arm=subgroup_per_arm,
                   broad_originals_total_for_80pct_directional_power=original)
