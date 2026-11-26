"""Reproduce the approved forecast and workload, traction and referral arithmetic."""

from itertools import product
from math import comb


def forecast():
    k=("case","walk_pct","public_pct","groom_pct","cleanup_pct","outside_cleanup_pct","observation_pct","exam_pct",
       "all_four_pct","same_home_pct","expanded_pct","ordered_specialty_pct","ordered_staff_pct","pair_core_share_pct")
    for row in (
        ("restricted",13.680,3.557,36.560,73.600,17.664,46.400,11.136,2.806,.505,.870,75.811,16.892,3.569),
        ("central",36.430,16.393,61.010,90.200,42.394,71.560,31.486,18.511,7.219,10.551,73.340,7.171,20.153),
        ("fast",77.5,55.8,88.390,98.01,70.567,91.390,60.317,64.213,44.307,50.086,34.713,1.009,64.910)):
        yield dict(zip(k,row))


def traction():
    for mass,friction,normal in product((20,35,55),(.20,.45,.65),(.80,1)):
        yield dict(vehicle_kg=mass,friction_assumption=friction,driven_contact_weight_fraction=normal,
                   idealized_max_horizontal_force_N=round(mass*9.80665*friction*normal,2))


def first_pass():
    for name,success in (("study_central_sessions",.98*.95*.99*.96),("study_fast_sessions",.99**3*.98),
                         ("planning_condition",.90)):
        local=sum(comb(20,k)*success**k*(1-success)**(20-k) for k in range(18,21))
        yield dict(case=name,selected_independent_job_success=round(success,6),local_18_in_20=round(local,6),
                   five_independent_homes=round(local**5,6),
                   five_homes_four_independent_families=round(local**20,8))


def screening():
    for rate,specificity in product((.005,.01,.05),(.95,.99,.995)):
        true=10000*rate*.9
        false=10000*(1-rate)*(1-specificity)
        yield dict(hypothetical_interval_event_rate=rate,hypothetical_sensitivity=.9,specificity=specificity,
                   true_alerts=round(true,2),false_alerts=round(false,2),precision=round(true/(true+false),5))
