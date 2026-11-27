"""Replay five home garment and shoe families, delivery economics and reference forecasts."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import delivered, first_order, fit_stack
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
            fit=count("fit_homes")>=2 and p["min_fit"]>=.85
            made_clothes=count("clothing_make_homes")>=2 and p["first_clothing_make"]>=.85
            made_shoes=count("shoe_make_homes")>=2 and p["first_shoe_make"]>=.85
            repair_clothes=count("clothing_repair_homes")>=2 and p["first_clothing_repair"]>=.85
            repair_shoes=count("shoe_repair_homes")>=2 and p["first_shoe_repair"]>=.85
            catalog=fit and made_clothes and repair_clothes and repair_shoes
            all_five=catalog and made_shoes
            clothes_overnight=made_clothes and count("overnight_clothing_homes")>=2 and p["first_overnight_clothing"]>=.85
            shoes_overnight=made_shoes and count("overnight_shoe_homes")>=2 and p["first_overnight_shoe"]>=.85
            yield dict(case=p["case"],calendar_year=year,home_intake=count("us_intake_candidates"),
                       specialist_clients=count("us_local_specialist_clients"),clothing_making_candidate=count("us_home_clothing_make"),
                       shoe_making_candidate=count("us_home_shoe_make"),clothing_repair_candidate=count("us_home_clothing_repair"),
                       shoe_repair_candidate=count("us_home_shoe_repair"),fit=fit,clothing_make=made_clothes,shoe_make=made_shoes,
                       clothing_repair=repair_clothes,shoe_repair=repair_shoes,catalog=catalog,catalog_overnight=catalog and clothes_overnight,
                       all_five=all_five,common_two=all_five and count("all_five_homes")>=2,
                       all_five_and_overnight=all_five and clothes_overnight and shoes_overnight)


def forecast():
    rows=(("constrained",66.620,35.620,13.840,47.740,13.350,15.595,2.035,3.056,.672,.658,.119,.066,76.493,12.338,.853,0,13.35),
          ("central",86.880,67.400,41.640,73.480,36.760,48.587,16.722,21.304,9.800,10.926,3.715,2.622,81.948,4.489,11.764,0,36.760),
          ("fast_transfer",96.300,88.400,72.100,92.400,69.000,80.552,50.801,58.295,41.389,44.578,27.193,22.735,54.314,.842,45.078,33.3,69))
    keys=("fit","clothing_make","shoe_make","clothing_repair","shoe_repair","clothing_bundle","footwear_bundle",
          "catalog","catalog_overnight","all_five","common_two","all_five_and_overnight","ordered_workshop","ordered_kit",
          "exact_in_pair","dependence_lower","dependence_upper")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(keys,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 measurement_uncertainty=list(fit_stack()),first_jobs=list(first_order()),delivered_cost=list(delivered()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
