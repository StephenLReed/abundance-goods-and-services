"""Approved 2036 forecasts and joint welfare, age and funding sensitivities."""

from math import ceil,log,log1p
from itertools import product
from acceptance import lower_bound


def forecast():
    keys=("scenario","favorable_weight","alive_at34_pct","pair_calendar_pct","generations_pct","paid_pct",
          "thirty_seasons_pct","consecutive_pct","cohort_pct","successor_ordered_pct","successor_conditional_pct")
    for row in (
            ("limited",.27,74.13000,17.05950,5.01048,2.84643,2.69532,.97537,.06696,72.72851,87.68757),
            ("central",.53,88.54000,42.92750,18.52820,11.70351,13.24838,6.41983,.88152,53.34281,93.46499),
            ("strong",.77,97.08400,75.41924,48.53684,33.76899,43.71981,29.90338,9.78148,23.69402,96.39255)):
        yield dict(zip(keys,row))


def survival():
    for middle, old, per_work_exit in product((.03,.04,.067),(.10,.15,.25,.457),(.02,.05,.08)):
        reach30=(1-.012)**15*(1-middle)**10
        reach35=reach30*(1-old)**5
        active=(1-per_work_exit)**30
        yield dict(annual_risk_ages20_29=middle,annual_risk_age30_plus=old,annual_irreversible_work_exit=per_work_exit,
                   illustrative_reach30=round(reach30,6),illustrative_reach35=round(reach35,6),
                   age35_and_active_proxy=round(reach35*active,6))


def cohort_thresholds():
    for n,k in ((1000,50),(1000,62),(1000,63),(1000,70),(1000,75),(1500,100)):
        lower=lower_bound(k,n)
        yield dict(original_pairs=n,qualifying_pairs=k,one_sided95_lower=round(lower,7),passes_at_five_pct=lower>=.05)


def candidates():
    for p in (.001,.005,.01,.05):
        yield dict(independent_candidate_success=p,n_for_half_or_higher=ceil(log(.5)/log1p(-p)))


def retirement():
    for annual,years,rate in product((4200,7200,11600),(6,8,12),(.04,.06)):
        value=annual*sum((1+rate)**-t for t in range(1,years+1))
        yield dict(retirement_care_cost_per_horse_year=annual,care_years=years,real_discount=rate,
                   initial_reserve_reference=round(value),nominal_constant_dollar_payout=annual*years)
