"""Replay paid local two-liquid products, field evidence and equipment finance."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import nuisance, sample_bounds, hardware_sales, field_funding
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
    actual=(fixture("A",p["soap_a"],p["shampoo_a"],p["soap_false_a"],p["shampoo_false_a"],p["homes_a"]),
            fixture("B",p["soap_b"],p["shampoo_b"],p["soap_false_b"],p["shampoo_false_b"],p["homes_b"]))
    hybrid=tuple(fixture(n,195,199,2,0,28,"hybrid") for n in ("C","D"))
    dual=bool(pairs(actual))
    comparison=bool(pairs(hybrid,"hybrid"))
    return dict(case=p["case"],dual_pair=dual,hybrid_pair=comparison,
                ordered=("dual" if dual else "hybrid" if comparison else "none"),
                minimum_original_positive=200,minimum_correct=min(p[k] for k in ("soap_a","soap_b","shampoo_a","shampoo_b")),
                original_negatives_each=600,highest_false_starts=max(p[k] for k in (
                    "soap_false_a","soap_false_b","shampoo_false_a","shampoo_false_b")))


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,us_repeat_dual_active=round(p["dual"]*scale),
                       us_repeat_hybrid_active=round(p["hybrid"]*scale),us_approved_reliably_local=round(p["offline"]*scale))


def forecast():
    rows=(("dual_supplier_event",.1421,.3055,.5676),("hybrid_ordered",.3978,.6389,.7893))
    for name,low,mid,high in rows:
        yield dict(event=name,low=low,central=mid,high=high)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    hardware=load("hardware.csv")
    stock=list(adoption(cases))
    cash=list(commercial(offers))
    hardware_cash=list(hardware_sales(hardware))
    reports=dict(qualification_2036=[proof(x) for x in cases],adoption=stock,
                 adoption_2036=[x for x in stock if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],hardware_cash=hardware_cash,
                 hardware_2036=[x for x in hardware_cash if x["calendar_year"]==TARGET],
                 hardware_year_10=[x for x in hardware_cash if x["calendar_year"]==2037],approved_forecast=list(forecast()),
                 nuisance=list(nuisance()),assurance=list(sample_bounds()),field_funding=list(field_funding()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
