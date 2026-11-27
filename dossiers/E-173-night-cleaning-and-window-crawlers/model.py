"""Replay night cleaning and window services, surface outcomes and supplier economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import cost, labor, route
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
            operating=p["independent_offers"]>=2 and p["quiet_and_scope_verified"] and not p["unresolved_severe_safety"]
            floor=bool(operating and count("site_floor")>=5 and min(p["min_floor_first"],p["min_floor_area"])>=.90)
            pane=bool(operating and count("site_pane")>=5 and min(p["min_pane_first"],p["min_pane_area"])>=.90)
            displacement=floor and pane and min(p["min_floor_reduction"],p["min_pane_reduction"])>=.50
            same=displacement and count("site_shared")>=5
            yield dict(case=p["case"],calendar_year=year,paid_floor_candidate=count("q4_paid_floor_candidate_homes"),
                       paid_pane_candidate=count("q4_paid_pane_candidate_homes"),observed_shared_sites=count("site_shared"),
                       floor=floor,pane=pane,both=floor and pane,displacement=displacement,same_home_displacement=same,
                       no_routine_help=same and count("site_no_routine_help")>=5,
                       autonomous_transfer=pane and count("site_autonomous_transfer")>=5,
                       elevated=bool(operating and count("site_elevated")>=5 and p["elevated_qualified"] and p["elevated_first"]>=.90))


def forecast():
    rows=(("restricted",73.280,38.280,30.011,10.204,2.959,.355,4.976,10.336,68.245,18.534,13.007,19.890,38.280),
          ("central",96.700,72.560,70.661,46.637,22.386,5.373,22.494,36.280,48.027,4.803,49.266,69.260,72.560),
          ("fast_transfer",99.572,95.740,95.375,83.930,62.948,33.362,60.316,74.677,15.427,.604,84.473,95.312,95.740))
    keys=("floor","pane","both","displacement","shared","no_routine_help","transfer","elevated","ordered_mixed",
          "ordered_staffed","exact_among_paired","joint_dependency_lower","joint_dependency_upper")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(keys,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 route_results=list(route()),manual_time=list(labor()),allocated_cost=list(cost()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
