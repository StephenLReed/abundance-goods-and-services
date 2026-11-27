"""Replay independent emergency resource programs and funding."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import staffing, eligible_calls, oversight_funding, repeat_evidence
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
    private=(fixture(1,p["private_first"],p["residential_first"],bool(p["joint"]),bool(p["strict"]),1),
             fixture(2,p["private_second"],p["residential_second"],bool(p["joint"]),bool(p["strict"]),p["missing"]))
    dedicated=tuple(fixture(i,p["dedicated_count"],0,False,False,1,"dedicated") for i in (3,4))
    owner=tuple(fixture(i,p["owner_count"],0,False,False,1,"owner") for i in (5,6))
    programs=private+dedicated+owner
    exact=bool(pairs(programs))
    dedicated_match=bool(pairs(programs,"dedicated"))
    owner_match=bool(pairs(programs,"owner"))
    return dict(case=p["case"],private_core=exact,residential=bool(pairs(programs,rung="residential")),
                multiple=bool(pairs(programs,rung="multiple")),external_strict_case=bool(pairs(programs,rung="strict")),
                dedicated=dedicated_match,dedicated_ground=bool(pairs(programs,"dedicated",ground_only=True)),
                owner=owner_match,ordered=next((label for ok,label in (
                    (exact,"private"),(dedicated_match,"dedicated"),(owner_match,"owner")) if ok),"none"),
                worst_private_qualifying_incidents=min(p["private_first"],p["private_second"]),
                weakest_private_first30_complete=30-max(p["missing"],1))


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            enrolled=round(scale*p["private_jurisdictions"])
            yield dict(case=p["case"],calendar_year=year,us_private_opt_in_jurisdictions=enrolled,
                       us_accepted_private_contributions=enrolled*round(p["private_outputs_per_program"]*scale**.4),
                       us_dedicated_jurisdictions=round(scale*p["dedicated_jurisdictions"]),
                       us_owner_retained_assistance_jurisdictions=round(scale*p["owner_jurisdictions"]))


def forecast():
    rows=(("constrained",80.168,2.250,1.498,1.558,.374,.101,.005,71.535,25.037,4.952,2.131),
          ("central",92.415,11.881,7.836,8.524,3.921,1.608,.153,78.858,37.063,3.926,9.755),
          ("fast",97.269,37.889,29.053,32.058,21.479,12.887,2.835,63.255,43.013,1.702,33.634))
    fields=("suitable_markets","early_broad_ai","no_early_broad_ai","private_core","residential","multiple",
            "external_strict","ordered_dedicated","ground_dedicated","ordered_owner","private_among_pair")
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
                 approved_forecast=list(forecast()),queue=list(staffing()),contribution_coverage=list(eligible_calls()),
                 oversight_funding=list(oversight_funding()),repeat_evidence=list(repeat_evidence()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
