"""Illustrate pair reliability, battery duty and fit-support costs."""

from itertools import product


def runtime():
    for capacity,usable,idle,watts,seconds,actions in product(
            (.12,.20,.32),(.60,.75,.90),(.0004,.0010),(1.2,1.9),(1,2,4),(2,6,12)):
        demand=idle*24+watts*seconds*actions/3600
        yield dict(wh_per_shoe=capacity,usable_fraction=usable,mean_idle_w=idle,actuation_w=watts,
                   seconds_per_action=seconds,actions_per_shoe_daily=actions,wh_per_day=round(demand,7),
                   ideal_days=round(capacity*usable/demand,6))


def pair_reliability():
    for p,cluster,n in product((.95,.98,.995,.999),(0,.01,.05),(20,50,300)):
        yield dict(one_independent_pair_cycle=p,independent_trial_cycles=n,
                   all_pass_without_shared_interruption=round(p**n,7),expected_failures_before_shared=n*(1-p),
                   illustrative_shared_episode_group_unavailability=cluster,all_pass_with_shared=round((1-cluster)*p**n,7))


def delivered():
    for base,electronics,wearable_survival,returns,refit,support in product(
            (39,57),(21,52,96),(1,2,3),(.06,.12,.25),(12,36),(8,18)):
        yield dict(basic_finished_pair=base,incremental_actuation=electronics,expected_pair_service_years=wearable_survival,
                   initial_refit_fraction=returns,handling_per_refit=refit,yearly_support=support,
                   allocated_direct_annual_per_user=round((base+electronics+returns*refit)/wearable_survival+support,6))
