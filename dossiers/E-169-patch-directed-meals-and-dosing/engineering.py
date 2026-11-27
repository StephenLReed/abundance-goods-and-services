"""Replay hypothetical joint acceptance and conditional literal-branch funding."""

from itertools import product
from math import prod


def reliability():
    combinations=(("meal_base",(.98,.95,.97,.97)),("meal_central",(.992,.972,.976,.978)),
                  ("meal_high",(.998,.987,.989,.989)),("release_base",(.998,.998,.997,.998)),
                  ("release_stress",(.998,.998,.990,.997)))
    for label,rates in combinations:
        yield dict(case=label,stage_one=rates[0],stage_two=rates[1],stage_three=rates[2],stage_four=rates[3],
                   conditional_first_pass=round(prod(rates),7))


def incidents():
    for size,risk in product((200,1600,40000,200000),(.001,.0001,.00001)):
        yield dict(illustrative_independent_original_opportunities=size,assumed_event_rate=risk,
                   expected_events=round(size*risk,5),zero_event_upper95=round(1-.05**(1/size),8))


def literal_funding():
    phases=("scope_and_partner_evidence","qualified_assay_path","shared_platform_study","original_cohort_audit","continuous_field_assurance")
    starts=(("no_external_platform",0,0),("late_platform",2036,1),("conditional_high",2033,1))
    for label,ready,exists in starts:
        cumulative=0
        npv=0
        for index,year in enumerate(range(2028,2038),1):
            engaged=exists and year>=ready
            stage=0 if not engaged else min(year-ready+1,len(phases)-1)
            gross=(1.1,3.2,5.8,8.2,4.5)[stage]*1e6
            funding=(.55,1.7,3.7,5.0,2.5)[stage]*1e6
            net=funding-gross
            cumulative+=net
            npv+=net/(1.12**index)
            yield dict(case=label,year=year,stage=phases[stage],incremental_program_cost=round(gross),
                       committed_if_funded_partner_support=round(funding),incremental_net=round(net),
                       cumulative_own_funding=round(-cumulative),discounted_net=round(npv))
