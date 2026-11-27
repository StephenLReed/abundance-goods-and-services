"""Replay adaptive scene diffusion, separate variants and associated economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import sensitivity, furniture_power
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


def coverage(conditions):
    for p in conditions:
        for year,scale in enumerate(RAMP,2028):
            paid=round(p["projected_paid_connected_homes_2036"]*scale)
            repeat=round(paid*p["two_resident_share"]*p["repeat_active_share"])
            core=round(repeat*p["qualifying_physical_scene_share"])
            p2=p["lowest_family_first_pass"]
            r=p["restraint_rate"]
            observed_scope=core>=5 and p["independent_offerings_2036"]>=2
            threshold=observed_scope and p2>=.90 and r>=.90
            lower=core*.96/p["us_occupied_households_2036"]
            furniture=round(core*p["verified_physical_furniture_share"])
            transfer=round(core*p["verified_portable_homes_share"])
            beds=round(furniture*p["verified_two_sleeper_share_of_furniture"])
            furniture_floor=threshold and furniture>=5 and p["home_furniture_minimum_day_one_proof_rate"]>=.90
            yield dict(case=p["case"],year=year,paid_connected_homes=paid,estimated_two_resident_active_homes=repeat,
                       eligible_core_planning_units=core,modeled_lower_weight_sensitivity=round(lower,8),
                       lowest_scene_family_rate=p2,verified_restraint_rate=r,core_numeric_target=threshold,
                       reach_numeric_target=threshold and lower>=.01,
                       eligible_transfer_planning_units=transfer,
                       eligible_adaptive_furniture_planning_units=furniture,
                       eligible_two_sleeper_planning_units=beds,furniture_same_home_floor=furniture_floor,
                       transfer_same_home_floor=threshold and transfer>=5 and p["cross_brand_address_first_pass"]>=.90,
                       same_home_two_sleeper_floor=furniture_floor and beds>=5 and p["two_sleeper_independent_first_pass"]>=.90)


def forecast():
    rows=(("restricted",.88,.28538,.03139,.07135,.09132,.01644,.59313,.09111),
          ("central",.97,.61789,.17301,.31512,.29659,.09194,.35154,.02598),
          ("fast_transfer",.995,.89187,.54404,.70458,.68674,.41891,.10489,.00302))
    for name,commercial,core,transfer,reach,adaptive,bed,manual,staffed in rows:
        yield dict(case=name,commercial_cross_domain=commercial,coordinated_core=core,portable_transfer=transfer,
                   reach_1pct=reach,adaptive_furniture=adaptive,two_sleeper_bed=bed,
                   ordered_manual=manual,ordered_staffed=staffed)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    reach=list(coverage(load("horizon.csv")))
    outputs=dict(sales_cash=sales,sales_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 sales_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 adoption=reach,adoption_2036=[r for r in reach if r["year"]==TARGET],
                 physical_scenes=list(sensitivity()),thermal_zones=list(furniture_power()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
