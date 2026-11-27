"""Scenario sensitivities for co-delivery, weather, rare notices and physical work."""

from itertools import product
from math import ceil


def reliability():
    for per_stage, shared_outage, tasks in product((.89,.92,.94,.97,.99), (0,.02,.06,.10), (2,3,4)):
        joint = (1-shared_outage)*per_stage**tasks
        required = (.90/(1-shared_outage))**(1/tasks)
        yield dict(stratum_local_task_margin=per_stage, shared_trip_loss=shared_outage,
                   distinct_required_tasks=tasks, illustrative_same_trip_completion=round(joint,6),
                   task_margin_for_ninety_pct=min(1,round(required,6)), modeled_joint_threshold=joint>=.90)


def loads():
    for total_kg, ascent, wind in product((10,45,70),(75,150,250),(7,10,14)):
        potential_wh=total_kg*9.80665*ascent/3600
        pressure=.5*1.2*wind**2
        yield dict(combined_transport_mass_kg=total_kg,ascent_m=ascent,ideal_gravitational_work_wh=round(potential_wh,3),
                   hypothetical_air_speed_mps=wind,ideal_air_pressure_pa=round(pressure,3),
                   modeled_unit_coefficient_force_on_three_m2_n=round(3*pressure,3))


def notice_load():
    for prevalence, recall, false, windows, dependence in product((.001,.003,.01),(.90,.95),(.001,.004,.01),(300,500,900),(1,1.4,2)):
        true=10_000*prevalence*recall
        notices=10_000*(1-prevalence)*false
        upper=1-.05**(dependence/windows)
        yield dict(assumed_real_event_share=prevalence,assumed_recall=recall,assumed_false_notice_share=false,
                   true_notices_per_10k=round(true,3),false_notices_per_10k=round(notices,3),
                   predictive_value=round(true/(true+notices),6),negative_windows=windows,variance_multiplier=dependence,
                   modeled_zero_false_upper95=round(upper,6),minimum_zero_false_windows=ceil(298.073*dependence))
