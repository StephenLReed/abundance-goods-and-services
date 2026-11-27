"""Sensitivity for original capped median handoff delays and alarm workload."""

from itertools import product
from statistics import median


def censored_delays():
    base = (25,38,48,62,80,96,125,150,175,210)
    for speed_ratio, drone_missed, control_missed in product((.55,.7,.8,.92),(0,1,3,5),(0,1,3)):
        drone = [300 if i<drone_missed else min(300,round(t*speed_ratio)) for i,t in enumerate(base)]
        usual = [300 if i<control_missed else t for i,t in enumerate(base)]
        first, second = median(drone),median(usual)
        gain=second-first
        yield dict(working_assumed_drone_relative_delay=speed_ratio,drone_misses_kept=drone_missed,control_misses_kept=control_missed,
                   drone_original_capped_median_seconds=first,comparator_original_capped_median_seconds=second,
                   absolute_seconds_faster=gain,relative_improvement=round(gain/second,6),
                   main_point_and_nonincrease_in_misses=gain>=15 and gain/second>=.2 and drone_missed<=control_missed)


def false_notice_workload():
    for prevalence,recall,false_alert,minutes in product((.001,.0025,.01),(.90,.94,.975),(.001,.004,.01),(1,3,5)):
        true=10_000*prevalence*recall
        false=10_000*(1-prevalence)*false_alert
        yield dict(prevalence=prevalence,recall=recall,false_alert_rate=false_alert,
                   assessed_minutes_per_notice=minutes,true_notices_per_10k=round(true,3),false_notices_per_10k=round(false,3),
                   expected_positive_predictive_value=round(true/(true+false),6),
                   labor_hours_per_10k=round((true+false)*minutes/60,4))
