"""Appointment cadence, independent assurance and commercial ownership costs."""
from math import prod


def hazard_uncertainty():
    for n in (20,100,1000,10000,29956):
        yield dict(complete_independent_exposures_without_incident=n,one_sided_95_defect_upper=round(1-.05**(1/n),7))


def task_yield():
    for name,rates in (("familiar_styling",(.98,.96,.98,.97)),("varied_trimming",(.95,.89,.94,.96)),
                       ("qualified_prefix",(.99,.98,.98,.98))):
        for people in (2,4,5,6):
            yield dict(case=name,conditional_full_acceptance=round(prod(rates),6),people_per_home=people,
                       twenty_repeated_appointments_per_person=round(20/people,3),
                       mean_days_per_person_between_equals=round(90/(20/people),3))


def ownership_cost():
    for name,fixed,carrying,support,cost in (("nail_or_style_sample",800,.20,60,5),("specialty_shortening",1550,.20,145,9)):
        for accepted in (12,24,48):
            yield dict(case=name,purchase=fixed,carrying_and_depreciation=carrying,annual_support=support,
                       consumables_per_accepted=cost,annual_accepted_appointments=accepted,
                       prospective_ownership_cost_per_success=round((fixed*carrying+support)/accepted+cost,2))


def validation_funding():
    baseline=(.39,.61,.82,1.25,1.67,2.12,2.68,3.24,4.70,2.60)
    for case,share,ready,overrun in (("central",.56,None,1),("high",.72,2035,1),
                                     ("cutting_delay",.56,2037,1),("high_cost_overrun",.72,2035,1.30)):
        gap=0
        for year,estimate in enumerate(baseline,2028):
            qualifies=ready is not None and year>=ready
            amount=estimate*(overrun if qualifies else (.56 if year>=2035 else 1))
            gap+=amount*(1-share)/1.12**(year-2027)
            yield dict(case=case,calendar_year=year,qualified_for_full_cohorts=qualifies,
                       independent_validation_cost=round(amount*1e6),assumed_partner_support=round(amount*share*1e6),
                       discounted_gap=round(gap*1e6))
