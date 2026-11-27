"""Replay dry-mass accounting, cycle timing and unit costs with site utilization."""

from itertools import product


def dry_mass():
    for size,acceptance,liberation,grade in product((.75,2,5),(.5,.72,.88),(.72,.82,.92),(.78,.85,.95)):
        accepted=size*acceptance
        useful=accepted*liberation*grade
        yield dict(dry_offered_kg=size,accepted_share=acceptance,liberation=liberation,grade_share=grade,
                   accepted_kg=round(accepted,6),separately_qualified_kg=round(useful,6),
                   useful_from_accepted=round(useful/accepted,6),useful_from_offer=round(useful/size,6),
                   passes_yield_nominal=useful/accepted>=.70)


def timeline():
    for intake,conversion,separate,dry,extra in product((.5,1.5,2.5),(2,3.5,5),(1,2),(1.5,3,5),(0,1)):
        hours=intake+conversion*(1+extra)+separate+dry+.5
        yield dict(precheck_h=intake,main_conversion_h=conversion,separation_h=separate,drying_h=dry,
                   grading_h=.5,extra_conversion_pass=extra,total_h=hours,passes_clock=hours<=12)


def site_cost():
    for fixed,batches,batch_cost,useful_kg,labor_min,staff in product(
            (220,1200,4600),(6,12,52,144,420),(1,3.5),(.70,1.25),(0,4,10),(28,44)):
        cash=fixed+batches*(batch_cost+labor_min*staff/60)
        yield dict(annualized_installed_and_fixed_cost=fixed,batches_per_year=batches,variable_nonlabor_per_batch=batch_cost,
                   qualified_output_kg_per_batch=useful_kg,staff_minutes_per_batch=labor_min,hourly_rate=staff,
                   annual_direct_cost=round(cash,6),direct_per_usable_kg=round(cash/(batches*useful_kg),6))
