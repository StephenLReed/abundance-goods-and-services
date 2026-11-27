"""Explore route composition, stale leases and effort without assuming independence in field evidence."""

from itertools import product
from math import ceil, log


def reliability():
    for n,p,common,x in product((3,6,12),(.975,.995,.9985,.9995),(0,.01,.05),(0.95,.99)):
        joint=p**n*(1-common)
        yield dict(eligible_original_routes=n,independent_route_confirmation=p,correlated_common_fault=common,
                   all_route_suppression=round(joint,7),desired_joint_floor=x,
                   equal_independent_route_floor=round(x**(1/n),7),observed_bound_requires_independent_sample=True)


def leases():
    for lease,clock,detect,confirm,local,monthly_changes in product(
            (60,180,240,300,600),(0,8,25),(5,20,60),(6,20,65),(.8,2,6),(1,2,4)):
        loss=local*60+lease+clock+detect
        normal=local*60+confirm
        yield dict(lease_ttl_seconds=lease,clock_and_recovery_bound_seconds=clock,disabled_condition_detection_seconds=detect,
                   online_ack_seconds=confirm,normal_user_minutes=local,toggles_per_month=monthly_changes,
                   offline_effective_worst_bound_s=loss,online_effective_total_bound_s=round(normal,4),
                   both_timing_paths_at_most_300s=max(loss,normal)<=300,
                   active_resident_hours_per_year=round(local*monthly_changes*.2,4))


def ideal_zero_events_trials(max_risk,confidence=.95):
    if not 0<max_risk<1 or not 0<confidence<1:
        raise ValueError("Use an interior risk and confidence probability.")
    return ceil(log(1-confidence)/log(1-max_risk))
