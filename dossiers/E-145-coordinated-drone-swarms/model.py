"""Replay independent aviation service qualification and cash."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import capacity, reliability, light, proof_budget
from acceptance import Carry, Display, YEAR, fixture, qualify_carry, qualify_displays, qualify_programs
from dataclasses import replace
from datetime import date, timedelta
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
    original = 250
    programs = tuple(fixture("delivery", p[key], original, f"operator-{i}", f"market-{i}", f"site-{i}")
                     for i,key in enumerate(("delivery_first","delivery_second")))
    delivery = qualify_programs(programs,"delivery")
    inspections = [fixture("inspection",p[key],40,f"owner-{i}",f"district-{i}",f"program-{i}")
                   for i,key in enumerate(("inspection_first","inspection_second"))]
    inspections = tuple(replace(site,assignments=tuple(
        replace(work,day=site.start+timedelta(days=(i % 3)*30+(i // 3)))
        for i,work in enumerate(site.assignments))) for site in inspections)
    inspection = qualify_programs(inspections,"inspection")
    displays = tuple(Display(f"show-{i}",date(YEAR,5+i,10),p["participants"],p["participants"],True,True,120,p[key],
                             camera_task_precommitted_and_accepted=bool(p["camera"]) and i==0)
                     for i,key in enumerate(("show_first","show_second")))
    display = qualify_displays(displays)
    carries = tuple(Carry(f"carry-{i}",programs[0].start,i<p["oversize"],True,True) for i in range(10))
    return dict(delivery=bool(delivery),display=bool(display),inspection=bool(inspection),
                joint=bool(delivery and display and inspection),
                verified_collective_carry=bool(delivery and qualify_carry(programs[0],carries)),
                verified_camera_light=any(show.camera_task_precommitted_and_accepted for show in display),
                minimum_delivery_original=original,worst_delivery_accepted=min(p["delivery_first"],p["delivery_second"]),
                minimum_display_original=120,worst_display_accepted=min(p["show_first"],p["show_second"]),
                minimum_inspection_original=40,worst_inspection_accepted=min(p["inspection_first"],p["inspection_second"]))


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            sites=round(p["delivery_sites"]*scale)
            yield dict(case=p["case"],calendar_year=year,
                       us_recurring_delivery_sites=sites,
                       us_accepted_delivery_volume=sites*round(p["annual_handoffs_per_site"]*scale**.4),
                       us_public_show_program_years=round(p["display_programs"]*scale),
                       us_multi_aircraft_civil_inspection_program_years=round(p["inspection_programs"]*scale))


def forecast():
    rows=(("constrained",40.824,88.449,13.916,7.512,2.449,9.729,77.690,8.816),
          ("central",75.181,97.007,32.963,27.261,10.525,27.162,66.920,28.945),
          ("fast_transfer",92.169,99.383,62.565,58.693,28.572,51.679,39.655,59.679))
    fields=("delivery","display","inspection","joint","collective_carry","camera_light","ordered_incumbent","joint_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cases=load("cases.csv")
    cash=list(commercial(offers))
    paths=list(adoption(cases))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],
                 qualification_2036=[dict(case=x["case"],**proof(x)) for x in cases],
                 market=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=list(forecast()),hub_capacity=list(capacity()),
                 mission_reliability=list(reliability()),foreground_light=list(light()),demonstration_funding=list(proof_budget()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
