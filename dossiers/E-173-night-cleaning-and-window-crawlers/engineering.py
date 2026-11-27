"""Illustrate conditional cleaning outcomes, labor and fully allocated service costs."""

from itertools import product
from math import prod


def route():
    patterns=(("plain",(.992,.98,.985,.977)),("hard",(.99,.88,.94,.95)),("fitted",(.996,.993,.989,.992)))
    for (name,stages),reach,finish in product(patterns,(.89,.92,.98,.996),(.91,.96,.99)):
        yield dict(case=name,hypothetical_first_job=round(prod(stages),7),eligible_area_reached=reach,
                   fraction_of_reached_area_finishes=finish,complete_eligible_area_fraction=round(reach*finish,7))


def labor():
    for jobs,manual,setup,recovery,maintenance,supervise in product(
            (20,55),(5,6,10),(1.5,3),(.5,1),(10,15),(0,3)):
        before=jobs*manual
        after=jobs*(setup+recovery+supervise)+maintenance
        yield dict(original_jobs=jobs,conventional_minutes_per_job=manual,setup_minutes_per_job=setup,
                   intervention_minutes_per_job=recovery,periodic_active_minutes=maintenance,required_active_supervision_minutes=supervise,
                   manual_total=before,device_human_total=after,illustrative_labor_reduction=round(1-after/before,6))


def cost():
    for equipment,support,jobs,rate,minutes in product((420,1100,6200),(85,210,620),(120,280,620),(26,44,68),(2,4,8)):
        total=equipment*.18+support+jobs*rate*minutes/60
        yield dict(assumed_equipment_share=equipment,annual_nonlabor_support=support,annual_accepted_jobs=jobs,
                   effective_labor_minutes_per_accepted_job=minutes,staff_hourly=rate,
                   all_in_annual_direct=round(total,2),allocated_cost_per_job=round(total/jobs,3))
