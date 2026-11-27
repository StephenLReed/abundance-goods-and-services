"""Complete load reliability, technician cost and timed service sizing."""

from itertools import product
from math import comb


def accepts_at_least(p, successes, attempts):
    return sum(comb(attempts,i)*p**i*(1-p)**(attempts-i) for i in range(successes,attempts+1))


def scale():
    for count, item_p, plant_p, affected_site_probability in product(
            (12,20,30,44),(0.985,.995,.998,.9991),(.95,.97,.99),(0,.03,.12)):
        line_yield=item_p**count
        complete=plant_p*line_yield
        home=accepts_at_least(complete,18,20)
        yield dict(original_items=count,per_item_independent_acceptance=item_p,washer_dryer_technical_yield=plant_p,
                   one_load_all_item_yield=round(complete,6),five_homes_prob_at_least_18_each=round(home**5,6),
                   probability_shared_install_fails_window=affected_site_probability,
                   five_homes_with_independent_site_level_disruption=round((home*(1-affected_site_probability))**5,6))


def workflow():
    for garments, fold_speed, cycle, labor, watts, hourly in product(
            (18,30,42),(23,30,40,60),(1.8,2.2,3.3),(4,10,18,27),(50,180,520),(18,32,49)):
        handling=garments/fold_speed
        yield dict(items=garments,fold_items_per_hour=fold_speed,wash_dry_hours=cycle,
                   sorting_handling_and_storage_overhead_hours=.65,serial_elapsed_hours=round(cycle+handling+.65,5),
                   allowed_time_planning_floor=cycle+handling+.65<=8,active_handling_minutes=labor,
                   labor_cost_per_load=round(labor*hourly/60,2),handling_wh=round(watts*(handling+.65),4),
                   wash_dry_electricity_accounted_separately=True)


def ownership():
    for kit,months,loads,fee,power_and_water,dispatch in product(
            (850,1700,3400,5500),(36,60),(6,12,20),(12,24,37),(.50,.92,1.50),(.15,.35,.8)):
        owned_month=kit/months+fee
        yield dict(provider_kit_landed=kit,paid_use_months=months,finished_loads_per_month=loads,
                   monthly_platform_and_service_fee=fee,appliance_energy_and_water_per_load=power_and_water,
                   monthly_field_visit_reserve_per_load=dispatch,
                   undiscounted_equivalent_cost_per_load=round(owned_month/loads+power_and_water+dispatch,2),
                   household_existing_washer_dryer_plant_attribution="excluded")
