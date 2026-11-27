"""Illustrative dimensional error, first paid order yield and fully allocated costs."""

from itertools import product
from math import comb, prod, sqrt


def fit_stack():
    for scan,mapping,equipment,systematic in product((2,4,6),(3,5,7),(3,5,9),(-3,0,4)):
        rms=sqrt(scan**2+mapping**2+equipment**2)
        yield dict(assumed_scan_sd_mm=scan,assumed_mapping_sd_mm=mapping,assumed_equipment_sd_mm=equipment,
                   systematic_offset_mm=systematic,unbiased_independent_sd_mm=round(rms,6),
                   signed_approximate_95_low_mm=round(systematic-1.96*rms,5),
                   signed_approximate_95_high_mm=round(systematic+1.96*rms,5))


def first_order():
    patterns=(("constrained_clothes",(.98,.97,.96,.97)),("mixed_shoes",(.98,.92,.94,.93)),
              ("prepared_simple",(.995,.986,.984,.986)))
    for name,stages in patterns:
        p=prod(stages)
        site=sum(comb(20,k)*p**k*(1-p)**(20-k) for k in range(17,21))
        yield dict(case=name,one_job_pass=round(p,7),seventeen_of_twenty=round(site,7),
                   two_independent_homes_pass=round(site**2,7))


def delivered():
    for capital,support,attempt,yield_first,accepted,minutes,staff in product(
            (3000,7400,12400),(180,380),(24,48),(.80,.88,.94),(12,40,80,220),(0,12),(32,59)):
        fixed=.20*capital+support
        variable=(attempt+minutes*staff/60)/yield_first
        yield dict(equipment_cost=capital,annual_fixed=fixed,original_attempt_variable=attempt,first_fit_yield=yield_first,
                   actual_yearly_accepted=accepted,labour_minutes_per_attempt=minutes,labour_hourly=staff,
                   variable_per_accepted=round(variable,6),direct_per_accepted=round(fixed/accepted+variable,6),
                   accepted_for_60_dollar_parity=round(fixed/(60-variable),4) if variable<60 else "")
