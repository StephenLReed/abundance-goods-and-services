"""Explore household rarity, income concentration and visual identification evidence."""

from itertools import product
from math import sqrt
from statistics import NormalDist


def one_sided_bounds(successes, trials, confidence=.95):
    if not 0<=successes<=trials or trials<=0 or not .5<confidence<1:
        raise ValueError("Use an original nonempty sampling denominator and one-sided confidence.")
    p=successes/trials
    z=NormalDist().inv_cdf(confidence)
    scale=1+z*z/trials
    center=(p+z*z/(2*trials))/scale
    error=z*sqrt(p*(1-p)/trials+z*z/(4*trials*trials))/scale
    return max(0,center-error),min(1,center+error)


def household_diffusion():
    for households,verified,buyers_top,missing,uncaptured in product(
            (139_000_000,150_000_000),(1000,20_000,100_000,650_000,1_500_000,3_000_000),(.33,.50,.61,.74),
            (.0,.05,.18),(0,.15,.65)):
        scope=verified*(1+uncaptured)
        observed_top=round(verified*(1-missing)*buyers_top)
        denominator=verified
        yield dict(occupied_households=households,original_paid_active_households_verified=verified,
                   unobserved_supplier_uplift_ceiling=uncaptured,conservative_possible_household_reach=round(scope/households,9),
                   observed_top_decile_households=observed_top,missing_or_unmatched_buyer_income=missing,
                   top_decile_share_missing_adversely=round(observed_top/denominator,6),
                   rarity_even_with_supply_upper_scenario=scope/households<.01,
                   rate_ratio_top_tenth_vs_remaining_at_point_share=round(9*buyers_top/(1-buyers_top),4))


def appliance_price():
    for core,profit,setup,service,warranty,used_years in product(
            (4800,9200,14300),(.14,.25,.37),(350,1200,2300),(480,1200,2900),(.04,.09,.17),(3,5)):
        price=core/(1-profit)+setup
        annual=price/used_years+service+core*warranty
        first=price+service
        yield dict(landed_capital_cost=core,gross_product_margin_target=profit,delivery_and_commissioning=setup,
                   minimum_first_year_paid_capital_and_service=round(first,2),assumed_years_used=used_years,
                   undiscounted_annual_household_cost=round(annual,2),premium_floor_10000=first>=10000)
