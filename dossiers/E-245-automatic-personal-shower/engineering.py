"""Measured outlet arithmetic, household cohort sensitivities and funded assurance."""
from math import comb, prod


def outlet_load():
    for flow in (5.7,7.6,9.5):
        for rise in (14,20,26):
            yield dict(flow_liters_per_minute=flow,measurement_delta_kelvin=rise,
                       thermal_kilowatts=round(flow/60*4.186*rise,3),
                       supplied_liters_in_10_seconds=round(flow/6,3),
                       supplied_liters_in_30_seconds=round(flow/2,3))


def tail(n, minimum, p):
    return sum(comb(n,k)*p**k*(1-p)**(n-k) for k in range(minimum,n+1))


def enrollment():
    for stages in ((.98,.97,.98,.98),(.96,.95,.96,.97),(.993,.992,.989,.993)):
        episode=prod(stages)
        home=tail(20,18,episode)
        yield dict(correct_start=stages[0],correct_profile=stages[1],temperature=stages[2],stop=stages[3],
                   episode_rate=round(episode,6),one_home_count_gate=round(home,6),
                   at_least_20_total_at_30=round(tail(30,20,home),6),
                   two_distinct_groups_with_10_of_15=round(tail(15,10,home)**2,6))


def support_cost():
    for name,parts,qualified_labor,commission,annual in (
            ("local",705,340,180,88),("automatic",1020,550,335,157),("context_local_edge",1415,700,445,202)):
        install=parts+qualified_labor+commission
        for years in (6,10,14):
            yield dict(offer=name,qualified_install_2026_usd=install,lifetime_years=years,recur_maintenance=annual,
                       annual_ownership_plus_maintenance=round(install*.05/(1-1.05**(-years))+annual,2))


def assurance_funding():
    stages=(.46,.71,.93,1.20,1.51,1.96,2.52,3.15,4.40,2.28)
    for name,funding,ready,over in (("central",.58,None,1),("high",.75,2035,1),
                                   ("authorization_delay",.58,2037,1),("high_overrun",.75,2035,1.3)):
        gap=0
        for year,planned in enumerate(stages,2028):
            expanded=ready is not None and year>=ready
            cost=planned*(over if expanded else (.68 if year>=2035 else 1))
            gap+=cost*(1-funding)/1.12**(year-2027)
            yield dict(case=name,calendar_year=year,full_ready=expanded,verification_outlay=round(cost*1e6),
                       assumed_funding=round(cost*funding*1e6),present_gap=round(gap*1e6))
