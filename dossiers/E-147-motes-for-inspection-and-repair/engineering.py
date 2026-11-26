"""Sanity checks for physical assets, time, energy and original work-order reliability."""

from itertools import product
from math import comb


def energy_time():
    for power,speed,fraction in product((25,75,150),(3,15,50),(.10,.20)):
        # Selected one-gram vehicle, 120 Wh/kg source and 80% usable energy.
        usable_mWh=.001*fraction*120*1000*.8
        minutes=60*usable_mWh/power
        work_minutes=4000/speed/60+6
        yield dict(body_mass_g=1,battery_fraction=fraction,average_mW=power,motion_mm_per_second=speed,
                   selected_usable_mWh=round(usable_mWh,5),illustrative_usable_minutes=round(minutes,5),
                   mission_minutes=round(work_minutes,5),reserve_minutes=round(minutes-work_minutes,5))


def qualified_envelope():
    for mm in (10,20,35,45,50):
        yield dict(max_body_mm=mm,max_similar_shape_volume_relative_to_50mm=(mm/50)**3)


def reliability():
    for label,rate in (("selected_central_stages",.98*.94*.97*.98),("variable_scope",.90*.92*.80*.95),
                       ("high_design_target",.96)):
        single=sum(comb(30,k)*rate**k*(1-rate)**(30-k) for k in range(26,31))
        yield dict(case=label,per_order_independent_rate=round(rate,6),chance_at_least_26_independent=round(single,6),
                   both_independent_90_day_cohorts=round(single**2,6))


def approved_forecast():
    fields=("case","two_domain_pct","both_autonomous_pct","strict_inspection_pct","retained_repair_pct",
            "matched_repair_ordered_pct","wall_correction_pct","strict_both_pct","larger_probe_ordered_pct",
            "accessible_or_human_ordered_pct","core_share_of_core_or_probe_pct")
    for row in (
        ("constrained",10.356,2.900,.932,1.139,80.077,.137,.365,68.130,15.275,13.194),
        ("central",30.432,14.607,7.304,6.695,82.108,2.009,2.812,57.046,10.143,34.788),
        ("fast",59.468,42.817,29.139,25.571,68.474,12.274,16.621,35.668,4.329,62.508),
    ):
        yield dict(zip(fields,row))
