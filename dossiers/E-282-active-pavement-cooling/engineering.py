"""Sizing and economic sensitivities. Positive extracted heat requires field metering."""

from itertools import product
from math import log


def lifecycle(cost, year_cost, overhaul, salvage, rate=.04):
    years=15
    return (cost+sum(year_cost/(1+rate)**y for y in range(1,years+1))
            +overhaul/(1+rate)**8-salvage/(1+rate)**years)


def radiator(ground_c, rest_c, view):
    return (view*(ground_c+273.15)**4+(1-view)*(rest_c+273.15)**4)**.25-273.15


def sizes():
    for area,flux,performance,hours,dry_bulb,rel_humidity in product(
        (90,150,260),(80,150,250),(1.8,2.7,3.5,5.5),(250,360,650),(35,38,42),(.25,.55,.65)
    ):
        thermal=area*flux/1000
        power=thermal/performance
        dew_a=17.62*dry_bulb/(243.12+dry_bulb)
        dew_b=log(rel_humidity)+dew_a
        yield dict(surface_m2=area,thermal_flux_w_m2=flux,final_energy_ratio=performance,
                   full_load_equivalent_hours=hours,reference_air_c=dry_bulb,rh=rel_humidity,
                   dew_point_c=round(243.12*dew_b/(17.62-dew_b),4),
                   thermal_kw=thermal,water_equiv_kg_s_at_4k=round(thermal/(4.186*4),4),
                   electric_kw=round(power,5),sink_kw_if_all_auxiliaries_reject_at_sink=round(thermal+power,5),
                   extracted_kwh=round(thermal*hours),electric_kwh=round(power*hours),
                   direct_electric_dollars_at_16c=round(power*hours*.16,2),
                   strictly_arithmetic_ratio_at_least_3=performance>=3)
