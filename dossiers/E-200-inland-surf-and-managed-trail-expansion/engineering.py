"""Planning water, paid utilization and physical upkeep for inland recreation."""

from itertools import product
from math import ceil

ACRE_SQUARE_METRES=4046.8564224
ACRE_FEET_CUBIC_METRES=1233.4818375


def surf_unit_economics():
    for cap,hours,slots,occupancy,tariff,fixed_sponsor in product(
        (18_000_000,25_000_000,38_000_000),(1400,2000,2600),(16,32,64),(.5,.65,.80),(.11,.15,.21),(0,800000)
    ):
        recovery=cap*.08/(1-1.08**-20)
        metered_energy=hours*400
        operations=900000+1300000+metered_energy*tariff
        paid=round(hours*slots*occupancy)
        cost=recovery+operations
        yield dict(installed_capital=cap,site_open_hours=hours,bookable_slots_per_hour=slots,
                   useful_paid_occupancy=occupancy,ordinary_completed_customer_hours=paid,
                   illustrative_metered_kwh_open_hours=metered_energy,attributed_annual_capital=round(recovery),
                   cash_operations_before_capital=round(operations),annual_contract_offset=fixed_sponsor,
                   required_net_ticket_dollars=round(max(0,cost-fixed_sponsor)/paid,4),
                   pricing_at_75_requires_additional_support=round(max(0,cost-fixed_sponsor-75*paid)))


def water_sensitivity():
    for acres, gross_mm, caught_rain_mm, extra_loss, offset in product(
        (3.0,5.5,8.0),(2,5,8),(.1,.9,2),(5,15,35),(0,28,64)
    ):
        ev=acres*ACRE_SQUARE_METRES*gross_mm/1000*365/ACRE_FEET_CUBIC_METRES
        rain=acres*ACRE_SQUARE_METRES*caught_rain_mm/1000*365/ACRE_FEET_CUBIC_METRES
        makeup=max(0,ev-rain)+extra_loss
        yield dict(water_surface_acres=acres,mean_gross_evaporation_mm_per_day=gross_mm,
                   retained_rain_mm_per_day=caught_rain_mm,annual_gross_evaporation_acre_feet=round(ev,4),
                   other_unrecovered_loss_acre_feet=extra_loss,illustrative_site_makeup_acre_feet=round(makeup,4),
                   hypothetical_independently_verified_offsite_savings=offset,
                   regional_net_versus_separate_land_use=round(makeup-offset,4))


def route_upkeep():
    for sites,miles,rounds,labor,uptime,visits in product(
        (150,320,620),(3.2,6,10),(4,6),(1.3,2,3.5),(.85,.93,.97),(2500,7000,19000)
    ):
        original=miles*sites
        direct=original*rounds*labor
        yield dict(supported_systems=sites,modeled_unique_miles_if_deduplicated=round(original,3),
                   routine_activity_rounds=rounds,staffed_hours_per_mile_round=labor,annual_staffed_hours=round(direct),
                   expected_usable_advertised_route_mile_days_fraction=uptime,
                   original_annual_visits=sites*visits,min_available_miles_for_150x5km_scope=ceil(150*5/1.609344),
                   initial_route_access_target_met=uptime>=.9)
