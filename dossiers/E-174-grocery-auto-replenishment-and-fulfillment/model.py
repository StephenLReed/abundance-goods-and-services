"""Replay audited grocery replenishment, route cost and supplier economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import order_yield, route_density, tube_finances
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
            eligible=count("minimum_provider_homes")>=100 and p["independent_providers"]>=2
            broad=(eligible and min(count("broad_q2"),count("broad_q4"))>=1000 and not p["unresolved_material_incident"]
                   and min(p["min_correct_either_class"],p["all_line_receipt"],p["perishable_receipt"])>=.90)
            staple=(eligible and min(count("staple_q2"),count("staple_q4"))>=1000
                    and min(p["staple_correct"],p["staple_received"])>=.90)
            tube=broad and count("tube_sites")>=2 and p["tube_min_accepted"]>=.90
            yield dict(case=p["case"],calendar_year=year,broad_candidate_q2=count("broad_q2"),broad_candidate_q4=count("broad_q4"),
                       staple_candidate_q4=count("staple_q4"),coqualified_storage_candidate_q4=count("storage_q4"),
                       coqualified_tube_homes_q4=count("tube_q4"),broad=broad,staple_or_broad=staple or broad,
                       majority=broad and min(count("majority_q2"),count("majority_q4"))>=1000,
                       storage=broad and min(count("storage_q2"),count("storage_q4"))>=1000
                                     and min(p["storage_first"],p["storage_perishable_first"])>=.90,
                       wheeled=broad and count("wheel_sites")>=2,tube_pilot=tube,
                       tube_scale=tube and min(count("tube_q2"),count("tube_q4"))>=1000)


def forecast():
    rows=(("restricted",17.784,42.449,3.735,1.956,2.312,.925,.106,63.306,17.208,21.931),
          ("central",53.872,79.704,28.013,14.007,16.700,8.620,1.552,41.976,3.985,56.205),
          ("fast_transfer",86.593,97.453,65.811,45.894,54.553,31.173,12.469,12.871,.526,87.060))
    keys=("broad","staple_or_broad","majority","storage","wheeled","tube_pilot","tube_scale",
          "ordered_confirmed","ordered_manual","exact_among_paired")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(keys,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 need_and_basket=list(order_yield()),fixed_route_sensitivity=list(route_density()),tube_finance=list(tube_finances()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
