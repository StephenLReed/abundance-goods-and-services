"""Replay garment qualification, fabrication capacity and supplier economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import duty_runtime, panel_grid, workshop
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
            def quantity(key):
                return min(count(key+"_q2"),count(key+"_q4"))>=1000
            eligible=p["independent_providers"]>=2 and count("provider_min")>=100
            overnight=eligible and quantity("overnight") and p["minimum_first_overnight"]>=.90
            home=overnight and quantity("home_fab") and p["minimum_first_home_fab"]>=.90
            fit=(eligible and quantity("fit") and p["min_fit_acceptance"]>=.90
                 and p["loaded_fit_change"]>=.03 and p["maintenance_cycles"]>=10)
            thermal=(eligible and quantity("thermal") and p["min_thermal_acceptance"]>=.90 and p["comfort_gain"]>=.5
                     and bool(p["directional_test_valid"]) and p["comfort_ci_lower"]>0)
            dual=thermal and quantity("dual") and min(p["dual_min_warm"],p["dual_min_cool"])>=.90
            all_three=overnight and fit and thermal
            integration=all_three and dual and quantity("integrated") and bool(p["same_actual_garment"]) and min(
                p["same_min_warm"],p["same_min_cool"])>=.90
            reach=(all_three and bool(p["representative_scope"])
                   and min(count(f"{f}_q{q}") for f in ("fit","thermal","overnight") for q in (2,4))>=.01*p["adult_population"])
            yield dict(case=p["case"],calendar_year=year,overnight_candidate_q4=count("overnight_q4"),
                       fit_candidate_q4=count("fit_q4"),thermal_candidate_q4=count("thermal_q4"),
                       integrated_candidate_q4=count("integrated_q4"),overnight=overnight,home_fabrication=home,
                       adaptive_fit=fit,thermal=thermal,dual_modes=dual,all_families=all_three,
                       exact_same_garment=integration,representative_reach=reach)


def forecast():
    rows=(("restricted",46.750,26.180,14.275,38.500,9.625,4.318,.864,1.166,74.632,17.471,5.470),
          ("central",79.090,56.154,46.360,74.980,36.740,30.885,13.281,11.427,62.895,5.536,32.934),
          ("fast_transfer",95.530,85.977,81.040,94.810,74.900,74.191,51.192,48.966,24.777,.981,74.965))
    keys=("overnight","home_fabrication","adaptive_fit","thermal","dual_modes","joint","same_garment","reach",
          "ordered_modular","ordered_tailoring","joint_among_paired")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(keys,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 geometry=list(panel_grid()),battery=list(duty_runtime()),workshop_cost=list(workshop()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
