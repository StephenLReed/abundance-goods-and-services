"""Replay automated oral cleaning cohorts, evidence sensitivities and supplier economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import hardware, operational, study_size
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
            count=lambda key:round(scale*p[key])
            core=(p["offerings"]>=2 and count("site_proof_homes")>=5 and p["original_first_acceptance"]>=.90
                  and p["comparator_immediate_points"]>=20 and p["min_immediate_lower95"]>-10
                  and p["max_eight_week_upper95"]<10 and not p["unresolved_or_unreviewed_harm"])
            one=core and count("one_insertion_homes")>=5 and p["min_one_insertion_first"]>=.90
            yield dict(case=p["case"],calendar_year=year,paid_us_candidate_homes=count("paid_us_automatic_candidate_homes"),
                       count_independent_sites=count("site_proof_homes"),core=core,one_insertion=one,
                       soft=bool(one and count("soft_homes")>=5 and p["min_soft_first"]>=.90 and p["matched_independent_soft_scope"]),
                       prevention=core and count("prevention_scope_homes")>=5 and p["prevention_months"]>=12
                                  and p["prevention_upper95"]<5,
                       diagnosis=bool(core and count("diagnostic_scope_homes")>=5 and p["independent_matched_diagnosis"]))


def forecast():
    rows=(("restricted",24.17672,8.53874,1.57157,8.55412,6.61998,50.87021,20.73795,4.21513,32.21547,27.15730,23.92,35.91),
          ("central",46.03216,23.14837,7.28367,25.81913,20.38644,41.19744,11.52064,1.24976,52.77126,51.86280,44.88,60.06),
          ("rapid",72.25853,50.94886,25.78376,53.65620,45.52853,23.95634,3.60311,.18202,75.10121,78.80620,68.89,84.63))
    keys=("core","one_insertion","soft","prevention","diagnosis","ordered_toothwise","ordered_carer","residual",
          "exact_among_paired","early_E037","late_or_absent_E037","early_and_authorized_access")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(keys,(round(v/100,8) for v in values))))


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=sales,commercial_2036=[x for x in sales if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in sales if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 daily_use_and_contact=list(operational()),study_size=list(study_size()),delivered_hardware=list(hardware()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
