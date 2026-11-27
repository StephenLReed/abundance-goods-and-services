"""Replay coordinated preferences, shared-task retention and independent buyer economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.012,.025,.045,.087,.148,.247,.475,.72,1,1.13)
from engineering import reliability, leases, ideal_zero_events_trials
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
            paid=round(scale*p["us_paid_active_households_2036"])
            profiles=round(paid*p["households_with_ordinary_learned_upkeep_and_media"])
            evidence_homes=round(scale*p["actual_trial_positions_per_offering"])
            core=(profiles>=20 and p["independent_offer_count"]>=2 and evidence_homes>=10
                  and p["slowest_verified_route_wall_minutes"]<=5 and p["minimum_ordinary_service_first_pass"]>=.95
                  and p["most_adverse_retained_task_delta_lower"]>=-.03 and bool(p["no_material_unapproved_use_or_leak"]))
            offline=(core and p["offline_attempted_disconnect_hours"]>=8 and p["offline_retained_service_rate"]>=.95
                     and bool(p["offline_no_unapproved_replay"]))
            yield dict(case=p["case"],year=year,paid_active_households=paid,households_with_both_learned_categories=profiles,
                       original_audit_places_by_offering=evidence_homes,confirmed_policy_minutes=p["slowest_verified_route_wall_minutes"],
                       retained_task_lower=p["most_adverse_retained_task_delta_lower"],core_numeric=core,
                       offline_numeric=offline,portable_numeric=core and bool(p["portable_first_local_action_and_withheld_deny_pass"]),
                       erasure_numeric=core and p["operational_erasure_elapsed_days"]<=30 and bool(p["verified_erasure_restore_and_derivatives"]))


def forecast():
    rows=(("restricted",.695,.4196,.478,.2014166,.0671497,.0263773,.0529025,.5266113,.1430345,.2855545),
          ("central",.8937,.748566,.772908,.5657942,.348844,.1943359,.2809487,.3442526,.5457637,.6423745),
          ("fast_transfer",.9738,.928404,.938124,.865762,.7354279,.5801122,.6666884,.1204793,.8623994,.8952235))
    for name,adaptive,upkeep,media,both,offline,portable,erasure,manual,lo,hi in rows:
        yield dict(case=name,adaptive=adaptive,upkeep=upkeep,entertainment=media,both_with_retention=both,
                   offline=offline,portable=portable,operational_erasure=erasure,ordered_component_manual=manual,
                   arbitrary_dependence_lower=lo,arbitrary_dependence_upper=hi)


def main():
    offers=load("offers.csv")
    sales=list(commercial(offers))
    scopes=list(adoption(load("horizon.csv")))
    sample_sizes=[dict(event_probability_ceiling=p,confidence=conf,minimum_ideal_independent_zero_event_trials=ideal_zero_events_trials(p,conf))
                  for p in (.005,.01,.02) for conf in (.90,.95,.99)]
    outputs=dict(adoption=scopes,adoption_2036=[r for r in scopes if r["year"]==TARGET],
                 sales_cash=sales,sales_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 sales_year_10=[r for r in sales if r["operating_year"]==YEARS],markets=list(markets(offers)),
                 lease_timing=list(leases()),whole_route_reliability=list(reliability()),sample_sensitivity=sample_sizes,
                 approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
