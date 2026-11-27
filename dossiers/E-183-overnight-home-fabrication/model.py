"""Replay original overnight solicitation, bulk funding and supplier outcomes."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import clock, network_budget, retry_capacity, tube_capacity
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
            def qualifies(key):
                return min(count(key+"_q2"),count(key+"_q4"))>=1000
            core=(p["providers"]>=2 and count("min_provider_homes")>=100 and qualifies("local")
                  and min(p["first_overall"],p["min_family"],p["min_uncommon"])>=.90 and bool(p["commissioned_niche_and_safety"]))
            bulk=core and qualifies("bulk") and p["bulk_first"]>=.90
            pilot=bulk and count("qualified_pilot_networks")>=2 and p["pilot_first"]>=.90
            yield dict(case=p["case"],calendar_year=year,paid_local_candidates_q4=count("local_q4"),
                       bulk_candidates_q4=count("bulk_q4"),distinct_process_candidates_q4=count("two_path_homes_q4"),
                       full_tube_candidates_q4=count("full_tube_q4"),local=core,external_bulk=bulk,tube_pilot=pilot,
                       full_tube=pilot and qualifies("full_tube") and p["full_tube_first"]>=.90,
                       two_processes=core and p["min_robot_supported_paths"]>=2 and qualifies("two_path_homes") and p["worst_path_first"]>=.90,
                       representative_one_percent=core and min(count("local_q2"),count("local_q4"))>=.01*p["occupied_homes"])


def forecast():
    rows=(("restricted",51.180,42.205,3.899,.495,11.260,5.630,36.288,49.309,13.212,1.346),
          ("central",78.500,74.697,22.745,5.156,38.465,22.765,65.369,27.117,2.287,7.311),
          ("fast_transfer",95.320,94.184,62.294,29.738,74.350,53.379,63.157,6.891,.211,32.013))
    fields=("local","bulk","pilot","full_tube","two_processes","reach","ordered_surface","ordered_stock","ordered_central",
            "exact_among_paired")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 overnight_clock=list(clock()),retries_and_cost=list(retry_capacity()),carrier_capacity=list(tube_capacity()),
                 network_finance=list(network_budget()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
