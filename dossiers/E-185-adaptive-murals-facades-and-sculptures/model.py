"""Replay art deployments, facility economics and independent district programs."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import array, districts, energy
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
            count=lambda k:round(p[k]*scale)
            def scope(key,n):
                return min(count(key+"_q2"),count(key+"_q4"))>=n
            independent=p["independent_programs"]>=2 and bool(p["long_running_scope"])
            wall=independent and scope("wall",1000) and count("wall_min_provider")>=100 and min(p["wall_worst_first"],p["wall_controls"])>=.90
            sculpture=independent and scope("sculpture",10) and p["sculpture_worst_jobs"]>=.90
            facade=independent and scope("facade",6) and p["facade_first"]>=.90
            shared=(wall and scope("shared",1000) and p["negotiation_pass"]>=.75 and p["matched_gain"]>=.10
                    and p["lower_gain"]>0 and p["veto_failure"]==0)
            rail=sculpture and scope("rail",10) and p["rail_first"]>=.90
            district=(facade and count("district_programs")>=2 and p["eligible_each_district"]>=30
                      and 10*min(count("smallest_district_eligible_pass_q2"),count("smallest_district_eligible_pass_q4"))>=p["eligible_each_district"])
            three=wall and sculpture and facade
            yield dict(case=p["case"],calendar_year=year,paid_wall_q4=count("wall_q4"),paid_sculpture_q4=count("sculpture_q4"),
                       paid_facade_q4=count("facade_q4"),paid_shared_q4=count("shared_q4"),wall=wall,sculpture=sculpture,
                       facade=facade,all_three=three,private=wall and scope("private",1000),shared=shared,rail=rail,
                       district=district,all_and_shared=three and shared,detailed=three and shared and rail and district)


def forecast():
    rows=(("restricted",50.760,27.760,20.040,5.150,0,20.040,31.196,12.579,3.921,2.441,.513,.012,91.989,87.262,7.436,5.572),
          ("central",83.720,61.360,51.520,31.081,18.720,51.520,67.813,43.935,22.968,16.162,13.055,1.773,94.298,66.162,2.715,31.962),
          ("fast_transfer",96.560,89.850,83.580,74.253,70.980,83.580,92.778,76.369,64.662,58.722,58.177,30.550,68.061,25.232,.510,74.637))
    fields=("wall","sculpture","facade","three","joint_lower","joint_upper","private","shared","rail","district","all_and_shared",
            "detailed","ordered_curated_detailed_rival","ordered_curated","ordered_static","three_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 energy=list(energy()),array_availability=list(array()),district_program=list(districts()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
