"""Illustrative acquisition, referral and installed fixture cost arithmetic."""

from itertools import product
from math import ceil


def clinical_workload():
    for prevalence,acquisition,sensitivity,specificity,staff_rate in product(
            (.03,.10),(.85,.96),(.86,.90,.98),(.92,.97),(38,65,110)):
        people=10000
        unreadable=people*(1-acquisition)
        tp=people*prevalence*acquisition*sensitivity
        fp=people*(1-prevalence)*acquisition*(1-specificity)
        fn=people*prevalence*acquisition*(1-sensitivity)
        unresolved=fn+unreadable*prevalence
        hours=(people*2+(tp+fp)*12+unreadable*8)/60
        attempts=ceil(people/acquisition)
        yield dict(attempted_people=people,hypothetical_prevalence=prevalence,usable_acquisition=acquisition,
                   sensitivity_of_usable=sensitivity,specificity_of_usable=specificity,alerts=round(tp+fp,4),
                   unusable=round(unreadable,4),fraction_of_underlying_cases_flagged_at_acquisition=round(tp/people/prevalence,5),
                   alert_true_positive_fraction=round(tp/(tp+fp),5),missed_or_unmeasured_cases=round(unresolved,4),
                   other_review_hours=round(hours,4),scheduled_assessment_20min_hours=round(people*20/60,4),
                   staff_hourly=staff_rate,scheduled_triage_cost=round(hours*staff_rate,2),attempts_for_10k_usable=attempts,
                   invitations_expectation_at_80_percent=ceil(people/(acquisition*.8)))


def installed_unit():
    for capex,maint,accepted,charge in product((2100,4800,13000),(140,540,1100),(24,120,300),(.16,.22)):
        yield dict(installed_equipment_cost=capex,maintenance_annual=maint,capital_rate=charge,
                   independently_accepted_yearly_episodes=accepted,annual_direct=round(capex*charge+maint,2),
                   direct_cost_per_episode=round((capex*charge+maint)/accepted,2))
