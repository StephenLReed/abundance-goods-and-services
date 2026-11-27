"""Replay household patch coordination, offers and conditional research funding."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import incidents, literal_funding, reliability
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
            audited=count("min_provider_family_count")>=100 and p["min_independent_providers"]>=2
            meal=audited and p["meal_first"]>=.90 and min(count("meal_q2"),count("meal_q4"))>=1000
            medicine=(audited and not p["material_release_incident"] and p["medicine_all"]>=.99
                      and p["medicine_release"]>=.99 and min(count("medicine_q2"),count("medicine_q4"))>=1000)
            supplement=(audited and not p["material_release_incident"] and p["supplement_all"]>=.95
                        and p["supplement_release"]>=.95 and min(count("supplement_q2"),count("supplement_q4"))>=1000)
            joint=meal and medicine and supplement
            same=joint and min(count("shared_q2"),count("shared_q4"))>=1000
            literal=same and bool(p["independent_e091"]) and min(count("literal_q2"),count("literal_q4"))>=1000
            yield dict(case=p["case"],calendar_year=year,meal_candidate_q4=count("meal_q4"),
                       medicine_candidate_q4=count("medicine_q4"),supplement_candidate_q4=count("supplement_q4"),
                       same_household_candidate_q2=count("shared_q2"),same_household_candidate_q4=count("shared_q4"),
                       meal_gate=meal,medicine_gate=medicine,supplement_gate=supplement,all_families=joint,same_homes=same,
                       breakfast=meal and min(count("breakfast_q2"),count("breakfast_q4"))>=1000,
                       nutrients=meal and min(count("nutrients_q2"),count("nutrients_q4"))>=1000,literal=literal)


def forecast():
    inputs=(("restricted",21.480,50.320,57.320,9.220,1.660,3.652,1.332,.033,65.361,19.826,12.363,0,21.480),
            ("central",55.040,76.120,83.460,40.426,14.553,22.016,8.806,.189,52.425,6.148,43.539,32.560,55.040),
            ("fast_transfer",85.130,93.480,96.290,78.419,50.188,60.442,37.457,.991,20.502,.993,79.275,75.530,85.130))
    labels=("meal","medicine","supplement","all_families","same_homes","breakfast","nutrients","literal",
            "ordered_modular","ordered_ordinary","exact_among_paired","conditional_dependence_lower","conditional_dependence_upper")
    for name,*values in inputs:
        yield dict(case=name,**dict(zip(labels,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    pathways=list(adoption(load("cases.csv")))
    reports=dict(adoption=pathways,adoption_2036=[r for r in pathways if r["calendar_year"]==TARGET],
                 commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],market=list(markets(offers)),
                 conditional_reliability=list(reliability()),incident_sizing=list(incidents()),
                 literal_research_funding=list(literal_funding()),approved_forecast=list(forecast()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
