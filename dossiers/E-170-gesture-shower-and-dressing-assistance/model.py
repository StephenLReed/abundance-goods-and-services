"""Replay auditable shower and dressing deployments and supplier service economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import gestures, reliability, staffed_time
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
            count=lambda key:round(scale*p[key])
            offers=p["min_independent_offerings"]>=2
            shower=(offers and p["independent_shower_scope"] and count("shower_original_sites")>=5
                    and p["min_cleanser_class_ok"]>=.90 and p["accepted_shower_first"]>=.90 and p["extra_per_100_noncommands"]<=2)
            dress=(offers and p["independent_dressing_scope"] and count("dressing_original_sites")>=5
                   and p["accepted_dressing_first"]>=.90)
            yield dict(case=p["case"],calendar_year=year,paid_shower_candidates=count("paid_shower_candidate_homes"),
                       paid_dressing_candidates=count("paid_dressing_candidate_homes"),audited_shower_sites=count("shower_original_sites"),
                       audited_dress_sites=count("dressing_original_sites"),audited_shared_sites=count("shared_original_sites"),
                       shower=bool(shower),dressing=bool(dress),both=bool(shower and dress),
                       same_home=bool(shower and dress and count("shared_original_sites")>=5),
                       heated=bool(shower and p["projected_ambient_scope"] and count("heated_original_sites")>=5),
                       whole_outfit=bool(dress and count("whole_original_sites")>=5 and p["accepted_whole_first"]>=.90))


def forecast():
    rows=(("restricted",53.850,16.200,10.473,2.095,3.078,16.694,72.517,13.098,12.620,0,16.200),
          ("central",85.560,44.950,40.195,16.882,17.081,47.914,54.423,4.629,42.481,34.650,44.950),
          ("fast_transfer",96.980,78.720,76.707,55.229,50.381,80.493,22.361,.866,77.428,75.700,78.720))
    labels=("shower","dressing","both","same_home","whole_outfit","heated","ordered_accessible","ordered_conventional",
            "exact_among_paired","dependence_lower","dependence_upper")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(labels,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],
                 market=list(markets(offers)),commercial_cash=sales,commercial_2036=[x for x in sales if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in sales if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 gestures=list(gestures()),first_acceptance=list(reliability()),staff_time_cost=list(staffed_time()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
