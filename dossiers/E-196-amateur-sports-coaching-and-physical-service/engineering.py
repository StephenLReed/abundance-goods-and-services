"""Sizing sensitivities for original athletic service, retained skill and same-frame returns."""

from itertools import product
from math import ceil, comb, sqrt
from statistics import NormalDist


def retention_comparison():
    normal = NormalDist()
    power = normal.inv_cdf(.80)
    for effect, strata, design, n, loss in product((.20,.30,.40), (1,2,4), (1,1.3,1.7), (120,180,250,400), (.05,.12)):
        z=normal.inv_cdf(1-.05/strata)
        effective_n=n*(1-loss)/design
        lower=effect-z*sqrt(2/effective_n)
        required=ceil(2*(z+power)**2*design/(effect*effect*(1-loss)))
        yield dict(expected_retained_effect_baseline_sd=effect,prespecified_comparisons=strata,
                   cluster_and_variance_multiplier=design,randomized_original_users_per_arm=n,
                   modeled_loss_to_followup=loss,illustrative_positive_lower_sd=round(lower,6),
                   directional_power_80pct_originals_per_arm=required,main_point_and_lower_targets=effect>=.30 and lower>0)


def stringing_clock():
    for total_window, repeated_actions, setup, transport, qa in product(
        (90,105,120,1800), (35,40,48), (20,36,58), (18,31,49), (12,22,34)
    ):
        time_work=total_window-setup-transport-qa
        yield dict(actual_clock_seconds=total_window,serial_equivalent_actions=repeated_actions,
                   mounting_and_takeoff_seconds=setup,bag_to_bag_transit_seconds=transport,integrity_review_seconds=qa,
                   routing_and_tension_time_left=time_work,
                   serial_equivalent_max_seconds_per_action=round(time_work/repeated_actions,5) if time_work>0 else "",
                   any_window_remaining=time_work>0)


def caddie_round():
    for reads, read_reliability, carry, terrain_disruptions in product(
        (4,6,10,15),(.90,.94,.97,.99),(.94,.975,.995),(0,.02,.065)
    ):
        required=ceil(reads*.90)
        # Four original reads require four successes. Larger samples do not remove shared terrain risk.
        green=sum(comb(reads,k)*read_reliability**k*(1-read_reliability)**(reads-k) for k in range(required,reads+1))
        joined=green*carry*(1-terrain_disruptions)
        yield dict(original_designated_reads=reads,qualifying_reads_required=required,assumed_each_read=read_reliability,
                   same_round_carry_acceptance_assumption=carry,shared_loss=terrain_disruptions,
                   estimated_same_round_joint=round(joined,7),modeled_same_round_reliability_at_least_90pct=joined>=.90)
