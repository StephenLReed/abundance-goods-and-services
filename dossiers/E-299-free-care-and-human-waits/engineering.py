"""Scale effects, queue workload and illustrative national sampling bounds."""

from itertools import product
from math import ceil, sqrt
from statistics import NormalDist


def effective_n():
    z = NormalDist().inv_cdf(.95)
    for share, actual_n, design_effect in product((.23,.25,.26,.28,.35,.60),(2000,8000,30000),(1.4,2.0,3.0)):
        n = actual_n/design_effect
        denominator = 1+(z*z/n)
        center = (share+z*z/(2*n))/denominator
        distance = z*sqrt(share*(1-share)/n+z*z/(4*n*n))/denominator
        lower = center-distance
        yield dict(assumed_joint_share=share,households_sampled=actual_n,design_effect=design_effect,
                   one_sided_illustrative_lower=round(lower,6),nominal_reach_threshold_met=lower>=.25)


def queue_workload():
    for households, rates, minutes, coverage in product((16_000,40_000_000,90_000_000),(.24,.60,1.20),(20,30,45),(.65,.82,1)):
        annual = households*rates
        required_hours = annual*minutes/60
        yield dict(households=households,original_optional_requests_per_year=round(annual),
                   clinician_minutes_per_visit=minutes,available_fraction_of_annual_needed=coverage,
                   requested_hours=round(required_hours),hours_funded=round(required_hours*coverage),
                   full_demand_clinician_fte=ceil(required_hours/1600),funded_clinician_fte=ceil(required_hours*coverage/1600),
                   annual_capacity_gap_requests=round(annual*(1-coverage)))
