"""Replay acute home outcomes, course capacity and staffed alternatives."""

from csv import DictReader
from pathlib import Path
import sys
from math import ceil, prod

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from acceptance import Episode, Provider, QUARTERS, evaluate
SCENARIOS=(("base","base",.16,.94,1.09,1,False),("central","central",.115,1,1,1,False),
           ("depicted_high","high",.095,1,.96,1,False),("slow_sales","central",.155,.94,1.10,.68,False),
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


def commercial(offers, stock):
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
            if p["offer"]=="specialist_wearable_course_network":
                limit={x["year"]:x["occupied_service_slots_at_12_months"] for x in stock if x["case"]==path}
                share={"base":.43,"central":.55,"high":.62}[path]
                previous=0
                for i,requested in enumerate(us):
                    year=p["opening"]+i
                    retained=round(previous*(1-churn))
                    room=max(0,round(limit[year]*share)-retained)
                    us[i]=min(requested,room)
                    ex[i]=min(ex[i],round(us[i]*p["export_new_fraction_of_us"]))
                    previous=retained+us[i]
            for row in simulate(term,offer,case,us,ex):
                yield dict(offer=p["offer"],case=label,**row)


def markets(offers):
    for p in offers:
        us,ex,price=p["us_buyers"],p["export_buyers"],p["annual_us_fee"]
        yield dict(offer=p["offer"],assumed_us_buyers=us,assumed_global_buyers=us+ex,annual_us_TAM=us*price,
                   annual_global_TAM=round((us+ex*p["export_price_fraction"])*price))


def program(p, letter, actor):
    count=p["events_"+letter]
    wins=p[("wins_" if actor=="machine" else "staffed_wins_")+letter]
    missing=p["missing_"+letter]
    episodes=[]
    for i in range(count+missing):
        hit=i<wins
        uncertain=i>=count
        refusal=i==wins
        episodes.append(Episode(f"{letter}-{i}",not uncertain,uncertain,True,hit,actor if hit else "none",
                                hit,True,True,refusal,hit,hit,hit,i%3==0,hit,not uncertain))
    divisions=("New England","South Atlantic") if letter=="a" else ("East North Central","Pacific")
    return Provider(letter,"clinically scoped ventricular rescue",tuple(episodes),QUARTERS,True,True,True,True,
                    bool(p["open_referral"]),divisions)


def proof(cases):
    for p in cases:
        for mode in ("machine","clinician"):
            results=evaluate(tuple(program(p,letter,mode) for letter in ("a","b")),mode)
            for row in results:
                yield dict(case=p["case"],track=mode,**row)


def adoption(cases):
    ramp=(.025,.061,.135,.235,.35,.49,.64,.82,1,1.16)
    for p in cases:
        reachable=p["eligible_annual_course_us"]*p["access"]*p["accepts_given_access"]
        for year,weight in enumerate(ramp,2028):
            people=min(p["eligible_annual_course_us"],round(reachable*weight))
            months=round(people*p["months_paid_per_course"])
            yield dict(case=p["case"],year=year,eligible_course_us=p["eligible_annual_course_us"],
                       adopted_patient_courses=people,patient_months=months,occupied_service_slots_at_12_months=round(months/12),
                       qualifying_risk_course_access_needed_at_high=p["high_target"]/
                       (p["eligible_annual_course_us"]*p["accepts_given_access"]),
                       eligible_events_at_five_per_1000_months=round(months*.005),
                       expected_sustained_at_model_performance=round(months*.005*prod(p[k] for k in
                           ("effective_availability","recognition","stable_given_recognition"))))


def operational_sensitivity(cases):
    for p in cases:
        for level in (.85,p["effective_availability"],.97):
            rate=level*p["recognition"]*p["stable_given_recognition"]
            yield dict(case=p["case"],availability=level,recognized_given_availability=p["recognition"],
                       stable_given_recognized=p["stable_given_recognition"],all_eligible_stable=rate,
                       passes_point_threshold=rate>=.8,required_availability=.8/(p["recognition"]*p["stable_given_recognition"]))


def exposure():
    for encounter_rate in (.002,.005,.010):
        for safe_target in (30,50):
            months=ceil(safe_target/encounter_rate)
            yield dict(distinct_first_event_target=safe_target,occurrence_per_patient_month=encounter_rate,
                       months_at_expected_event_target=months,patient_courses_at_2_7_months=ceil(months/2.7))


def official():
    rows=(("low",.6735,.3589,.2270,.0894,.0486,.0079,.0040,.4811,.0020),
          ("central",.8764,.6553,.5036,.3104,.2274,.0705,.0369,.6429,.0097),
          ("high",.9649,.8345,.7286,.5630,.4753,.2337,.1373,.6429,.0354))
    for case,validated,comparative,consent,two_provider,main,two_ind,broad,staff,patch in rows:
        yield dict(case=case,validated_intervention=validated,comparative_evidence=comparative,control=consent,
                   two_provider=two_provider,verified_main=main,two_indications=two_ind,
                   general_referrals=broad,ordered_staffed=staff,joint_e092=patch)


def resource(cases, stock):
    for p in cases:
        members=next(v for v in stock if v["case"]==p["case"] and v["year"]==TARGET)
        monthly=members["patient_months"]
        cohort=members["adopted_patient_courses"]
        for signals in (.15,.45,1):
            labor=monthly*signals*.25
            yield dict(case=p["case"],residents=cohort,paid_patient_months=monthly,monitored_alerts_per_month=signals,
                       staffed_alert_review_hours=round(labor),staff_fte_at_1680_hours=ceil(labor/1680),
                       onsite_setup_hours_for_45_minute_course_start=round(.75*cohort),
                       replacement_units_staged_at_8_pct_of_slots=round(.08*members["occupied_service_slots_at_12_months"]))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    stock=list(adoption(cases))
    cash=list(commercial(offers,stock))
    reports=dict(qualification_2036=list(proof(cases)),adoption=stock,
                 operational_sensitivity=list(operational_sensitivity(cases)),trial_exposure=list(exposure()),
                 staffing=list(resource(cases,stock)),approved_forecast=list(official()),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
