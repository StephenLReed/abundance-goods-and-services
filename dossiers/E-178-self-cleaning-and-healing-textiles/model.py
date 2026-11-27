"""Replay qualified textile outcomes, wear cases and supplier economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import lifecycle, outcomes, unit_cost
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
            count=lambda field:round(p[field]*scale)
            def qualifies(name):
                return min(count(name+"_q2"),count(name+"_q4"))>=1000
            providers=p["independent_providers"]>=2 and count("min_provider_users")>=100
            soil=(providers and qualifies("soil") and p["soil_max_residual"]<=.50 and p["soil_grade_delta"]>=1
                  and min(p["soil_min_assigned"],p["soil_min_aged_lot"])>=.90)
            repair=(providers and qualifies("repair") and p["repair_min_retained_peak"]>=.80
                    and min(p["repair_min_assigned"],p["repair_min_aged_lot"])>=.90)
            joint=soil and repair
            yield dict(case=p["case"],calendar_year=year,soil_candidate_q4=count("soil_q4"),repair_candidate_q4=count("repair_q4"),
                       integrated_candidate_q4=count("integrated_q4"),ambient_candidate_q4=count("ambient_q4"),
                       soil=soil,repair=repair,joint=joint,
                       exact_integrated=joint and qualifies("integrated") and bool(p["independent_same_model_evidence"]),
                       ambient=repair and qualifies("ambient") and bool(p["ambient_no_action_evidence"])
                                 and p["ambient_min_retained_peak"]>=.80,
                       one_percent_active=joint and bool(p["independently_representative"]) and min(
                           count(f"{f}_q{q}") for f in ("soil","repair") for q in (2,4))>=.01*p["eligible_adults"])


def forecast():
    rows=(("restricted",22.340,7.750,2.553,0,7.750,.383,.775,.153,84.778,10.261,2.924),
          ("central",49.500,24.100,13.620,0,24.100,4.495,6.025,2.996,79.470,5.874,14.631),
          ("fast_transfer",78.700,54.800,44.078,36.000,54.800,25.124,26.852,23.361,53.685,2.058,45.087))
    keys=("soil","repair","joint","joint_lower","joint_upper","same_model","ambient","reach",
          "ordered_treated","ordered_ordinary","joint_among_paired")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(keys,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 residue_and_appearance=list(outcomes()),retention_and_washing=list(lifecycle()),unit_cost=list(unit_cost()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
