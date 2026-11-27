"""Illustrative reliability, cohort yield and paid operator time models."""

from itertools import product
from math import comb, prod


def reliability():
    examples=(("prepared_dressing",(.98,.97,.98,.98)),("mixed_mobility",(.97,.88,.96,.95)),
              ("qualified_narrow",(.993,.986,.985,.984)))
    for name,stages in examples:
        p=prod(stages)
        per_site=sum(comb(20,k)*p**k*(1-p)**(20-k) for k in range(18,21))
        yield dict(case=name,one_job_first_pass=round(p,7),site_at_least_18_of_20=round(per_site,7),
                   five_independent_sites_pass=round(per_site**5,7))


def gestures():
    for p,motions in product((.0005,.001,.002,.005,.02),(10,25,50,100)):
        yield dict(assumed_independent_false_per_motion=p,incidental_motions=motions,
                   expected_unintended_discharges=round(p*motions,7),any_unintended=round(1-(1-p)**motions,7))


def staffed_time():
    for hardware,maint,use,staff_rate,minutes,failed in product(
            (1400,5400,13500),(160,520),(80,240,500),(28,48,68),(4,9,18),(.04,.12,.24)):
        service=minutes*staff_rate/60/(1-failed)
        capital=(.18*hardware+maint)/use
        yield dict(installed_cost=hardware,maintenance_year=maint,yearly_accepted_jobs=use,staff_hourly=staff_rate,
                   staff_minutes_per_attempt=minutes,noncompleted_fraction=failed,
                   allocated_capital_and_service=round(capital,6),labor_per_accepted_job=round(service,6),
                   direct_per_accepted_job=round(capital+service,6))
