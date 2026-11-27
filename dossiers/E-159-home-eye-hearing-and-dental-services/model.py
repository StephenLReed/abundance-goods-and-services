"""Replay quarterly at-home specialty care and financed deployment economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import clinical_workload, installed_unit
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
    domains=("eye","hearing","dental")
    for p in inputs:
        for year,scale in enumerate(RAMP,2028):
            count=lambda key:round(p[key]*scale)
            minima={d:min(count(d+"_q2"),count(d+"_q4")) for d in domains}
            core={d:bool(p[d+"_scope"] and minima[d]>=10000) for d in domains}
            all_core=all(core.values())
            reach=all_core and all(minima[d]>=.10*p["pop_"+d] for d in domains)
            same=all_core and count("qualifying_annual_shared_homes")>=.01*p["occupied_us_homes"]
            yield dict(case=p["case"],calendar_year=year,eye_candidate_q4=count("eye_q4"),
                       hearing_candidate_q4=count("hearing_q4"),dental_candidate_q4=count("dental_q4"),
                       **core,all_core=all_core,population_reach=reach,same_household_annual=same,
                       shared_home_candidates=count("qualifying_annual_shared_homes"),
                       minimum_fixture_candidates_per_qtr_domain=count("minimum_fitted_domain_quarter"),
                       matching_fixtures=all_core and bool(p["verified_matched_fixtures"]) and count("minimum_fitted_domain_quarter")>=10000,
                       all_treatment=all_core and bool(p["independent_therapy_all_domains"]) and count("minimum_treated_domain_quarter")>=10000)


def forecast():
    rows=(("constrained",57.090,79.980,44.440,23.101,3.234,.647,1.040,1.848,59.212,14.857,28.065,3.65,44.44),
          ("central",80.100,91.800,72.300,54.882,17.013,4.665,7.135,12.623,39.253,5.396,58.302,47.70,72.30),
          ("fast_transfer",94.250,98.550,91.100,85.024,49.314,20.406,28.908,37.411,14.078,.863,85.795,83.90,91.10))
    labels=("eye","hearing","dental","joint","reach","same_households","fixtures","therapies","ordered_clinician","ordered_attended",
            "core_among_core_or_clinician","dependence_lower","dependence_upper")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(labels,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 acquisition_and_referral=list(clinical_workload()),installed_cost=list(installed_unit()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
