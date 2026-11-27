"""Replay protected state persistence, uncommon ordinary use and commercial services."""

from csv import DictReader
from pathlib import Path
import sys
from math import ceil, exp, log

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from datetime import datetime
from acceptance import Choice, Period, Session, evidence
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("depicted_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
           ("central_staffed","central",.115,1,1.05,1,True))


def value(key,raw):
    if key in {"case","offer"}:
        return raw
    if "|" in raw:
        return list(map(int,raw.split("|")))
    return float(raw) if "." in raw else int(raw)


def load(filename):
    with (HERE/filename).open(newline="") as file:
        return [{k:value(k,v) for k,v in row.items()} for row in DictReader(file)]


def commercial(offers):
    for p in offers:
        term=dict(first_year=p["opening"],operating_years=YEARS,discount_rate=RATE,working_capital_fraction_of_revenue=.08)
        for label,path,churn,price,cost,conversion,late in SCENARIOS:
            offer={**p,"central_us_new":p[path],"us_sam":p["us_buyers"],"export_sam":p["export_buyers"],
                   "fixed_opex_annual_growth":.025}
            case=dict(churn=churn,price_multiplier=price,cost_multiplier=cost,new_account_multiplier=conversion)
            us,ex=plan_account_sales(offer,case,YEARS)
            if late:
                share=1-p["robot_dependent_new_account_fraction"]
                for i in range(max(0,2033-p["opening"]),YEARS):
                    us[i],ex[i]=round(us[i]*share),round(ex[i]*share)
            for row in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**row)


def markets(offers):
    for p in offers:
        us,ex,price=p["us_buyers"],p["export_buyers"],p["annual_us_fee"]
        yield dict(offer=p["offer"],assumed_us_buyers=us,assumed_global_buyers=us+ex,annual_us_TAM=us*price,
                   annual_global_TAM=round((us+ex*p["export_price_fraction"])*price))


def normal_choice(minute,reentry=False):
    return Choice(minute,True,True,True,True,True,reentry)


def simulated(name, provider, route):
    start=datetime(2036,8,29,8)
    if route=="main":
        ranges=[(0,350,True),(350,375,False),(375,705,True),(705,740,False),(740,1060,True),
                (1060,1100,False),(1100,1420,True),(1420,1460,False),(1460,1800,True)]
        choices=tuple(normal_choice(t) for t in (345,680,1015,1350,1690))
        rest=-1
    else:
        ranges=[(0,340,True),(340,360,False),(360,665,True),(665,1085,False),
                (1085,1390,True),(1390,1415,False),(1415,1800,True)]
        choices=tuple(normal_choice(t,t==1085) for t in (305,600,1085,1310,1620))
        rest=665
    periods=tuple(Period(a,b,active,active,active,a==rest) for a,b,active in ranges)
    return Session(name,provider,start,periods,choices,True,True,True,True,True,True,True)


def proof(cases):
    for p in cases:
        principal=tuple(simulated(f"adult-{i}",f"operator-{i%2}","main") for i in range(p["long_observed_fixture"]))
        reserve=tuple(simulated(f"rest-adult-{i}",f"rest-operator-{i%2}","rest") for i in range(3))
        yield dict(case=p["case"],once=evidence(principal,"main",1),
                   main=evidence(principal,"main"),
                   near_continuous=evidence(principal,"near_continuous"),
                   protected_rest=evidence(reserve,"protected_rest"),
                   after_threshold_acute_subcase=evidence(principal,"main") and
                   any(s.acute_after_thresholds() for s in principal),
                   validated_national_reach=False)


def adoption(cases):
    ramp=(.025,.064,.139,.23,.36,.51,.665,.83,1,1.14)
    for p in cases:
        persistent=p["reachable_adults"]*p["annual_active_share"]*p["persistent_activity_share"]
        for year,m in enumerate(ramp,2028):
            active=min(p["reachable_adults"],round(persistent*m))
            rate=p["natural_main_rate"]
            expected=active*rate*p["corroborated_share"]
            yield dict(case=p["case"],year=year,regular_persistent_access=active,
                       elects_session_rest_policy=round(active*p["multi_session_opt_in"]),
                       assumed_expected_ordinary_threshold_sessions=round(active*rate,3),
                       independently_corroborated_count_expectation=round(expected,3),
                       national_one_tenth_percent_count=round(.001*p["us_adults"]),
                       reachable_needed_at_high_target=round(p["high_target_protected"]/
                       (p["annual_active_share"]*p["persistent_activity_share"]*p["multi_session_opt_in"])))


def capacity(stock):
    for p in stock:
        if p["year"]!=TARGET:
            continue
        eligible=p["regular_persistent_access"]
        concurrently_connected=round(eligible*.032)
        capacity=concurrently_connected*1.35
        for path,watts,mbps,seconds_per_user in (("portable_local_state",19,.3,4),("rendered_cloud",72,18,4),
                                                 ("professional_simulation",105,32,14)):
            yield dict(case=p["case"],path=path,peak_participants=concurrently_connected,
                       engineered_peak_35_pct_reserve=round(capacity),
                       peak_watts=round(capacity*watts),peak_network_gbps=round(capacity*mbps/1000,3),
                       annual_support_hours=round(eligible*26*seconds_per_user/3600),
                       powered_30_hour_kwh=watts*30/1000)


def observed_rate_sensitivity(cases):
    for p in cases:
        for participation in (0,.000005,.000015,.0001):
            source=round(p["reachable_adults"]*p["annual_active_share"]*p["persistent_activity_share"])
            expected=source*participation*p["corroborated_share"]
            lower_count=exp(-expected)*(1+expected+expected**2/2)
            yield dict(case=p["case"],assumed_event_per_us_active_user_year=participation,
                       modeled_corroborated=expected,poisson_at_least_three_variation=1-lower_count,
                       national_zero_positive_panel_needed_at_0_1_percent=ceil(log(.05)/log(1-.001)))


def official():
    rows=(("low",.7718,.3257,.1078,.0261,.0022,.0009,.0020,.1773),
          ("central",.9332,.5864,.2801,.1317,.0211,.0120,.0189,.3616),
          ("high",.9748,.7667,.5153,.3350,.1072,.0693,.0815,.3870))
    for case,technical,choice,first,main,continuous,reach,acute,protected in rows:
        yield dict(case=case,technical=technical,choice_and_exit=choice,one=first,main=main,
                   near_continuous=continuous,representative_reach=reach,acute_after_thresholds=acute,
                   ordered_protected_rest=protected)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    stock=list(adoption(cases))
    cash=list(commercial(offers))
    reports=dict(qualification=list(proof(cases)),adoption=stock,infrastructure=list(capacity(stock)),
                 corroboration_sensitivity=list(observed_rate_sensitivity(cases)),
                 approved_forecast=list(official()),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
