"""Illustrate fitting transfer, sample sizing and daily use burden."""

from itertools import product
from math import ceil


def operational():
    for regions,contact,againdaily,cycle,handling in product(
            (4,6,8),(.94,.98,.995),(1,2),(30,60),(35,75,120)):
        yield dict(regions=regions,assumed_independent_effective_contact_each=contact,
                   missing_one_or_more=round(1-contact**regions,7),daily_sessions=againdaily,
                   auto_cycle_seconds=cycle,setup_and_cleanup_seconds=handling,
                   annual_hours_difference_from_140sec=round((140-cycle-handling)*againdaily*365/3600,5))


def study_size():
    for sigma,margin,attrition in product((15,20,25),(8,10,12),(.10,.20,.30)):
        paired=ceil(((1.96+.84162)*sigma/margin)**2)
        parallel=ceil(2*((1.96+.84162)*sigma/margin)**2)
        yield dict(standard_deviation_pp=sigma,noninferiority_margin_pp=margin,assumed_attrition=attrition,
                   independent_pairs_completed=paired,independent_parallel_completed_per_arm=parallel,
                   independent_parallel_assigned_per_arm=ceil(parallel/(1-attrition)))


def hardware():
    for device,supplies,annual_service,retention,fee in product(
            (62,104,163),(21,39,64),(14,37),(1,2,3),(172,238,352)):
        direct=device/retention+supplies+annual_service
        yield dict(equipment_supply_or_capex=device,yearly_consumables=supplies,annual_direct_service=annual_service,
                   expected_unit_years=retention,annual_receipt=fee,annual_delivered_cost=round(direct,2),
                   before_acquisition_and_overhead=round(fee-direct,2))
