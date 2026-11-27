"""Replay occupied-home repair cohorts and ten-year delivery economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import cohort_scale, screening, reliability, qualification_budget, field_cost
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


def proof(p):
    branches = {}
    for i,trade in enumerate(("plumbing","appliance","electrical")):
        branches[trade] = tuple(fixture(2*i+j, trade, p[f"{trade}_{j}"], guided=not bool(p["autonomous"]),
                                        mains=trade=="electrical" and bool(p["mains"])) for j in (1,2))
    wall = tuple(fixture(10+j,accepted=p[f"concealed_{j}"],full_dimension=p["crawler_mm"])
                 for j in (1,2))
    people = tuple(fixture(12+j,"appliance",accepted=p[f"professional_{j}"],professional=True)
                   for j in (1,2))
    counts = {name: bool(pairs(sites,name)) for name,sites in branches.items()}
    count = sum(counts.values())
    staffed = bool(pairs(people,"appliance","onsite_professional"))
    return dict(case=p["case"], **counts, at_least_one=count>=1, at_least_two=count>=2, all_three=count==3,
                autonomous_any=any(pairs(sites,name,"autonomous") for name,sites in branches.items()),
                mains=bool(pairs(branches["electrical"],"electrical","mains")),
                concealed=bool(pairs(wall,"plumbing","concealed")),
                incumbent=staffed, ordered=("machine" if count else "professional" if staffed else "monitoring"),
                least_appliance_completed=min(p["appliance_1"],p["appliance_2"]),
                least_plumbing_completed=min(p["plumbing_1"],p["plumbing_2"]),
                least_electrical_completed=min(p["electrical_1"],p["electrical_2"]),
                original_faults_per_operator=30)


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            n=round(scale*p["eligible_assets"])
            faults=round(n*p["annual_eligible_rate"])
            machine=round(faults*p["machine_share"])
            professional=round(faults*p["staff_share"])
            yield dict(case=p["case"],calendar_year=year,us_monitored_eligible_assets=n,
                       modeled_independently_eligible_faults=faults,
                       retained_machine_physical_repairs=machine,retained_onsite_professional_repairs=professional,
                       monitored_without_verified_retained_physical_repair=faults-machine-professional)


def approved_forecast():
    rows = (
        ("restricted",21.24908,20.26954,7.68060,39.92191,8.55963,.71768,21.25931,49.00486,10.95178,1.94985,
         1.94575,43.34017,13.39874,3.33919,47.94729,44.44162,39.53262,55.89595),
        ("central",41.33138,41.36653,18.78816,67.30416,28.86605,5.31587,42.32228,78.19973,30.08502,6.21134,
         6.50570,27.51868,4.56078,.61638,70.97885,74.40221,65.90155,83.24984),
        ("rapid",70.42287,71.16429,45.62250,90.96625,67.58254,28.66087,71.16429,98.20015,59.71304,21.09049,
         23.86395,8.14019,.84064,.05293,91.78642,95.22132,88.77717,98.54104),
    )
    fields=("plumbing","appliance","electrical","any","at_least_two","all_three","dependence_low","dependence_high",
            "autonomous","behind_wall","mains","ordered_professional","ordered_monitor","residual",
            "machine_share_of_pair","early_e037","later_or_absent","early_authorized")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,7) for v in values))))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(cases))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],
                 qualification_2036=[proof(x) for x in cases],market=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=list(approved_forecast()),enrollment_sizing=list(cohort_scale()),screening=list(screening()),
                 serial_yield=list(reliability()),qualification_budget=list(qualification_budget()),field_cost=list(field_cost()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
