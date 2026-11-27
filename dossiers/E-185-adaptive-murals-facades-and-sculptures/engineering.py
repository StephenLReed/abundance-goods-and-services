"""Replay illustrative energy, independent array readiness and district program funding."""

from itertools import product
from math import comb


def energy():
    for surface,demand,hours,days,price in product((80,180,450),(30,80,150),(3,5,9),(140,210,310),(.09,.16,.27)):
        kwh=surface*demand*hours*days/1000
        yield dict(active_area_m2=surface,assumed_w_per_m2=demand,hours_per_day=hours,days=days,rate_per_kwh=price,
                   annual_kwh=round(kwh,6),annual_electricity_cash=round(kwh*price,6))


def array():
    for axes,readiness,allowed,shared in product((270,900,1152),(.99,.995,.999),(0,4,9,16),(0,.04,.12)):
        p=sum(comb(axes,k)*(1-readiness)**k*readiness**(axes-k) for k in range(allowed+1))
        yield dict(axis_count=axes,individual_available=readiness,allowed_failed_axes=allowed,
                   assumed_common_unavailability=shared,independent_available=round(p,8),
                   adjusted_assuming_one_common_event=round(p*(1-shared),8))


def districts():
    plans=(("limited",310000,49500,73000,(1,1,0,1,1,2,2,3,3,4)),
           ("central",270000,42100,98000,(1,1,1,2,3,4,5,6,8,10)),
           ("dense",215000,37800,119000,(2,2,4,5,7,10,13,17,22,27)))
    for name,install,operating,fee,new in plans:
        active=cash=npv=peak=0
        for i,added in enumerate(new,1):
            active+=added
            revenue=fee*active
            expense=operating*active+install*added+540000*1.025**(i-1)
            free=revenue-expense
            cash+=free
            peak=max(peak,-cash)
            npv+=free/1.12**i
            yield dict(case=name,year=2028+i,installed_buildings=active,annual_collections=round(revenue),
                       program_cost_with_installation=round(expense),free_cash=round(free),
                       maximum_subsidy_or_financing_before_recovery=round(peak),npv_to_date=round(npv))
