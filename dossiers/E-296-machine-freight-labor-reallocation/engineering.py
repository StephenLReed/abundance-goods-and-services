"""Replay freight safety precision and original-worker labor transition sensitivities."""

from itertools import product
from math import ceil, exp, log, sqrt
from statistics import NormalDist


def collision_precision():
    """Illustrative equal observed rate design, independent Poisson counts and equal exposure."""
    z = NormalDist().inv_cdf(.95)
    events = ceil(2*(z/log(1.20))**2)
    for baseline_per_million, clustering in product((.075,.2,.5,1,2),(1,1.3,1.7,2)):
        effective_events = ceil(events*clustering)
        yield dict(comparator_serious_events_per_million_miles=baseline_per_million, variance_multiplier=clustering,
                   illustrative_minimum_events_observed_per_arm=effective_events,
                   illustrative_required_mileage_per_arm=ceil(effective_events/baseline_per_million*1e6),
                   typical_100k_mile_expected_events=round(baseline_per_million*.1,4),
                   approximate_one_sided_relative_rate_upper_at_minimum=round(
                       exp(z*sqrt(2*clustering/effective_events)),6))


def transition_capacity():
    for prior_drivers, lost_share, new_role_share, affected_share, retention, pay_qualified in product(
        (100,1000,10000),(.20,.24,.35),(.25,.40,.58),(.45,.60,.80),(.70,.85,.95),(.75,.9,1)
    ):
        lost_h = prior_drivers*lost_share*1800
        affected = round(prior_drivers*lost_share)
        new_role_fte = lost_h*new_role_share/1800
        workers = int(new_role_fte*affected_share*retention*pay_qualified)
        yield dict(prior_driver_fte=prior_drivers,verified_lost_hour_share=lost_share,original_adversely_affected=affected,
                   eligible_new_paid_fte=round(new_role_fte,3),new_role_hours_fraction=round(new_role_share,3),
                   assumed_take_up_by_affected_share=affected_share,retention_fraction=retention,
                   same_person_pay_qualified_fraction=pay_qualified,qualifying_transitions=workers,
                   transition_fraction=round(workers/affected,5),numerical_labor_gates_pass=workers/affected>=.20)


def freight_takeover():
    for driverless_ton_mile_share, baseline_h, onboard_reposition_h, remote_and_field_h in product(
        (.10,.24,.38,.63),(.9,1.4,2.1),(.04,.12,.24),(.08,.20,.45)
    ):
        engine_loss = driverless_ton_mile_share*baseline_h
        retained_h = baseline_h-engine_loss+onboard_reposition_h
        net_loss = baseline_h-retained_h
        yield dict(driverless_loaded_ton_mile_share=driverless_ton_mile_share,
                   comparator_driver_hours_per_1000_loaded_ton_mile=baseline_h,
                   onboard_driver_hours_after_including_reposition=round(retained_h,4),
                   net_hour_reduction=round(net_loss/baseline_h,5),
                   new_role_hours_per_1000_loaded_ton_miles=remote_and_field_h,
                   new_role_share_of_verified_lost_hours=round(remote_and_field_h/net_loss,5) if net_loss>0 else "",
                   net_numeric_gates_pass=net_loss>=.2*baseline_h and remote_and_field_h>=.25*net_loss)
