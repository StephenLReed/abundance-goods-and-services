"""Replay original dressing, support evidence and ten-year service economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import labor, assurance, tipping_comparison, funded_validation
from acceptance import FallOpportunity, cohorts, fall_evidence, fixture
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


def qualification(p):
    groups=tuple(fixture(i,p[f"site{i}"],bool(p["active"]),bool(p["integrated"]),bool(p["outfit"])) for i in range(5))
    adaptive=tuple(fixture(i+5,p["adaptive"],mode="adaptive") for i in range(5))
    staffed=tuple(fixture(i+10,p["staffed"],mode="staffed") for i in range(5))
    field=tuple(FallOpportunity(f"field-{i}",True,False,True,i<p["field_detected"],False) for i in range(10))
    controlled=tuple(FallOpportunity(f"controlled-{i}",False,True,True,i<p["controlled_detected"],False)
                     for i in range(90))
    core=bool(cohorts(groups))
    independent_support=bool(cohorts(groups,level="active"))
    comparator=bool(cohorts(adaptive,mode="adaptive"))
    staffed_service=bool(cohorts(staffed,mode="staffed"))
    return dict(case=p["case"],bounded_seated_or_active=core,active_support=independent_support,
                same_machine_supports=bool(cohorts(groups,level="integrated")),
                whole_outfit=bool(cohorts(groups,level="outfit")),
                independently_verified_fall=independent_support and fall_evidence(field+controlled),
                adaptive_matched=comparator,staffed_matched=staffed_service,
                ordered=("machine" if core else "adaptive" if comparator else "staffed" if staffed_service else "none"),
                weakest_original_first20_accepted=min(group.first_outcomes()["accepted"] for group in groups))


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,paid_home_bounded_machine=round(scale*p["bounded"]),
                       paid_home_active_standing=round(scale*p["standing"]),
                       paid_home_integrated=round(scale*p["integrated_users"]),
                       paid_home_whole_outfit=round(scale*p["outfit_users"]),
                       home_matched_adaptive=round(scale*p["adaptive_users"]))


def forecast():
    rows=(("restricted",16.2,8.424,1.34784,.40435,1.26198,.25609,51.28256,34.24942,6.04402,14.109),
          ("central",44.95,32.364,8.73828,3.75746,10.41941,2.70887,50.05064,16.17853,1.40683,39.26972),
          ("fast",78.72,66.912,28.77216,17.83874,38.79322,14.09836,28.12480,4.71504,.24816,70.40641))
    fields=("e170_parent","bounded","active","same_machine","outfit","fall_intervention","ordered_adaptive",
            "ordered_staffed","remaining","machine_share_among_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,7) for v in values))))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    stock=list(adoption(cases))
    reports=dict(qualification_2036=[qualification(x) for x in cases],adoption=stock,
                 adoption_2036=[x for x in stock if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],approved_forecast=list(forecast()),
                 caregiver_time=list(labor()),assurance=list(assurance()),mechanical_comparison=list(tipping_comparison()),
                 independent_proof_cash=list(funded_validation()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
