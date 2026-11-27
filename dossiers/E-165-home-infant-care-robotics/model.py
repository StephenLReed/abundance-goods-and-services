"""Replay original monitoring availability, separately qualified milestones and service cash."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.10,.19,.32,.47,.60,.73,.84,.91,1,1.06)
from engineering import monitoring_evidence, zero_events_required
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


def evaluate(p):
    eligible=round(p["us_paid_monitoring_households_q4"]*p["with_4_verified_original_sessions_share"])
    q2=round(eligible*p["q2_activity_factor"])
    safe=bool(p["independent_monitoring_and_required_safety_clear"])
    monitoring=(safe and q2>=10000 and p["two_independent_providers"]>=2 and p["minimum_observation_coverage"]>=.98
                and p["minimum_original_event_sensitivity"]>=.90 and p["largest_false_per_100_event_free"]<=2
                and p["minimum_timely_response_given_detection"]>=.90)
    feeding=safe and p["original_supervised_feeding_homes"]>=5 and p["minimum_supervised_feeding_pass"]>=.95
    changing=safe and p["original_supervised_changing_homes"]>=5 and p["minimum_supervised_changing_pass"]>=.95
    solo=(safe and p["special_no_onsite_scope_recognized"] and p["eligible_no_onsite_homes"]>=5
          and p["eligible_no_onsite_states"]>=2 and p["original_no_onsite_active_pass"]>=.95)
    full=monitoring and feeding and changing and solo and min(p["original_no_onsite_feed_pass"],p["original_no_onsite_change_pass"])>=.95
    return dict(case=p["case"],q2_four_session_household_scope=q2,q4_four_session_household_scope=eligible,
                monitoring_numeric=monitoring,supervised_feeding_numeric=feeding,supervised_changing_numeric=changing,
                both_numeric=feeding and changing,same_home_numeric=feeding and changing and p["original_same_both_homes"]>=5,
                recognized_no_onsite_assumption=bool(solo),full_numeric=full)


def programme(inputs):
    for p in inputs:
        prev_wc=0
        cash=npv=-p["upfront_capital"]
        peak=-cash
        for i,scale in enumerate(RAMP,1):
            y=2027+i
            homes=round(scale*p["original_monitoring_households_enrolled"])
            hours=round(scale*p["scheduled_due_hr"])
            episodes=round(scale*p["independent_supervised_cohort_episodes"])
            regions=round(scale*p["number_distinct_qualified_local_programmes"])
            panels=homes*p["monitoring_panel_cash_per_home"]
            field=round(episodes*p["physical_independent_proof_per_original"]*(.95 if y>=p["robot_qualified_year"] else 1))
            duty=regions*p["local_training_per_programme"]
            infrastructure=round(p["secure_data_and_staffing"]*(.53+.47*scale))
            spend=panels+field+duty+infrastructure
            receipts=round(p["annual_public_cash"]*min(1,.09+.91*scale)+p["annual_provider_and_foundation_cash"]*min(1,scale))
            wc=round(spend*.067)
            free=receipts-spend+prev_wc-wc
            cash+=free
            npv+=free/(1+RATE)**i
            peak=max(peak,-cash)
            prev_wc=wc
            yield dict(case=p["case"],year=y,operating_year=i,enrolled_original_panel_homes=homes,original_assessed_hours=hours,
                       reserved_original_proof_episode_capacity=episodes,independent_panel_cash=panels,independent_episode_audit=field,
                       training_and_local_resp=duty,secure_platform_and_staff=infrastructure,outlay=spend,signed_receipt_sensitivity=receipts,
                       working_cash=wc,net=free,npv=round(npv),peak_funding=peak)


def forecast():
    rows=(("restricted",.70570,.03820,.06905,.00436,.00083,.00523,.00010,.82992,.12919,0,.03820),
          ("central",.90120,.13660,.23140,.03927,.01571,.03380,.00305,.93714,.05204,0,.13660),
          ("fast_transfer",.97830,.41850,.58040,.25551,.16864,.15650,.06824,.91312,.01714,.06370,.41850))
    for name,monitor,feed,change,both,same,solo,full,staff,fixtures,lo,hi in rows:
        yield dict(case=name,monitoring=monitor,supervised_feed=feed,supervised_change=change,
                   both_supervised=both,five_same_homes=same,recognized_no_onsite=solo,complete=full,
                   ordered_staff=staff,ordered_fixtures=fixtures,dependence_lower=lo,dependence_upper=hi)


def main():
    sales=list(commercial(load("offers.csv")))
    funded=list(programme(load("programmes.csv")))
    rare=[dict(ideal_risk_upper=p,minimum_zero_event_exposures=zero_events_required(p)) for p in (.01,.001,.0001)]
    outputs=dict(adoption_2036=[evaluate(x) for x in load("cases.csv")],programme_cash=funded,
                 programme_2036=[r for r in funded if r["year"]==TARGET],
                 programme_year_10=[r for r in funded if r["operating_year"]==YEARS],
                 commercial_cash=sales,commercial_2036=[r for r in sales if r["calendar_year"]==TARGET],
                 commercial_year_10=[r for r in sales if r["operating_year"]==YEARS],
                 markets=list(markets(load("offers.csv"))),routine_alert_sensitivity=list(monitoring_evidence()),
                 rare_event_sample=rare,approved_forecast=list(forecast()))
    for file,rows in outputs.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
