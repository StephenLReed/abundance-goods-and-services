"""Replay activated shower scope, public validation and installed offer cash."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import outlet_load, enrollment, support_cost, assurance_funding
from acceptance import cohort, fixture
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
    actual=tuple(fixture(n,i,19 if i<p["pass_auto_"+n] else 17,context=bool(p["context"]),
                         offline=bool(p["offline"])) for n in ("a","b") for i in range(15))
    matched=tuple(fixture(n,i,19 if i<p["pass_local"] else 17,mode="deliberate")
                  for n in ("c","d") for i in range(15))
    auto=cohort(actual)
    chosen=cohort(matched,"deliberate")
    return dict(case=p["case"],qualifying_homes_in_passing_pair=len(auto),automatic_pair=bool(auto),
                automatic_homes_a=sum(h.qualifies("automatic") for h in actual if h.supplier=="a"),
                automatic_homes_b=sum(h.qualifies("automatic") for h in actual if h.supplier=="b"),
                context_and_departure=bool(cohort(actual,context=True)),
                runs_under_network_loss=bool(cohort(actual,network_loss=True)),
                deliberate_pair=bool(chosen),ordered=("automatic" if auto else "deliberate" if chosen else "none"))


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,
                       us_installed_deliberate_local=round(p["local_homes"]*scale),
                       us_automatic_qualified_ordinary=round(p["auto_homes"]*scale),
                       us_context_and_departure_homes=round(p["context_homes"]*scale),
                       us_automatic_when_network_unavailable=round(p["offline_homes"]*scale))


def forecast():
    rows=(("cautious",93.06899,34.70045,19.86580,5.03677,8.40692,65.19598,76.64544,22.79277,19.61370,30.57600),
          ("central",97.62623,63.48049,45.76760,20.86460,30.72580,49.84706,52.13328,53.17433,44.30400,61.69680),
          ("wide",99.57338,83.84702,75.11814,50.58119,62.30728,23.77453,24.04074,81.56940,71.79920,85.36892))
    fields=("target","start","full","context","offline","ordered_deliberate","deliberate_in_pair",
            "early_e037","late_e037","early_with_access")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,7) for v in values))))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    stock=list(adoption(cases))
    reports=dict(qualification_2036=[proof(x) for x in cases],adoption=stock,
                 adoption_2036=[x for x in stock if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 outlet_load=list(outlet_load()),enrollment_sensitivity=list(enrollment()),
                 installed_cost=list(support_cost()),assurance_funding=list(assurance_funding()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
