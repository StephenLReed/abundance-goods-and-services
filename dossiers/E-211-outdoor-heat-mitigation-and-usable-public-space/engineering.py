"""Heat, electricity and occupancy sensitivities under original hot-hour accounting."""

from itertools import product
from math import atan, sqrt
from statistics import NormalDist


def wet_bulb_stull(air_c, rh_pct):
    return (air_c*atan(.151977*sqrt(rh_pct+8.313659))+atan(air_c+rh_pct)
            -atan(rh_pct-1.676331)+.00391838*rh_pct**1.5*atan(.023101*rh_pct)-4.686035)


def mist_budget():
    for air,rh,flow,benefit,effective in product((38,42,46),(20,35,60),(2.5,5),(1,3,5),(.45,.6,.8)):
        theoretical=air-wet_bulb_stull(air,rh)
        heat=flow*1.006*benefit
        water=heat*3600/(2400*effective)
        yield dict(outdoor_air_c=air,relative_humidity_pct=rh,airflow_kg_s=flow,
                   indicated_wet_bulb_c=round(air-theoretical,4),provisional_air_cooling_c=benefit,
                   ideal_dry_to_wet_headroom_c=round(theoretical,4),effective_fraction=effective,
                   bulk_water_l_h=round(water,5),design_space_only=True)


def surface_load():
    for area,heat,cop,h,t in product((90,150,260),(80,150,250),(1.8,2.7,3.6),(240,360,600),(.12,.16,.22)):
        thermal=area*heat/1000
        kwh=thermal/cop*h
        yield dict(occupied_area_m2=area,thermal_load_w_m2=heat,nominal_system_COP=cop,operating_hours=h,
                   thermal_kw=round(thermal,5),electric_kwh=round(kwh,5),direct_electric_cost_dollars=round(kwh*t,2))


def original_occupancy():
    for baseline, improvement, closure in product((10,30,65),(.20,.28,.40,.53),(0,.03,.095,.15)):
        delivered=baseline*(1+improvement)*(1-closure)
        yield dict(exposed_original_visitor_minutes_per_scheduled_hour=baseline,occupied_open_only_improvement=improvement,
                   proportion_of_original_scheduled_hours_closed=closure,mainscope_average_with_zeros=round(delivered,5),
                   original_relative_gain=round(delivered/baseline-1,6),hits_original_twenty_percent=delivered/baseline>=1.2)


def lower_wilson(proportion,n):
    if not n:
        return 0
    z=NormalDist().inv_cdf(.95)
    scale=1+z*z/n
    return (proportion+z*z/(2*n)-z*sqrt(proportion*(1-proportion)/n+z*z/(4*n*n)))/scale
