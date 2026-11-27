"""Room capacity accounting, transition timing and cost per accepted use."""

from itertools import product


def zones():
    for area,fixed,storage,circulation,exercise in product((220,260,300,360,450),
                                                           (55,80,125),(25,45,75),(30,40,58),(90,100,122)):
        active=area-fixed-storage-circulation
        required={"work":75,"exercise":exercise,"supervised_nursery":120}
        yield dict(total_floor_sqft=area,fixed_unshared_sqft=fixed,storage_sqft=storage,separate_circulation_sqft=circulation,
                   reusable_activity_area_sqft=active,work_headroom_sqft=active-required["work"],
                   exercise_headroom_sqft=active-required["exercise"],
                   supervised_nursery_headroom_sqft=active-required["supervised_nursery"],
                   illustrative_all_modes_fit_separately=active>=max(required.values()),requires_site_and_egress_validation=True)


def capacity():
    for prep,motor,verify,blockage,fee,support,accepted in product(
            (.6,.85,1.15),(2.75,3.5),(1.1,1.8),(0,2.5,5.6),(9500,18000,31000),(430,650,1050),(100,250,500)):
        elapsed=prep+motor+verify+blockage
        yield dict(independent_clearance_time=prep,nominal_movement_minutes=motor,safe_state_validation_minutes=verify,
                   unresolved_blockage_minutes=blockage,illustrative_elapsed=round(elapsed,6),under_original_time_threshold=elapsed<=10,
                   installed_hardware_and_labor=fee,as_if_annual_capital_fraction=.18,annual_support=support,
                   accepted_switches_per_year=accepted,annualized_dollar_per_accepted=round((fee*.18+support)/accepted,4))
