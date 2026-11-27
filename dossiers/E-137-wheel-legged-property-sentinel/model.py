"""Replay property inspection service, hardware qualification and cash."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import stability, review_load, duty, fixture_build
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
    sites=tuple(fixture(i,p[f"completed_{i}"],p[f"referred_{i}"],p[f"cleared_{i}"],p[f"steps_{i}"],
                        p[f"crown_{i}"],p[f"arms_{i}"],estate=bool(p["estate"]) and i==1) for i in (1,2))
    reference=tuple(fixture(i,93,27,85,0,0,0) for i in (3,4)) if p["simple_reference"] else sites
    fixed=tuple(fixture(i,94,27,85,0,0,0,mode="fixed") for i in (5,6))
    core=bool(pairs(sites))
    arm=bool(pairs(sites,level="arm"))
    simple=bool(pairs(reference)) and not arm
    fixed_match=bool(pairs(fixed,mode="fixed"))
    return dict(case=p["case"],core_mobile=core,wheel=bool(pairs(sites,level="wheel")),
                crown=bool(pairs(sites,level="crown")),full=arm,estate=bool(pairs(sites,level="arm",estate=True)),
                simpler_ordered=simple,fixed_and_staff=fixed_match,
                ordered_fixed_when_mobile_misses=fixed_match and not core and not simple,
                worst_completed_of_100=min(p["completed_1"],p["completed_2"]),
                worst_referred_of_30=min(p["referred_1"],p["referred_2"]),
                worst_cleared_of_90=min(p["cleared_1"],p["cleared_2"]))


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,us_mobile_inspection_sites=round(scale*p["sites"]),
                       us_wheel_leg_sites=round(scale*p["wheel_sites"]),us_crown_sites=round(scale*p["crown_sites"]),
                       us_full_sites=round(scale*p["full_sites"]),us_exact_private_estates=round(scale*p["estate_sites"]))


def forecast():
    rows=(("constrained",34.958,8.390,3.188,.797,.120,31.769,61.140,2.447),
          ("central",62.905,26.420,14.531,6.539,1.766,54.675,36.353,10.682),
          ("fast",84.672,54.190,41.184,26.770,12.850,57.323,15.175,31.834))
    fields=("core","wheel","crown","full","estate","ordered_simple","ordered_fixed","full_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(cases))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],
                 qualification_2036=[proof(x) for x in cases],market=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=list(forecast()),stability=list(stability()),review_burden=list(review_load()),
                 duty=list(duty()),production_scaling=list(fixture_build()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
