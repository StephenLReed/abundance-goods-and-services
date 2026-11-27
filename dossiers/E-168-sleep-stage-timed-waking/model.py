"""Replay sleep-alarm adoption and independently measured morning outcomes."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import patch_cost, stage_transfer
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
            q2,q4,q2_patch,q4_patch,adults=map(lambda v:round(v*scale),(
                p["q2_paid_stage_attempts"],p["q4_paid_stage_attempts"],p["q2_patch_room"],
                p["q4_patch_room"],p["validated_adults"]))
            active=min(q2,q4)>=1000
            stage=(active and adults>=50 and p["min_days_per_arm"]>=10 and bool(p["independently_matched"])
                   and p["target_advantage"]>=.15 and p["lower_crossover_95"]>0
                   and p["late_excess"]<=.01 and p["causal_sleep_loss_min"]<=10)
            benefit=stage and p["vigilance_sd"]>=.20 and p["vigilance_lower95"]>0
            patch=stage and min(q2_patch,q4_patch)>=1000 and bool(p["matched_patch_room_reference_validation"])
            yield dict(case=p["case"],calendar_year=year,paid_stage_seeking_q2=q2,paid_stage_seeking_q4=q4,
                       patch_room_q2=q2_patch,patch_room_q4=q4_patch,reference_participants=adults,
                       conditional_paid_gate=active,conditional_stage=stage,conditional_vigilance=benefit,conditional_patch_room=patch)


def forecast():
    rows=(("restricted",.78,.1794,.04126,.03588,.55607,.31811,.06908),
          ("central",.95,.513,.21546,.18981,.57271,.19064,.27337),
          ("fast_transfer",.99,.8217,.59162,.55876,.35529,.05097,.62479))
    for case,active,stage,benefit,patch,dawn,fixed,paired in rows:
        yield dict(case=case,active=active,verified_stage=stage,vigilance=benefit,patch_room=patch,
                   ordered_dawn=dawn,ordered_fixed=fixed,exact_among_paired=paired)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    outputs=dict(adoption=paths,adoption_2036=[r for r in paths if r["calendar_year"]==TARGET],
                 commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],market=list(markets(offers)),
                 engineering_stage=list(stage_transfer()),patch_cost=list(patch_cost()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
