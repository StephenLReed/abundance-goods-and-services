"""Replay home grooming, supervised substitutes and sale economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import hazard_uncertainty, task_yield, ownership_cost, validation_funding
from acceptance import BASE, diffusion, fixture, pairs, same_pair_across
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


def proof(p):
    rows=[]
    for trade in ("style","shorten","finish","full_cut","file_trim"):
        sites=("A","B") if bool(p["same_home"]) or trade=="style" else ("C","D")
        rows.extend(fixture(site,trade,p[f"{trade}_{i}"],preset=bool(p["personal_looks"]))
                    for i,site in enumerate(sites,1))
    achieved={kind:bool(pairs(rows,kind)) for kind in ("style","shorten","finish","full_cut","file_trim")}
    joint=all(achieved[name] for name in BASE)
    guided=tuple(fixture(f"guide-{i}",f,p["guided_count"],mode="guided") for f in sorted(BASE) for i in (1,2))
    staffed=tuple(fixture(f"staff-{i}",f,p["staffed_count"],mode="staffed") for f in sorted(BASE) for i in (1,2))
    guided_all=all(pairs(guided,f,"guided") for f in BASE)
    staffed_all=all(pairs(staffed,f,"staffed") for f in BASE)
    return dict(case=p["case"],**achieved,all_families=joint,all_with_physical_nail=joint and achieved["file_trim"],
                same_homes=same_pair_across(rows,BASE),
                personal_repeat_looks=all(pairs(rows,name,presets=True) for name in BASE),
                diffusion_1pct=diffusion(rows,p["occupied_2036"],p["nail_finishing_households"],True),
                guided_comparator=guided_all,staffed_comparator=staffed_all,
                matched_ordered=next((name for qualifies,name in
                    ((joint,"machine"),(guided_all,"guided"),(staffed_all,"staffed")) if qualifies),"none"),
                weakest_cut_results=min(p["shorten_1"],p["shorten_2"]),original_appointments_each=20)


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,
                       us_home_machine_nail_finish_3days_households=round(scale*p["nail_finishing_households"]),
                       us_home_grooming_households=round(scale*p["styling_households"]),
                       us_home_paid_machine_shortening=round(scale*p["shortening_households"]),
                       us_home_paid_machine_full_haircut=round(scale*p["full_cut_households"]),
                       us_home_machine_filing=round(scale*p["filing_households"]))


def forecast():
    rows=(("constrained",52.010,20.230,4.451,66.790,15.362,9.057,1.177,1.811,2.174,10.686,63.660,23.190,12.455),
          ("central",74.200,42.400,18.656,87.840,34.258,29.977,8.993,12.890,11.991,28.987,57.419,11.596,34.301),
          ("fast",91.600,70.800,47.436,97.050,61.141,63.950,37.091,44.765,40.928,52.407,32.805,3.115,66.095))
    fields=("style","cut","full_cut","finish","file","all","all_plus_file","same_homes","repeat_looks","diffusion",
            "ordered_guided","ordered_staffed","core_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(cases))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],
                 qualification_2036=[proof(x) for x in cases],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=list(forecast()),hazard_uncertainty=list(hazard_uncertainty()),
                 task_yield=list(task_yield()),ownership_cost=list(ownership_cost()),
                 validation_funding=list(validation_funding()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
