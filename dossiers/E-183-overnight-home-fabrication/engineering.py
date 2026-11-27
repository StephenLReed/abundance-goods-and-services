"""Replay original clock, repeat attempt capacity and complete-custody economics."""

from itertools import product
from math import ceil


def clock():
    for grams,density,rate,beyond,margins,prep in product((30,150,400),(1.20,1.40),(5,8,11),(.25,.35),(1.25,2.25),(0,2)):
        forming=1000*grams/density/rate/3600
        total=forming*(1+beyond)+margins+prep
        yield dict(g=grams,g_per_cm3=density,net_mm3_per_second=rate,nondeposition_fraction=beyond,
                   setup_inspection_and_finish_h=margins,original_request_design_time_h=prep,
                   forming_h=round(forming,6),eligible_original_clock_h=round(total,6),
                   full_retry_allowed=2*total<=12)


def retry_capacity():
    for first,second,one_job_h,variable,attempts in product(
            (.82,.90,.96),(.55,.65,.85),(2.42,7.11,11.5),(2.495,5.8),(12,52,104)):
        success=first+((1-first)*second if 2*one_job_h<=12 else 0)
        yield dict(first_attempt_pass=first,conditional_retry=second,one_job_h=one_job_h,
                   by_12h_within_assumed_clock=round(success,6),attempts_per_year=attempts,
                   estimated_first_pass_cost_per_accepted=round((180/attempts+variable)/first,6))


def tube_capacity():
    for order,carrier,packing,reliability in product((15,32,54),(3.4,8,15),(.65,.75,.90),(.96,.98,.995)):
        transfers=ceil(order/(packing*carrier))
        yield dict(unpacked_order_l=order,nominal_carrier_l=carrier,effective_fraction=packing,
                   minimum_separate_transfers=transfers,independent_first_capsule=reliability,
                   original_complete_order_probability=round(reliability**transfers,7))


def network_budget():
    branches=(("bulk_tube_central",610000,185,.75,6.4,(1,1,1,2,2,3,4,6,8,10)),
              ("bulk_tube_dense_conditional",470000,290,1.05,4.9,(1,2,2,4,6,9,13,18,24,31)))
    for case,site_cost,homes,weekly,var,start in branches:
        deployed=cash=peak=npv=0
        for i,added in enumerate(start,1):
            deployed+=added
            moves=round(deployed*homes*52*weekly)
            spend=site_cost*added+deployed*47000+var*moves+640000*1.025**(i-1)
            receipts=deployed*(72000+homes*21*12)
            free=receipts-spend
            cash+=free
            peak=max(peak,-cash)
            npv+=free/1.12**i
            yield dict(case=case,calendar_year=2028+i,installed_sites=deployed,paid_homes=deployed*homes,
                       complete_order_volume_assumption=moves,collections=round(receipts),construction_and_ops=round(spend),
                       free_cash=round(free),peak_funding=round(peak),npv_to_date=round(npv))
