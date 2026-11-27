"""Replay original observer adoption, workload scopes and commercial variants."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import chain, time_budget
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
        for year,ramp in enumerate(RAMP,2028):
            for q,season in ((2,p["q2_activity_fraction"]),(4,1)):
                scale=ramp*season
                paid=round(scale*p["annualized_paid_seats_2036_q4"])
                eligible=round(paid*p["seat_with_qualified_two_original_meetings_share"])
                active=round(eligible*p["accepted_active_contribution_share_of_eligible"])
                org_count=round(scale*p["organizations_per_quarter"])
                formal_count=round(scale*p["recognized_commitments_per_quarter"])
                core=(eligible>=1000 and p["independent_providers"]>=2 and org_count>=5 and p["authority_and_privacy_clear"]
                      and p["original_timely_usable_brief_rate"]>=.90 and p["material_fact_precision"]>=.95
                      and p["true_action_recall"]>=.90)
                clarify=core and active>=1000
                matched=core and round(scale*p["matched_org_counts_for_20_pct"])>=5 and p["lowest_matched_coordination_reduction"]>=.20
                yield dict(case=p["case"],year=year,quarter=q,active_paid_seats=paid,eligible_repeat_named_seats=eligible,
                           eligible_named_active_authority_seats=active,organizations=org_count,
                           recognized_commitments_planning=formal_count,first_usable_brief_rate=p["original_timely_usable_brief_rate"],
                           observer_numeric=bool(core),active_numeric=bool(clarify),formal_numeric=bool(clarify and formal_count>=20),
                           total_human_time_numeric=bool(matched),rare_and_short_numeric=bool(matched
                             and p["human_sessions_per_user_per_week_highest_org_median"]<=2
                             and p["human_session_minutes_highest_org_median"]<=20))


def forecast():
    rows=(("restricted",.78,.24898,.05477,.00603,.05477,.01369,.57078,.14960),
          ("central",.96,.6528,.31987,.06078,.30029,.12012,.31942,.02528),
          ("fast_transfer",.995,.90724,.68950,.28959,.63507,.36199,.08998,.00267))
    for name,available,core,active,formal,lower,rare,host,human in rows:
        yield dict(case=name,software_available=available,reliable_absent_user=core,active_input=active,
                   formal_commitment=formal,total_human_work_reduction=lower,rare_short=rare,ordered_host=host,ordered_human=human)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    scopes=list(adoption(load("horizon.csv")))
    outputs=dict(adoption=scopes,adoption_2036=[r for r in scopes if r["year"]==TARGET],
                 sales_cash=sales,sales_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 sales_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 conditional_reliability=list(chain()),human_time_sensitivity=list(time_budget()),
                 approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
