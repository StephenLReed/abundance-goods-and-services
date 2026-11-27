"""Replay social garments, regime tests and supplier operations."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import capture, visibility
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
            q2,q4=[round(p["deliberate_q"+q]*scale) for q in ("2","4")]
            opt=[round(p["authorized_q"+q]*scale) for q in ("2","4")]
            visible=(min(q2,q4)>=1000 and p["providers"]>=2 and round(scale*p["min_wear_provider"])>=100
                     and p["contexts"]>=2 and round(scale*p["venues"])>=5
                     and p["min_stratum_visibility"]>=.75 and min(p["overall_no_gaze"],p["min_after_care"])>=.90)
            both=(visible and min(opt)>=200 and round(scale*p["min_opt_per_provider"])>=40
                  and all(5*x>=y for x,y in zip(opt,(q2,q4))) and p["authorized_positive"]>=.90
                  and p["authorized_nontrigger"]>=.98 and p["unauthorized_violations"]==0 and p["local_stop_seconds"]<=2)
            yield dict(case=p["case"],calendar_year=year,active_deliberate_q2=q2,active_deliberate_q4=q4,
                       active_opt_in_q2=opt[0],active_opt_in_q4=opt[1],deliberate=visible,both_modes=both,
                       shared=both and p["minimum_meaning_accuracy"]>=.75 and p["meaning_gain"]>=.10 and p["lower_gain95"]>0,
                       reach=both and bool(p["representative"]) and min(q2,q4,*opt)>=.01*p["adult_denominator"])


def forecast():
    rows=(("restricted",35.200,6.204,.620,.372,80.665,12.869,7.142),
          ("central",66.800,33.335,11.001,6.334,61.332,5.253,35.213),
          ("fast_transfer",91.570,72.242,44.790,33.231,26.925,.824,72.849))
    fields=("deliberate","both","shared","reach","ordered_removable","ordered_ordinary","exact_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 notice_and_energy=list(visibility()),out_of_scope_sensitivity=list(capture()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
