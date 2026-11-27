"""Replay measured cold-outage programs, resources and approved service economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import reserve, unit_cost, program_funding, effective_sample
from acceptance import fixture, pairs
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


def qualification(p):
    programs=tuple(fixture(i,p[f"basic_{i}"],p[f"auto_{i}"],p[f"heat_{i}"],p[f"long_{i}"],
                           p[f"help_{i}"],p[f"ack_{i}"],p["tested_enrolled_per_territory"],p["tested_hubs_per_territory"]) for i in (1,2))
    automatic=bool(pairs(programs))
    simple=bool(pairs(programs,automatic=False))
    return dict(case=p["case"],coincident_cold_24h=automatic,indoor_heat=bool(pairs(programs,heat=True)),
                measured_72h=bool(pairs(programs,extended=True)),direct_and_staffed_24h=simple,
                ordered=("automatic" if automatic else "direct_staffed" if simple else "none"),
                lowest_weighted_main_coverage=round(float(min(t.coverage(True) for t in programs)),6),
                lowest_weighted_heat_coverage=round(float(min(t.coverage(True,heat=True) for t in programs)),6),
                lowest_actual_refuge_before_two_hours=min(p["help_1"],p["help_2"]),
                original_attempts_per_hub=20,active_enrollment_each=p["tested_enrolled_per_territory"],hubs_each=p["tested_hubs_per_territory"])


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,us_homes_basic_local=round(p["basic_homes"]*scale),
                       us_homes_24h_local_automatic=round(p["auto_homes"]*scale),
                       us_homes_24h_room_heat=round(p["heat_homes"]*scale),
                       us_homes_72h_bundle=round(p["long_homes"]*scale),
                       independently_operated_hubs=round(p["hubs"]*scale))


def forecast():
    rows=(("cautious",43.20618,26.86432,11.36596,2.31315,1.73686,58.61482,83.75846,13.32527,11.19720,19.38210),
          ("central",68.95040,52.97254,33.96512,15.20280,12.14594,53.02464,60.95504,41.08397,32.55840,50.32000),
          ("wide",90.48789,81.71213,69.37120,48.87033,43.91854,28.32454,28.99260,76.42106,65.74430,80.37000))
    fields=("two_programs","separate_faults","joint_24h","heat_24h","bundle_72h","ordered_staffed",
            "staffed_among_pair","verified_early","no_early","early_and_access")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,7) for v in values))))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    stock=list(adoption(cases))
    reports=dict(qualification_2036=[qualification(x) for x in cases],adoption=stock,
                 adoption_2036=[x for x in stock if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 reserve=list(reserve()),footprint_cost=list(unit_cost()),weighted_precision=list(effective_sample()),
                 program_cash=list(program_funding()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
