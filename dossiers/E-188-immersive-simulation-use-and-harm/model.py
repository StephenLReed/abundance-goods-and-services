"""Replay immersive use, independent outcome evidence and care economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import screening, sizing, study_budget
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
            local=(p["independent_providers"]>=2 and count("minimum_provider")>=100 and min(count("paid_q2"),count("paid_q4"))>=1000
                   and p["worst_original_first"]>=.90 and p["motion_photon_p95"]<=50 and p["sustained_refresh_hz"]>=60
                   and p["mean_presence_gain"]>=.50 and p["lower_presence_gain"]>0)
            harm=(local and p["documented_independent_cohorts"]>=2 and count("distinct_cases")>=100
                  and count("minimum_cases_per_cohort")>=30 and bool(p["actual_followup_qualified"]))
            yield dict(case=p["case"],calendar_year=year,paid_repeat_candidates_q2=count("paid_q2"),
                       paid_repeat_candidates_q4=count("paid_q4"),qualifying_original_documented_case_candidates=count("distinct_cases"),
                       regular_use=local,impairment=harm,
                       excess_incidence=harm and p["independent_comparisons"]>=2 and p["worst_adjusted_excess"]>=.005
                                        and p["minimum_excess_lower95"]>0,
                       gaming_diagnosis=harm and bool(p["gaming_valid"]),
                       verified_care=harm and p["clinician_led_programs"]>=2 and bool(p["care_adequate_samples"])
                                     and p["care_mean_gain"]>=.10 and p["care_lower95"]>0,
                       active_reach=local and bool(p["representative"]) and min(count("paid_q2"),count("paid_q4"))>=.01*p["adult_pop"],
                       six_month=local and min(count("six_month_q2"),count("six_month_q4"))>=1000)


def forecast():
    rows=(("restricted",59.600,17.570,5.622,2.284,2.995,14.812,10.132,35.956,4.311,62.372),
          ("central",90.160,61.258,40.430,18.990,23.994,52.563,35.162,9.348,.485,90.606),
          ("fast_transfer",98.568,90.315,81.284,55.996,65.253,85.732,65.055,1.403,.028,98.596))
    fields=("core","documented_impairment","excess","diagnosis","formal_care","reach","six_month","ordered_flat","ordered_offline",
            "immersion_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,6) for v in values))))


def main():
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(load("cases.csv")))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 screening_sensitivity=list(screening()),cohort_sizing=list(sizing()),independent_study_funding=list(study_budget()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
