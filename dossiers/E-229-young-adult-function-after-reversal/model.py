"""Replay functional recovery evidence, new service and sustained access budgets."""

from csv import DictReader
from pathlib import Path
import sys
from math import ceil

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from datetime import date
from acceptance import Domain, Original, Trial, Visit, replicated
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


def trial(p,name):
    fields=tuple(Domain(system,-1.4,0,1,-.674,.32) for system in ("aerobic","cognitive","immune_host_function"))
    originals=[]
    high=p["case"]=="high"
    for arm in ("treatment","comparison"):
        for i in range(190):
            local=i<(p["local_hits"] if arm=="treatment" else p["control_hits"])
            joint=i<(p["joint_hits"] if arm=="treatment" else p["control_hits"]-16)
            young=i<(p["quartile_hits"] if arm=="treatment" else p["control_hits"]-29)
            first=-.52 if young else -.93 if local else -1.33
            other=-.52 if young else -.93 if joint else -1.37
            values=(first,other,other)
            visits=(Visit(date(2033,5,1),values,True),Visit(date(2034,5,1),values,True),
                    Visit(date(2036,6,1),values,True))
            originals.append(Original(f"{name}-{arm}-{i}",66,date(2033,1,5),True,arm,i<184,fields,visits))
    return Trial(name,"regimen-s",tuple(originals),True,True,True,True,True,high,True,high,high,False)


def qualification(cases):
    for p in cases:
        tests=tuple(trial(p,n) for n in ("network-a","network-b"))
        core=replicated(tests,"main")
        local=replicated(tests,"localized")
        strict=replicated(tests,"young_quartile")
        handoff=bool(core) and all(t.earlier_e080_delivery_same_regimen for t in core)
        _,_,core_contrast=tests[0].scores("main")
        _,_,strict_contrast=tests[0].scores("young_quartile")
        yield dict(case=p["case"],replicated_three_system=bool(core),independent_three_year_e080=bool(core)
                   and all(t.earlier_e080_same_regimen_three_years for t in core),delivery_and_three_system=handoff,
                   young_quartile_three_years=bool(strict),mechanism_specifically_verified=bool(core)
                   and all(t.substantive_mechanism for t in core),
                   local_recovery_replication=bool(local),ordered_local=bool(local) and not core,
                   main_effect_lower=core_contrast,young_quartile_effect_lower=strict_contrast)


def adoption(cases):
    ramp=(0,0,0,0,0,0,0,0,1,1.23)
    for p in cases:
        gross=p["eligible_multiple_deficits"]*p["authorized_access"]*p["accepts_given_access"]
        for year,weight in enumerate(ramp,2028):
            courses=round(gross*weight) if p["offer_activated"] else 0
            distinct=min(courses,round(courses*p["sustained_initial_success"]))
            queue=round(courses*p["queue_fraction"])
            yield dict(case=p["case"],year=year,initial_indicated_population=p["eligible_multiple_deficits"],
                       medically_authorized_and_completed_courses=courses,modeled_sustained_outcome_subset=distinct,
                       queue_places=queue,premium_places=round((courses-queue)*828/1386),
                       private_covered_places=courses-queue-round((courses-queue)*828/1386),
                       minimum_access_share_to_reach_high=p["high_service_target"]/
                       (p["eligible_multiple_deficits"]*p["accepts_given_access"]))


def research_power():
    for treated,control in ((.60,.30),(.55,.40),(.53,.44)):
        margin=.05
        difference=treated-control-margin
        n=ceil((1.6448536+1.2265281)**2*(treated*(1-treated)+control*(1-control))/difference**2)
        original=ceil(max(n,100)/.83)
        count=4*original
        yield dict(treated_itt_responders=treated,matched_itt_responders=control,
                   evaluable_per_arm=n,retained_per_arm_planning_floor=max(n,100),
                   recruited_per_arm_at_17_pct_loss=original,original_people_two_replications=count,
                   field_budget_12_months=8800000+count*21800,field_budget_3_years=14200000+count*40500)


def costs(stock):
    for p in stock:
        count=p["medically_authorized_and_completed_courses"]
        queue=p["queue_places"]
        yield dict(case=p["case"],year=p["year"],premium_places=p["premium_places"],
                   private_covered_places=p["private_covered_places"],queue=queue,
                   queue_payer_cost_at_128000_per_place=queue*128000,premium_value_at_170000=p["premium_places"]*170000,
                   private_covered_value_at_151000=p["private_covered_places"]*151000,
                   protocol_independent_followup_cost_at_11000=count*11000,robot_delay_added_logistics_at_2700=count*2700)


def official():
    rows=(("low",.00301,.00076,.00014,.00006,.7010,.6580),
          ("central",.00873,.00279,.00083,.00040,.7621,.7335),
          ("high",.03255,.01157,.00517,.00306,.9129,.8223))
    for case,main,e080,delivery,quartile,one,alt in rows:
        yield dict(case=case,three_system=main,e080_same_regimen=e080,qualifying_delivery=delivery,
                   lower_young_quartile=quartile,one_system=one,ordered_rehabilitation=alt)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    stock=list(adoption(cases))
    reports=dict(qualification=list(qualification(cases)),adoption=stock,trial_resource=list(research_power()),
                 delivery_funding=list(costs(stock)),approved_forecast=list(official()),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
