"""Illustrative root mass, route duration and installed landscaping economics."""

from itertools import product
from math import pi


def load():
    for diameter,depth,dry,water in product((.35,.60,.85),(.25,.35,.45),(950,1300,1550),(0,.25)):
        volume=pi*(diameter/2)**2*depth
        yield dict(approx_cylinder_diameter_m=diameter,depth_m=depth,soil_dry_density=dry,
                   fractional_water_volume=water,soil_dry_kg=round(volume*dry,6),
                   soil_water_plus_dry_kg=round(volume*(dry+1000*water),6))


def route():
    for plants,minutes,batch,other,first in product((12,36,96),(3,5,9),(1,2),(1,2,4),(.95,.98,.995)):
        hours=other+plants*minutes/60/batch
        yield dict(original_live_placements=plants,minutes_per_transit_cycle=minutes,plants_per_trip=batch,
                   additional_qualified_site_work_hours=other,estimated_total_hours=round(hours,5),
                   individual_first_success=first,independent_all_placements_correct=round(first**plants,6))


def cost():
    for fixed,visits,staff_time,rate,inputs,qualified in product(
            (4500,17000,79000),(30,95,240),(1,2.5,5),(34,52),(48,98,187),(.84,.94)):
        unit=(fixed/visits+staff_time*rate+inputs)/qualified
        yield dict(cluster_annual_fixed=fixed,original_night_visits=visits,human_active_hours_each=staff_time,
                   hourly_cash=rate,cost_of_stock_and_route_on_each=inputs,original_outcome=qualified,
                   direct_per_accepted_night=round(unit,6))
