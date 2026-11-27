"""Sensitivity for time-weighted still-air sink and supervised recurring-duty completion."""

from itertools import product
from math import ceil, sqrt
from statistics import NormalDist


def group_performance():
    for size,follower,lead_penalty,transition_fraction,transition_penalty in product(
        (3,4,6),(.08,.10,.12,.15,.20),(0,.02,.05),(.04,.10,.18),(.04,.08,.16)
    ):
        leader_share=(1-transition_fraction)/size
        follower_share=(1-transition_fraction)*(size-1)/size
        savings=follower_share*follower-leader_share*lead_penalty-transition_fraction*transition_penalty
        fixed_speed=12
        solo_sink=1.2
        yield dict(group_size=size,follower_savings=follower,leader_added_sink=lead_penalty,
                   share_in_transition=transition_fraction,transition_added_sink=transition_penalty,
                   weighted_group_savings=round(savings,7),
                   hypothetical_glide_ratio_with_fixed_airspeed=round(fixed_speed/(solo_sink*(1-savings)),4),
                   illustrative_two_effect_floors_met=follower>=.10 and savings>=.08)


def independent_comparisons():
    z=NormalDist().inv_cdf(.95)
    power_z=NormalDist().inv_cdf(.80)
    for mean,paired_sd,variance,observed in product((.08,.10,.15),(.12,.22,.32),(1,1.5,2),(30,60,120,220)):
        se=paired_sd*sqrt(variance/observed)
        lower=mean-z*se
        n=ceil((z+power_z)**2*paired_sd*paired_sd*variance/mean**2)
        yield dict(expected_pair_improvement=mean,paired_difference_sd=paired_sd,selected_variance_multiplier=variance,
                   original_independent_equivalent_sessions_before_multiplier=observed,
                   illustrative_positive_95_lower=round(lower,6),approximate_sessions_for_80pct_directional_power=n)


def cohort_attainment():
    for programs,original_per_program,fly_fraction,original_duty in product(
        (2,4,8),(18,35,60),(.76,.89,.95),(.86,.91,.955)
    ):
        original=programs*original_per_program
        flown=int(original*fly_fraction)
        realized=min(flown,int(original*original_duty))
        yield dict(programs=programs,original_authorized_sessions=original,expected_flown_sessions=flown,
                   realized_duty_completions=realized,completion_share=round(realized/original,5),
                   illustrative_scope_met=flown>=30 and realized/original>=.90)
