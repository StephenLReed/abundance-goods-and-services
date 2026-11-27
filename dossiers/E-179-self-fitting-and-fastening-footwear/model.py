"""Replay fitted footwear cohorts, local operation and supplier economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import delivered, pair_reliability, runtime
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("adjacent_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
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


def adoption(inputs):
    for p in inputs:
        for year,scale in enumerate(RAMP,2028):
            count=lambda k:round(p[k]*scale)
            def scale_pass(group):
                return min(count(group+"_q2"),count(group+"_q4"))>=1000
            independent=p["independent_providers"]>=2 and count("min_provider_users")>=100
            closure=bool(independent and scale_pass("active_closure") and p["min_closure_first"]>=.90
                   and p["longest_seconds"]<=10 and p["least_cycles"]>=1000 and p["valid_safe_release"])
            both=bool(closure and scale_pass("active_fit") and p["min_foot_zone_and_trigger"]>=.90
                      and p["mean_practical_gain"]>=.10 and p["independent_lower95"]>0 and p["verified_heel_stability"])
            yield dict(case=p["case"],calendar_year=year,active_closure_candidates_q4=count("active_closure_q4"),
                       active_adaptive_candidates_q4=count("active_fit_q4"),active_independent_offline_q4=count("active_offline_q4"),
                       closure=closure,adaptive=both,offline=both and scale_pass("active_offline") and p["verified_offline_weeks"]>=6,
                       reach=both and bool(p["representative"]) and min(count("active_fit_q2"),count("active_fit_q4"))>=.01*p["eligible_adults"])


def forecast():
    rows=(("restricted",65.500,12.989,11.041,.779,74.829,11.694,14.791),
          ("central",86.000,37.236,32.768,7.447,59.626,3.075,38.442),
          ("fast_transfer",97.800,73.674,68.517,39.047,25.931,.391,73.966))
    fields=("closure","adaptive","offline","reach","ordered_passive","ordered_manual","exact_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 duty_and_energy=list(runtime()),pair_reliability=list(pair_reliability()),refit_and_cost=list(delivered()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
