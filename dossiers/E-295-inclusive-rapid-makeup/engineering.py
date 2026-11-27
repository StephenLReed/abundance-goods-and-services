"""Simultaneous tone inference and national unique-user adoption planning sensitivities."""

from itertools import product
from math import ceil, log, sqrt
from statistics import NormalDist


def wilson_lower(point, n, alpha=.05):
    if not n:
        return 0
    z=NormalDist().inv_cdf(1-alpha)
    scale=1+z*z/n
    return (point+z*z/(2*n)-z*sqrt(point*(1-point)/n+z*z/(4*n*n)))/scale


def tone_margin():
    alpha = .05/20
    z=NormalDist().inv_cdf(1-alpha)
    for pass_share, diff, sd, count, design_effect in product(
        (.90,.92,.945,.966),(-.038,-.02,-.008),(.12,.20), (120,240,420,640),(1,1.6)
    ):
        rate=wilson_lower(pass_share,count/design_effect,alpha)
        lower=diff-z*sd*sqrt(design_effect/count)
        yield dict(original_adults_per_skin_tone=count,worst_tone_point_rate=pass_share,selected_design_effect=design_effect,
                   assumed_matched_difference=diff,assumed_matched_sd=sd,one_sided_lower_rate=round(rate,7),
                   one_sided_lower_standardized_difference=round(lower,7),
                   both_simultaneous_per_tone_bounds_pass=rate>=.85 and lower>=-.05)


def uptake_conversion():
    for ready, rate, users_per_home, additional_venue_adults, share_men in product(
        (530_000, 2_400_000, 3_100_000),(.68,.81), (1,1.22,1.38), (0,110_000,200_000),(.24,.38,.47)
    ):
        adults=ready*rate*users_per_home+additional_venue_adults
        w=(.96-share_men)*adults
        m=share_men*adults
        wl=wilson_lower(w/140_500_000,30000/1.55)
        ml=wilson_lower(m/134_000_000,30000/1.55)
        yield dict(ready_us_installation_positions=ready,monthly_repeat_fraction=rate,verified_adults_equivalent_per_repeat=users_per_home,
                   verified_unique_additional_venue_adults=additional_venue_adults,share_men_of_verified_repeat=share_men,
                   estimated_women=round(w),estimated_men=round(m),
                   women_one_sided_planning_lower=round(wl,7),men_one_sided_planning_lower=round(ml,7),
                   both_one_percent_lower_plan_targets_met=min(wl,ml)>=.01)


def zero_failure_bound():
    for cells, family_confidence, upper, dependence in product((10,20,30),(.95,),(.05,.025),(1,1.35,1.7)):
        n=ceil(dependence*log((1-family_confidence)/cells)/log(1-upper))
        yield dict(compared_cells=cells,family_confidence=family_confidence,zero_failure_rate_upper=upper,
                   planning_dependence_multiplier=dependence,zero_failure_observations_per_cell=n,
                   total_originals=ceil(n*cells))
