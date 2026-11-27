"""Replay protected testing, reference outcomes and assay service cost."""

from csv import DictReader
from pathlib import Path
import sys
from math import ceil

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from datetime import datetime, timedelta
from acceptance import Episode, PromptStudy, REQUIRED_PRIVACY_PROBES, Setting, WearableStudy, initial_score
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


def setting(p, operator, channel):
    date=datetime(2036,5,14,10)
    count=p["episodes_per_operator"]
    positive=p["week_positive"]
    negative_error=p["negative_error"]
    unknown=p["unknown_final"]
    qualified=[]
    for i in range(count):
        q=date+timedelta(days=i%100)
        ref=("positive" if i<positive else "unknown" if i>=count-unknown else "negative")
        index=("positive" if i<p["early_success"] or positive<=i<positive+negative_error else
               "negative" if i<count-3 else "invalid")
        day=(28+i%7 if i<12 else 42+i%7 if i<positive//2 else 49+i%7) if i<positive else None
        estimate=(day+9 if i%37<p["dating_error"] else day+2) if day is not None else None
        delivered=q+timedelta(minutes=78) if index!="invalid" else None
        qualified.append(Episode(f"{operator}-{i}",q,delivered,True,True,index,ref,True,True,day,estimate,day is not None))
    return Setting(operator,("2036-Q2","2036-Q3"),tuple(qualified),REQUIRED_PRIVACY_PROBES,True,
                   excludes_ordinary_readable_operator_access=channel=="local")


def alternative(p, provider):
    improved={**p,"episodes_per_operator":max(p["episodes_per_operator"],630),"week_positive":94,
              "early_success":93,"negative_error":1,"unknown_final":4}
    return setting(improved,provider,"local")


def proof(cases):
    for p in cases:
        core=initial_score(tuple(setting(p,operator,"private") for operator in ("a","b")))
        local=initial_score(tuple(alternative(p,operator) for operator in ("local-a","local-b")))
        prompt=PromptStudy(150,p["prompt_hits"],330,p["prompt_false"],p["prompt_missing"],True,True)
        wear=WearableStudy(2380,p["wearable_valid_days"],340,p["wearable_false"],p["wearable_unknown"],
                           False,True,True,False,False,False)
        yield dict(case=p["case"],**core,local_display=local["core"],
                   active_prompt_then_test=core["core"] and prompt.passes(True),
                   wearable_coverage=wear.paired_and_valid_days/wear.intended_days,
                   wearable_adverse_false_interval_fraction=(wear.false_negative_interval_positive_verdicts+wear.unresolved_negative_intervals)/wear.distinct_negative_intervals,
                   investigative_wear_named_hcg=wear.passes(adverse=True),
                   calf_intact_skin=wear.passes("calf",True),
                   preferred="private" if core["core"] else "local" if local["core"] else "none")


def adoption(cases):
    ramp=(.025,.052,.102,.182,.31,.46,.63,.82,1,1.13)
    for p in cases:
        population=p["original_possible_us"]
        jointly=p["test_channel_access"]*p["protected_choice"]*p["ready_and_same_day"]
        for year,w in enumerate(ramp,2028):
            completed=min(population,round(population*jointly*w))
            yield dict(case=p["case"],year=year,original_possible_us=population,qualified_private_episodes=completed,
                       original_episode_share=completed/population,
                       possible_episodes_needed_for_high=round(p["high_goals"]/jointly),
                       active_case_contact_hours=round(completed*.075*16/60),
                       physical_cartridges_needed_if_15_percent_retests_and_6_percent_buffer=ceil(completed*1.15*1.06))


def passive_risk():
    for prevalence in (.001,.005,.01,.03):
        for specificity in (.98,.99,.995,.999):
            hits=10000*prevalence*.98
            false=10000*(1-prevalence)*(1-specificity)
            yield dict(prevalence=prevalence,sensitivity=.98,specificity=specificity,true_positive_10000=hits,
                       false_positive_10000=false,predictive_value=hits/(hits+false),
                       weekly_any_false_if_independent=1-specificity**7,
                       weekly_any_false_if_perfectly_correlated=1-specificity)


def assay_cost():
    for name,price,parts,fulfillment,review,retention in (
        ("local_one_episode",16,5,1.5,0,.5),("connected_kit_and_delivery",32,7,3.5,3,1.5),
        ("prompt_plus_test",49,9,4,6,3),("investigational_monitor",148,51,9,31,7)):
        variable=parts+fulfillment+review+retention
        yield dict(path=name,modeled_price=price,parts_and_assay=parts,fulfillment=fulfillment,
                   clinical_review=review,privacy_and_evidence=retention,variable_cost=variable,pre_overhead_margin=price-variable)


def official():
    rows=(("low",.9705,.7005,.5127,.2520,.0881,.0125,.0006,.0002,.0901),
          ("central",.9907,.8761,.7917,.5206,.3113,.0635,.0075,.0037,.1932),
          ("high",.9975,.9467,.9061,.7151,.5561,.1624,.0351,.0238,.4304))
    for case,test,private,core,dates,prompt,direct,calf,calf_dated,local in rows:
        yield dict(case=case,machine_read=test,protected=private,ordinary_core=core,week_seven=dates,
                   passive_prompt=prompt,direct_body_worn=direct,calf=calf,calf_dated=calf_dated,ordered_local=local)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    reports=dict(qualification=list(proof(cases)),adoption=list(adoption(cases)),passive_predictive_values=list(passive_risk()),
                 interval_costs=list(assay_cost()),approved_forecast=list(official()),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
