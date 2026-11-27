"""Size original rounds of surface proof, many-site reliability and hidden staff costs."""

from itertools import product
from math import ceil, comb


def site_precision():
    for sites, unit_count, per_unit in product((20,40,100),(8,12,25,60),(.86,.90,.93,.96,.99)):
        need=ceil(.9*unit_count)
        pass_one=sum(comb(unit_count,k)*per_unit**k*(1-per_unit)**(unit_count-k) for k in range(need,unit_count+1))
        yield dict(sites=sites,original_opportunities_per_site_period=unit_count,minimum_site_pass=need,
                   minimum_originals_per_period=sites*unit_count,assumed_same_event_pass_rate=per_unit,
                   illustrative_each_site_period_pass=round(pass_one,8),independent_all_site_periods_pass=pass_one**(sites*2))


def hidden_labor():
    for field_share, exceptions, travel_and_setup, skilled_pay_ratio in product(
        (.07,.12,.20,.38),(.025,.055,.10),(.015,.04,.09),(1,1.15,1.35)
    ):
        hours=field_share+exceptions+travel_and_setup
        labor_cost=hours*skilled_pay_ratio
        yield dict(direct_task_share_of_reference_hours=field_share,exception_and_standby_hours_share=exceptions,
                   setup_training_and_travel_share=travel_and_setup,effective_hourly_pay_ratio=skilled_pay_ratio,
                   summed_hours_share=round(hours,6),effective_real_labor_cost_share=round(labor_cost,6),
                   both_eighty_percent_reductions=hours<=.2 and labor_cost<=.2)


def original_loaded_windows():
    for activity_uses, service_fraction, extra_shutdown_pct in product((500,2000,8000),(.50,.75,.94),(0,.04,.12)):
        weighted_success=service_fraction*(1-extra_shutdown_pct)
        yield dict(original_scoped_duty=activity_uses,awake_service_availability=service_fraction,
                   shared_shutdown_share=extra_shutdown_pct,maximum_completed_work_units=round(activity_uses*weighted_success),
                   modeled_90_percent_original_completion=weighted_success>=.90)
