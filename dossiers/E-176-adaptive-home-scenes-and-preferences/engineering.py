"""Physical timing and repeated scene reliability sensitivities."""

from itertools import product
from math import comb, exp, prod


def first_response(elapsed,tau,errors_at_start):
    return errors_at_start*exp(-elapsed/tau)


def family_gate(p,required=9,events=10):
    return sum(comb(events,k)*p**k*(1-p)**(events-k) for k in range(required,events+1))


def sensitivity():
    for profile,device,hub_risk,room_tau,lead in product(
        (.94,.96,.98,.992),(.96,.975,.987),(0,.03,.1), (20,40,60),(15,30,60,90)
    ):
        scene=prod((.99,.98,device,.995,profile))
        steady=family_gate(scene)**3
        recovered=1-first_response(lead,room_tau,1)
        yield dict(authority_and_profile_first_acceptance=profile,thermal_device_timing_rate=device,
                   shared_window_outage_risk=hub_risk,room_time_constant_min=room_tau,minutes_prepared=lead,
                   independent_joint_scene_success=round(scene,6),three_family_gate_independent=round(steady,6),
                   three_families_with_shared_catastrophic_block=round((1-hub_risk)*steady,6),
                   fraction_of_step_reached=round(recovered,6),residual_from_3c_step=round(3*(1-recovered),6))


def furniture_power():
    for units,draw,hours,vent,p in product((1,2,4),(30,55,95),(1,2,5),(0,5,12),(.14,.2,.33)):
        load=units*(draw+vent)*hours/1000
        yield dict(occupied_zones=units,active_w_per_zone=draw,extra_fans_w_per_zone=vent,hours=hours,
                   yearly_daily_use_kwh=round(load*365,3),one_session_kwh=round(load,3),
                   dollars_for_year=round(load*365*p,2),rate=p,
                   usable_local_heat_transfer_requires_measurement=True)
