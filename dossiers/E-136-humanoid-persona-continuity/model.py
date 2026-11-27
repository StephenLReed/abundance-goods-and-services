"""Replay persona continuity deployment, supported commerce and cases."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import assurance, storage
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


def adoption(sectors):
    for p in sectors:
        for year,scale in enumerate(RAMP,2028):
            installed=round(scale*p["us_paid_continuity_enabled_homes_2036"])
            independent=min(p["independent_programmes"],round(scale*p["independent_programmes"]+1)) if installed else 0
            legal=bool(p["zero_serious_cross_user_errors"])
            enough=installed>=16 and independent>=2
            core=(enough and legal and p["weakest_original_five_of_eight_passes"]>=5
                  and p["out_of_50_correct_lowest_passing"]>=43 and p["largest_paired_degradation_in_items"]<=2.5
                  and p["out_of_20_permission_lowest_passing"]>=19)
            # Today's synthetic volumes cannot mature a five-year history before the first enrollment.
            start=2029 if p["case"]=="depicted_high_thaddeus" else 2032
            age=min(max(0,year-start),p["history_years_best_qualified"])
            generations=core and round(scale*p["verified_three_body_generational_cases"])>=1
            yield dict(case=p["case"],year=year,us_paid_enabled_homes=installed,independent_programme_positions=independent,
                       minimum_passes_per_original_eight=p["weakest_original_five_of_eight_passes"],actual_history_years_planned=age,
                       primary_numeric=core,style_numeric=core and p["all_passing_households_out_of_20_style"]>=16,
                       three_bodies_numeric=generations,
                       five_years_numeric=generations and age>=5 and p["five_years_old_correct_out_of_15"]>=13,
                       cross_supplier_numeric=core and round(scale*p["accepted_cross_supplier_cases"])>=1,
                       ordered_curated_numeric=(enough and not core and legal and p["profile_substitute_five_of_8"]>=5))


def forecast():
    rows=(("constrained",.21450,.07644,.41080,.08748,.04987,.01662,.00299,.00525,.21662),
          ("central",.45816,.26208,.67550,.29541,.22451,.10635,.03403,.04136,.31167),
          ("fast",.74214,.50155,.85080,.58335,.51918,.33251,.17291,.18084,.25140))
    for name,early,otherwise,markets,core,style,three,history,cross,curated in rows:
        yield dict(case=name,core_given_early_ai=early,core_given_without=otherwise,suppliers=markets,core=core,
                   style=style,three_bodies=three,five_years=history,cross_supplier=cross,ordered_curated=curated)


def main():
    offers=load("offers.csv")
    products=list(commercial(offers))
    scopes=list(adoption(load("horizon.csv")))
    outputs=dict(adoption=scopes,adoption_2036=[r for r in scopes if r["year"]==TARGET],
                 sales_cash=products,sales_2036=[r for r in products if r["calendar_year"]==TARGET],
                 sales_year_10=[r for r in products if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 archive_storage=list(storage()),assurance_sensitivity=list(assurance()),approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
