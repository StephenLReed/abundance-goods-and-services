"""Replay monitored fall-service scope and supplier economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import confidence, field_yield, signal, timing, zone_cost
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
            q2,q4,provider=map(lambda v:round(v*scale),(p["q2_paid"],p["q4_paid"],p["min_provider_qtr"]))
            protected=round(scale*p["protected_audited_homes"])
            wearable=round(scale*p["wearable_audited_homes"])
            monitored=q2>=10000 and q4>=10000 and provider>=1000
            preventive=(monitored and p["prevention_matching_providers"]>=2 and p["independent_trial_months"]>=6
                        and p["fall_rate_ratio"]<=.80 and p["fall_rate_upper95"]<1)
            warning=(monitored and round(scale*p["warning_participants_per_provider_qtr"])>=1000
                     and p["warning_sensitivity"]>=.80 and p["nonactionable_per_100h"]<=1)
            scoped=(monitored and protected>=5 and p["min_providers_and_states"]>=2
                    and p["protective_zone_readiness"]>=.90 and round(scale*p["arrest_opps"])>=100
                    and round(scale*p["natural_opps"])>=10 and p["arrest_success"]>=.90 and p["natural_success"]>=.90)
            yield dict(case=p["case"],calendar_year=year,eligible_paid_q2_homes=q2,eligible_paid_q4_homes=q4,
                       minimum_independent_provider_scope=provider,conditional_monitoring=monitored,
                       conditional_effective_prevention=preventive,conditional_imminent_warning=warning,
                       conditional_dual_warning_and_prevention=preventive and warning,
                       protected_area_audited=protected,conditional_physical_interception=scoped,
                       conditional_mobile_interception=scoped and bool(p["mobile_full_original_gate"]),
                       verified_wearable_candidate_homes=wearable,
                       conditional_wearable=monitored and wearable>=5 and bool(p["wearable_supported_and_adherence_verified"]))


def forecast():
    source=(("restricted",.74,.1406,.03552,.02812,.03256,.00651,.407,.75627,.07425,.15677),
            ("central",.92,.4692,.2116,.16891,.1196,.0287,.6808,.49895,.02739,.48463),
            ("fast_transfer",.98,.7546,.5684,.49804,.3626,.18855,.9016,.23804,.00685,.76020))
    for case,monitor,prev,warn,joint,arrest,mobile,wear,conventional,post,paired in source:
        yield dict(case=case,monitoring=monitor,prevention=prev,warning=warn,prevention_plus_warning=joint,
                   protected=arrest,mobile=mobile,wearable=wear,ordered_conventional=conventional,
                   ordered_postimpact=post,exact_share_of_paired_outcomes=paired)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    scopes=list(adoption(load("cases.csv")))
    reports=dict(adoption=scopes,adoption_2036=[x for x in scopes if x["calendar_year"]==TARGET],
                 commercial_cash=sales,commercial_2036=[x for x in sales if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in sales if x["operating_year"]==YEARS],market=list(markets(offers)),
                 timing=list(timing()),warning_yield=list(signal()),field_yield=list(field_yield()),confidence=list(confidence()),
                 installed_cost=list(zone_cost()),approved_forecast=list(forecast()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
