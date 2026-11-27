"""Replay 2036 live overnight planting and verified garden operations."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import cost, load as load_estimate, route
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
            def paid(scope):
                return min(count(scope+"_q2"),count(scope+"_q4"))>=1000
            core=(p["provider_count"]>=2 and count("min_provider_homes")>=100 and paid("broad")
                  and min(p["first_seasonal"],p["first_gathering"],p["min_health"])>=.90 and p["matched_health_lower95"]>-.05
                  and bool(p["scope_and_safety"]))
            soil=core and paid("in_ground") and p["in_ground_min_original"]>=.90
            auto=(core and paid("auto") and p["auto_min_original"]>=.90 and p["auto_min_nonteleop"]>=.90
                  and p["auto_max_min"]<=15)
            yield dict(case=p["case"],calendar_year=year,paid_broad_q4=count("broad_q4"),paid_in_ground_q4=count("in_ground_q4"),
                       paid_autonomous_q4=count("auto_q4"),paid_exact_both_q4=count("both_q4"),core=core,
                       in_ground=soil,autonomous=auto,both_same_nights=soil and auto and paid("both") and p["both_min_original"]>=.90,
                       woody=soil and paid("woody") and p["woody_min_original"]>=.90 and bool(p["genuine_woody_later_followup"]),
                       reach=core and min(count("rep_households_q2"),count("rep_households_q4"))>=.01*p["occupied_us_homes"])


def forecast():
    rows=(("restricted",53.200,14.616,9.884,3.241,1.071,4.256,40.248,6.355,43.316,56.930),
          ("central",80.460,44.976,36.968,22.135,8.686,19.310,18.368,1.149,43.492,81.415),
          ("fast_transfer",95.925,79.664,76.882,64.507,37.761,59.473,3.994,.081,19.043,96.003))
    keys=("core","in_ground","autonomous","same_nights","woody","reach","ordered_earlier","ordered_fixed",
          "ordered_staffed_overnight","overnight_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(keys,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 root_load=list(load_estimate()),route_and_margin=list(route()),cost_per_verified_night=list(cost()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
