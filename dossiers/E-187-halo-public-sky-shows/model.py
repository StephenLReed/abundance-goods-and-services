"""Replay public show adoption and separate ground-side economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import observer_geometry, proof_program, recognition, weather
from acceptance import fixture, qualified_pairs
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


def scenarios(cases):
    for p in cases:
        counts=(p["september_fleet"],p["first_show_fleet"],p["second_show_fleet"])
        halo,fleets=fixture("halo",counts,p["orbital_recognition"],p["halo_attendance"],bool(p["astronomy"]))
        other,_=fixture("other_orbital",recognition=p["other_orbital_recognition"])
        aerial,_=fixture("aerial",recognition=p["aerial_recognition"])
        projection,_=fixture("projection",recognition=p["projection_recognition"])
        records=halo+other+aerial+projection
        exact=bool(qualified_pairs(records,fleets,"halo"))
        local=bool(qualified_pairs(records,fleets,"aerial"))
        projected=bool(qualified_pairs(records,fleets,"projection"))
        alternate=bool(qualified_pairs(records,fleets,"other_orbital"))
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],year=year,us_aerial_programs=round(p["aerial_programs"]*scale),
                       us_projection_programs=round(p["projection_programs"]*scale),
                       us_independent_verification_programs=round(p["verification_programs"]*scale),
                       original_orbital_pair=exact if year==TARGET else "",
                       exact_11000=bool(qualified_pairs(records,fleets,"halo",11000)) if year==TARGET else "",
                       eight_planes=bool(qualified_pairs(records,fleets,"halo",planes=True)) if year==TARGET else "",
                       astronomy_and_third_site=bool(qualified_pairs(records,fleets,"halo",wide=True)) if year==TARGET else "",
                       dedicated_orbital_pair=alternate if year==TARGET else "",
                       local_pair=local if year==TARGET else "", projection_pair=projected if year==TARGET else "",
                       ordered_public_function=(next((name for ok,name in
                          ((exact,"halo"),(local,"aerial"),(projected,"projection")) if ok),"none")
                          if year==TARGET else ""))


def forecast():
    rows=(("restricted",8,.738,.059,.026,.014,.005,2.499,2.558,91.946,5.677,.064),
          ("central",20,5.775,1.155,.728,.508,.231,9.390,10.545,95.880,2.610,1.190),
          ("fast_transfer",35,29.184,10.214,8.784,7.559,5.209,26.936,37.150,88.888,.880,10.307))
    fields=("operating_10000","conditional_repeat","full_pair","fleet_11000","eight_planes","astronomy",
            "ordered_dedicated","any_orbital","ordered_aerial","ordered_projection","orbital_within_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(scenarios(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["year"]==TARGET],
                 market=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=list(forecast()),observer_geometry=list(observer_geometry()),
                 recognition=list(recognition()),weather=list(weather()),ground_proof_funding=list(proof_program()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
