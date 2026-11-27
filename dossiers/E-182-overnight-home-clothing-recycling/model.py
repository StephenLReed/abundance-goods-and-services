"""Replay original residential textile recovery and competing delivery economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import dry_mass, site_cost, timeline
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
            def at_scale(key):
                return min(count(key+"_q2"),count(key+"_q4"))>=1000
            core=(p["independent_providers"]>=2 and count("min_provider_households")>=100
                  and at_scale("qualified_local") and min(p["prompt_offer_share"],p["prompt_dry_mass_share"])>=.50
                  and p["worst_useful_from_accepted"]>=.70 and p["reconciliation"]>=.90
                  and p["on_time_original"]>=.90 and bool(p["evidence_containment_and_real_use"]))
            mixed=core and at_scale("qualified_mixed") and bool(p["mixed_original_gate"])
            yield dict(case=p["case"],calendar_year=year,paid_offsite=round(scale*p["us_paid_offsite"]),
                       local_offered_q4=count("us_local_offer_q4"),local_candidate_qualified_q4=count("qualified_local_q4"),
                       mixed_candidate_q4=count("qualified_mixed_q4"),new_textile_candidate_q4=count("textile_q4"),
                       core=core,mixed=mixed,textile=mixed and at_scale("textile") and p["independent_eligible_mass_in_new_textile"]>=.70,
                       one_percent=core and bool(p["representative_scope"]) and min(
                           count("qualified_local_q2"),count("qualified_local_q4"))>=.01*p["occupied_us_homes"])


def forecast():
    rows=(("restricted",17.120,3.437,.344,1.027,67.133,14.802,20.320),
          ("central",33.120,13.824,3.594,5.299,60.861,5.839,35.241),
          ("fast_transfer",72.150,53.526,30.510,30.303,27.014,.827,72.758))
    fields=("core","mixed","new_textile","reach","ordered_offsite","ordered_reuse","exact_among_paired")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 dry_material_yield=list(dry_mass()),site_utilization=list(site_cost()),overnight_timing=list(timeline()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
