"""Replay route-level no-carry patterns, survey thresholds and supplier economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import coverage, lower_bound, recovery_cost, sample_precision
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
            sample,deff=p["sample_n"],p["design_effect"]
            shares={q:scale*p[f"compatible_q{q}"]*p[f"committed_choice_q{q}"]*p[f"repeat_eligible_given_choice_q{q}"] for q in (2,4)}
            low={q:lower_bound(shares[q],sample,deff) for q in (2,4)}
            ambient=min(lower_bound(scale*p[f"ambient_q{q}"],sample,deff) for q in (2,4))
            metros=min(lower_bound(scale*p[f"minimum_across_two_metros_q{q}"],sample,deff) for q in (2,4))
            homes=round(scale*p["robot_same_homes"])
            yield dict(case=p["case"],calendar_year=year,assumed_eligible_population=p["eligible_adults_2036"],
                       qualified_share_q2=round(shares[2],6),qualified_share_q4=round(shares[4],6),
                       adults_qualified_q4=round(shares[4]*p["eligible_adults_2036"]),
                       planning_low95_q2=round(low[2],6),planning_low95_q4=round(low[4],6),
                       national=min(low.values())>=.25,majority=min(low.values())>=.50,ambient=ambient>=.25,
                       two_metro=metros>=.25,robot=homes>=5 and p["robot_states"]>=2 and p["minimum_robot_success_days"]>=27)


def forecast():
    rows=(("restricted",14.950,1.046,.718,39.000,19.000,69.741,12.400,17.652),
          ("central",34.050,7.150,3.745,74.000,36.000,60.674,4.696,35.947),
          ("fast_adoption",70.610,29.656,15.534,94.000,66.000,28.508,.829,71.238))
    keys=("national","majority","ambient","two_metro","robot","ordered_phone_first","ordered_mixed","exact_among_paired")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(keys,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 route_support=list(coverage()),estimated_precision=list(sample_precision()),recovery_cost=list(recovery_cost()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
