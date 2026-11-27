"""Replay buyer finances and separate multi-provider service evidence."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import delay_grid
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


def coverage(inputs):
    for case in inputs:
        for year in range(2028,2038):
            seats=round(case["target_us_paid_households"]*RAMP[year-2028])
            for quarter,season in ((2,.92),(4,1)):
                paid=round(seats*season)
                rp=case[f"paid_repeat_rate_q{quarter}"]
                device=round(paid*case["device_first_partner_fraction"]*rp)
                hosted=round(paid*case["hosted_partner_fraction"]*rp)
                shared=round(min(device,hosted)*case["editor_overlap_with_partner_households"])
                distinct=device+hosted-shared
                rate=case["ordinary_all_context_rate"]
                lows=case["lowest_context_rate"]
                served=bool(min(device,hosted)>=100 and distinct>=1000 and min(rate,lows)>=.90)
                denominator=case["distinct_forecast_2036_us_households"]
                reach=distinct*.96/denominator
                ready=case["ready_by_return_trip_rate"]
                yield dict(case=case["case"],year=year,quarter=quarter,sector_unique_active_paid_households=paid,
                           modeled_device_partner_qualifying_repeat=device,modeled_hosted_partner_qualifying_repeat=hosted,
                           deduplicated_repeat_planning_households=distinct,denominator_2036_only=denominator,
                           duplicate_households_removed=shared,representative_reach_lower_planning_sensitivity=round(reach,7),
                           lowest_context_pass_rate=lows,ready_by_return_trip_rate=ready,
                           lifecycle_challenge_capacity_per_provider=case["independent_lifecycle_capacity_per_provider_quarter"],
                           repeat_numeric_target=served,ready_numeric_target=served and ready>=.90,
                           reach_numeric_target=served and reach>=.01)


def forecast():
    inputs=(("restricted",.79030,.33875,.11558,.05208,.03209,.01536,.03121,.77829,.10295,0,.03209),
            ("central",.9684,.78739,.53882,.40121,.33117,.25007,.27480,.43351,.02712,.20088,.33117),
            ("fast_transfer",.99732,.97178,.90101,.84002,.81873,.76496,.72982,.09701,.00196,.75774,.81873))
    for case,montage,story,persona,life,ready,both,reach,template,human,lo,hi in inputs:
        yield dict(case=case,automatic_montage=montage,story=story,paid_repeat_persona=persona,lifecycle=life,by_return=ready,
                   both=both,reach_1pct=reach,ordered_template=template,ordered_human=human,joint_dependency_lower=lo,joint_dependency_upper=hi)


def main():
    offers=load("offers.csv")
    business=list(commercial(offers))
    adoption=list(coverage(load("horizon.csv")))
    outputs=dict(annual_cash=business,commercial_2036=[r for r in business if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in business if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 adoption=adoption,adoption_2036=[r for r in adoption if r["year"]==TARGET],
                 transfer_grid=list(delay_grid()),approved_forecast=list(forecast()))
    for filename,rows in outputs.items():
        write_rows(HERE/"projections"/(filename+".csv"),rows)


if __name__=="__main__":
    main()
