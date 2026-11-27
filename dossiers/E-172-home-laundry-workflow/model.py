"""Project laundry buyer commitments, proof scopes and linked finances."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import ownership, scale, workflow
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
            homes=round(ramp*p["us_paid_exact_workflow_households_2036"])
            partial=round(ramp*p["us_paid_partial_workflow_households_2036"])
            sites=round(ramp*p["offering_sites_verified"])
            applicable=(sites>=5 and p["offerings_independently_operable"]>=2)
            first=p["full_original_weakest_site_rate"]
            active=p["typical_active_minutes"]
            time=p["median_original_elapsed_hours"]
            core=applicable and first>=.90 and active<=10 and time<=8
            yield dict(case=p["case"],year=year,full_workflow_paid_households=homes,partial_paid_households=partial,
                       annual_intended_full_loads=homes*12*p["baseline_loads_per_active_household_month"],
                       independently_sampled_site_positions=sites,weakest_original_site_planning_pass=first,
                       typical_active_minutes=active,median_original_elapsed_hours=time,
                       independent_core_numeric_target=core,wide_mix_numeric_target=core and p["minimum_original_all_item_mixed_rate"]>=.90,
                       stain_numeric_target=core and p["early_stain_original_pass"]>=.90,
                       mending_numeric_target=core and p["minor_mending_original_pass"]>=.90)


def forecast():
    rows=(("restricted",.80710,.36260,.07657,.01608,.01531,.00995,.72951,.16289),
          ("central",.956,.6936,.32813,.14109,.14438,.09188,.6114,.05442),
          ("fast_transfer",.9929,.9344,.72406,.51408,.49960,.36203,.26490,.01060))
    for name,wash,fold,full,mixed,stain,repair,manual,staffed in rows:
        yield dict(case=name,verified_wash_dry=wash,verified_fold=fold,complete=full,
                   wide_mixed=mixed,early_stain=stain,mending=repair,ordered_appliance_manual=manual,
                   ordered_staffed_wash_storage=staffed)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    network=list(adoption(load("horizon.csv")))
    outputs=dict(adoption=network,adoption_2036=[r for r in network if r["year"]==TARGET],
                 sales_cash=sales,sales_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 sales_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 reliability=list(scale()),work_cycle=list(workflow()),ownership=list(ownership()),
                 approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
