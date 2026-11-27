"""Screen room recovery, shared readiness and measured operating budgets."""

from itertools import product
from math import prod


def readiness():
    for degree,capacity,power,travel,leak,cop in product((1,2,3,5),(.45,.8,1.15),(1,2,3),(15,30,60,90,150),(.2,.35,.6),(2.4,3,3.7)):
        thermal=degree*capacity
        ramp=60*thermal/power
        yield dict(initial_room_delta_c=degree,thermal_capacity_kwh_per_c=capacity,
                   net_adjustment_kw=power,available_lead_minutes=travel,
                   required_adjustment_minutes=round(ramp,5),indicated_at_target_by_checkin=ramp<=travel,
                   thermal_kwh=thermal,minimum_electric_kwh_screen=round(thermal/cop,5),
                   extra_hour_hold_electric_kwh=round(leak/cop,5),cop=cop)


def jointly_ready():
    for assignment,temperature,stock,scene,in_band,two_pass in product(
        (.93,.965,.985,.995),(.93,.965,.985,.995),(.93,.965,.985,.995),(.97,.99,.998),(.96,.99),(.25,.45,.72)
    ):
        outcome=prod((assignment,temperature,stock,scene,in_band))
        yield dict(assignment_retention=assignment,thermal_ready_conditional=temperature,
                   stocking_conditional=stock,lighting_conditional=scene,first_15min_conditional=in_band,
                   joint_room_readiness=round(outcome,6),readiness_floor=outcome>=.90,
                   conditional_dual_operator_repeat_share=two_pass,raw_cross_operator_two_setup_probability=round(outcome*outcome*two_pass,6))
