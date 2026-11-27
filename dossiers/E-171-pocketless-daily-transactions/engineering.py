"""Illustrate routed outing success, dependent failure and planning precision."""

from itertools import product
from math import comb, prod, sqrt


def coverage():
    patterns=(("documented_example",(.98,.97,.94,.99)),("strong_route",(.99,.99,.97,.99)),
              ("thin_route",(.96,.94,.89,.97)))
    for (label,task),outage,shared in product(patterns,(0,.01,.03,.07),(0,.04,.12)):
        # A route-wide quarter outage state fails all examples for its exposed users.
        day=prod(task)*(1-outage)
        passed=sum(comb(30,k)*day**k*(1-day)**(30-k) for k in range(27,31))
        yield dict(case=label,payment=task[0],access=task[1],identity=task[2],communication=task[3],
                   daily_independent_outage=outage,cohort_exposed_shared_quarter_shutdown=shared,
                   first_daily_success=round(day,7),twenty_seven_of_thirty=round(passed,7),
                   quarter_qualifies_with_shared_shutdown=round(passed*(1-shared),7))


def lower_bound(p,n,deff):
    return max(0,p-1.96*sqrt(p*(1-p)*deff/n))


def sample_precision():
    for p,n,d in product((.24,.25,.265,.28,.40,.52),(2500,4000,5000),(1,1.45,2.2)):
        yield dict(assumed_weighted_share=p,eligible_sample=n,design_effect=d,
                   effective_sample=round(n/d,2),normal_planning_lower95=round(lower_bound(p,n,d),6))


def recovery_cost():
    for outages,mins,staff_rate,repair_cost in product((.03,.12,.32,.60),(8,20,45),(28,51,78),(2,12,38)):
        yield dict(attributable_renewal_or_recovery_events_per_user_year=outages,staff_min_per_event=mins,
                   staff_cash_hour=staff_rate,other_cost_per_event=repair_cost,
                   annual_cost_per_user=round(outages*(mins*staff_rate/60+repair_cost),4))
