"""Published outcomes and date, cohort and study sensitivities."""

from math import log
from acceptance import lower_binomial


FORECAST=(
    ("limited",.26,5.674,.87160,.00040,.00002,.38220,.01082,.01371,29.71999,13.86319),
    ("central",.53,18.707,5.82646,.03433,.00279,2.62605,.16564,.29877,50.48816,29.90999),
    ("strong_healthspan",.76,49.720,30.01320,.99424,.22845,19.77696,3.71176,7.41312,76.68355,62.18583),
)


def approved_forecast():
    keys=("scenario","favorable_transfer_weight","one_at_30_pct","five_at_30_pct","survival_pct",
          "joint_survival_function_pct","one_at_34_pct","one_at_40_pct","one_at_34_function_pct",
          "moderate_ordered_pct","moderate_and_paid_ordered_pct")
    for row in FORECAST:
        yield dict(zip(keys,row))


def survivorship():
    for age20, annual_survival in ((.03,.80),(.06,.90),(.105,.99),(.13,.99),(.30,.99),(.57,.99),(.70,.99),(.57,.95)):
        limit = age20 * annual_survival**10
        yield dict(alive_at_20_share=age20, assumed_annual_survival_at_20_to_30=annual_survival,
                   upper_modeled_share_at_30=round(limit,6), minimum_nominal_10pct_possible=limit>=.10,
                   depicted_planning_half_share_possible=limit>=.50)


def cohort_counts():
    for n, count, function in ((10000,1000,250),(10000,1050,295),(10000,1200,350),
                               (10000,5100,4080),(10000,95,25)):
        l_surv=lower_binomial(count,n)
        l_func=lower_binomial(function,count)
        yield dict(original_births=n, confirmed_alive_at_30=count, functional=function,
                   survival_lower95=round(l_surv,6), function_lower95=round(l_func,6),
                   pass_birth_cohort=l_surv>.10 and l_func>=.25)


def study_sizing():
    for usual, improved in ((2,3),(3,4),(4,5),(5,6)):
        ratio=usual/improved
        event_count=4*(1.959964+.841621)**2/log(ratio)**2
        yield dict(selected_usual_median_years=usual, selected_intervention_median_years=improved,
                   exponential_design_hazard_ratio=round(ratio,5),
                   statistical_events_for_detecting_difference_80pct=round(event_count,1))
