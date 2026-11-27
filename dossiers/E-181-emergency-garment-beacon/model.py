"""Replay wearable emergency scopes and staffed response economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import confounding, exposure, reserve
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
            count=lambda key:round(p[key]*scale)
            def full(key):
                return min(count(key+"_q2"),count(key+"_q4"))>=1000
            local=(p["providers"]>=2 and count("min_provider")>=100 and full("local") and p["worst_optical"]>=.90
                   and p["min_reserve_minutes"]>=30 and min(p["min_local_route"],p["min_local_offline"])>=.90
                   and p["worst_resolution_seconds"]<=2 and p["unauthorized_events"]==0)
            both=local and full("dual") and p["responder_orgs"]>=2 and p["min_fleet_route"]>=.90
            danger=(both and count("validated_target_incidents")>=50 and p["sensitivity"]>=.90 and p["lower_sensitivity"]>=.80
                    and p["upper_false_light_per10k"]<=1 and p["actual_nonincident_hours"]>0)
            response=(both and p["correct_response"]>=.90 and p["improvement"]>=.20 and p["lower_improvement"]>0
                      and p["erroneous_dispatch_upper100k"]<=1 and p["actual_dispatch_hours"]>0)
            yield dict(case=p["case"],calendar_year=year,local_candidates_q4=count("local_q4"),dual_candidates_q4=count("dual_q4"),
                       local=local,dual=both,danger=danger,response=response,
                       reach=both and bool(p["representative"]) and min(count("dual_q2"),count("dual_q4"))>=.01*p["adult_population"])


def forecast():
    rows=(("restricted",44.400,16.560,2.680,2.697,.994,73.427,9.612,18.403),
          ("central",74.400,48.715,16.010,15.582,9.743,48.721,2.513,49.997),
          ("fast_transfer",94.650,85.110,55.460,56.500,44.257,14.667,.221,85.300))
    fields=("local","dual","danger","response","reach","ordered_removable","ordered_ordinary","exact_among_paired")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 power_reserve=list(reserve()),rare_event_exposure=list(exposure()),trigger_confounding=list(confounding()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
