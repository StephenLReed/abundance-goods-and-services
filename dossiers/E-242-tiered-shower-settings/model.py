"""Replay optional wet-room programs, installed equipment and adoption."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import staffing, assurance, permanent_sales, verification_funding
from acceptance import Permanent, fixture, pairs, permanent_pairs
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
    offerings=(fixture("A",p["adv_a"],p["base_a"],bool(p["real_queue"])),
               fixture("B",p["adv_b"],p["base_b"],False))
    permanent=tuple(Permanent(fixture(name),True,((True,)*10,(True,)*9+(False,))) for name in ("C","D"))
    exact=bool(pairs(offerings))
    local=bool(permanent_pairs(permanent))
    return dict(case=p["case"],qualified_tier_pair=exact,
                qualifying_nonprice_turn=bool(pairs(offerings,with_queue=True)),
                permanent_equivalent=local,ordered=("tier" if exact else "permanent" if local else "none"),
                weakest_provider_status_cell=min(p["adv_a"],p["base_a"],p["adv_b"],p["base_b"]),
                original_requests_each_status=10)


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,
                       us_ordinary_tier_active=round(p["tier_homes"]*scale),
                       us_permanent_local_active=round(p["permanent_homes"]*scale),
                       us_nonprice_participation_homes=round(p["queue_homes"]*scale))


def forecast():
    rows=(("cautious",87,14.79,8.874,1.06488,62.50080,87.56704),
          ("central",95,30.40,20.672,4.54784,67.63848,76.59168),
          ("wide",99,54.45,45.19350,17.17353,51.11617,53.07481))
    fields=("matched_hardware","tier_policy","observed_tier","nonprice_turns","ordered_permanent","permanent_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,7) for v in values))))


def main():
    cases=load("cases.csv")
    pay=load("offers.csv")
    cash=list(commercial(pay))
    stock=list(adoption(cases))
    local=list(permanent_sales(load("hardware.csv")))
    reports=dict(qualification_2036=[proof(x) for x in cases],adoption=stock,
                 adoption_2036=[x for x in stock if x["calendar_year"]==TARGET],market=list(markets(pay)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 permanent_cash=local,approved_forecast=list(forecast()),queue_capacity=list(staffing()),
                 assurance=list(assurance()),verification_funding=list(verification_funding()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
