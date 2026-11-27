"""Replay quarter-specific household administration and commercial cash."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import reliability, assurance, support_time, independent_funding
from acceptance import fixture, sustained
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


def case_quarters(p,kind="coordinator"):
    quarters=[]
    for quarter in (2,4):
        if kind=="coordinator":
            n=lambda x:p[f"{x}_{quarter}"]
            q=fixture(quarter,n("routine"),n("consequential"),n("joint"),n("standing"),
                      audit_other=n("audit"),advocacy=bool(n("advocacy")),population=p["occupied_2036"])
        else:
            scale=p[f"{kind}_sites"]
            q=fixture(quarter,scale,scale,scale,0,population=p["occupied_2036"])
        quarters.append(q)
    return quarters


def score(cases):
    for p in cases:
        exact=case_quarters(p)
        accepted=sustained(exact)
        directed=bool(accepted["routine"] and accepted["consequential"])
        professional=sustained(case_quarters(p,"professional"))["joint"]
        portal=sustained(case_quarters(p,"portal"))["joint"]
        for quarter in exact:
            numbers=quarter.measures()
            yield dict(case=p["case"],quarter=quarter.number,
                       **{key:numbers[key][1] for key in ("routine","consequential","joint","standing")},
                       same_calendar_qualified_families=directed,joint_sustained=accepted["joint"],
                       one_percent_sustained=accepted["one_percent"],standing_sustained=accepted["standing"],
                       recognized_advocacy_sustained=accepted["advocacy"],
                       professional_matched=professional,portal_matched=portal,
                       ordered=("coordinator" if directed else "professional" if professional else "portal" if portal else "none"))


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,
                       paid_routine_quarter_candidates=round(p["routine_4"]*scale),
                       paid_consequential_quarter_candidates=round(p["consequential_4"]*scale),
                       joint_candidate_identities=round(p["joint_4"]*scale),
                       standing_routine_candidates=round(p["standing_4"]*scale),
                       professionally_managed_candidate_households=round(p["professional_sites"]*scale))


def forecast():
    rows=(("restricted",53.760,18.040,11.822,1.773,.355,12.902,.414,73.187,10.493,13.907,1.440,18.040),
          ("central",81.750,46.500,40.927,13.097,5.501,38.422,3.274,54.347,3.828,42.958,36.000,46.500),
          ("fast",95.680,75.160,72.938,40.116,26.878,66.019,11.670,25.980,.985,73.736,70.840,75.160))
    names=("routine","consequential","both","joined","joint_one_percent","standing","recognized_advocacy",
           "ordered_professional","ordered_portal","exact_among_pair","dependence_lower","dependence_upper")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(names,(round(v/100,7) for v in values))))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(cases))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],
                 qualification_2036=list(score(cases)),market=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=list(forecast()),reliability=list(reliability()),assurance=list(assurance()),
                 professional_time=list(support_time()),assurance_funding=list(independent_funding()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
