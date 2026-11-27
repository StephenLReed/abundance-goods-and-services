"""Replay travel phase outcomes, paid service and regulated deployment costs."""

from csv import DictReader
from pathlib import Path
import sys
from math import ceil

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from datetime import date
from acceptance import OriginalTrip, ProviderQuarter, QUARTERS, Trial, paid, replicated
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


def trials(p, version, direction, route):
    for provider in ("a","b"):
        patch=route=="patch"
        current=p["case"]
        alternative=route=="light"
        base=1.25 if alternative else 1.08
        block=p["phase_"+provider] if patch else base
        outcome=p["reported_"+provider] if patch else .56 if alternative else .46
        function=p["daytime_"+provider] if patch else .40 if alternative else .30
        permitted_route=(direction=="east" or p["westbound_pass"] and current=="high")
        people=frozenset(f"{route}-{direction}-{provider}-{i}" for i in range(182))
        yield Trial(provider,people,direction,version,date(2036,11,18),82,True,True,True,patch,True,
                    block,block-.4,True,permitted_route,True,outcome,.50,outcome-.23,
                    function,.32,function-.18,True)


def provider_rows(p, direction, version, route):
    for quarter in QUARTERS:
        month=5 if quarter.endswith("Q2") else 11
        for name in ("a","b"):
            original_count=620
            good=p["paid_pass_"+name] if route=="patch" else 189
            scope=p["authorized"] and (direction=="east" or p["westbound_pass"]) if route=="patch" else True
            rows=tuple(OriginalTrip(f"{name}-{quarter}-adult-{i}",f"{name}-{quarter}-trip-{i}",
                                    i<good or i>=200,True,date(2036,month,4),bool(scope)) for i in range(original_count))
            yield ProviderQuarter(name,quarter,direction,version,True,True,rows[:200],rows)


def qualification(cases):
    for p in cases:
        def branch(direction,route):
            version=f"{route}-v1"
            evidence=tuple(trials(p,version,direction,route))
            observed=tuple(provider_rows(p,direction,version,route))
            phase=replicated(evidence,direction,version,route,False)
            field=replicated(evidence,direction,version,route)
            return phase,field,field and paid(observed,direction,version)
        east=branch("east","patch")
        west=branch("west","patch")
        light=branch("east","light")
        oral=branch("east","oral")
        yield dict(case=p["case"],replicated_phase=east[0],replicated_eastbound=east[1],paid_patch=east[2],
                   both_directions=east[2] and west[2],individualized=east[2] and bool(p["individual_adjustment_verified"]),
                   verified_reach=east[2] and min(p["q2_share_lower"],p["q4_share_lower"])>=.01,
                   alternative_paid_timing_light=light[2],alternative_paid_oral=oral[2],
                   preferred="patch" if east[2] else "timing_light" if light[2] else "oral" if oral[2] else "ordinary")


def adoption(cases):
    ramp=(.012,.028,.061,.115,.21,.35,.52,.72,1,1.22)
    for p in cases:
        access=p["predeparture_channel_access"]
        choose=p["chooses_patch_if_authorized"]
        use=p["verified_use"]
        for year,factor in enumerate(ramp,2028):
            population=p["qualifying_eastbound_trips"]
            deployment=min(population,round(population*access*choose*use*factor))
            authorized=deployment if p["authorized"] and year>=2034 else 0
            yield dict(case=p["case"],calendar_year=year,qualifying_eastbound_episode_frame=population,
                       hypothetical_originals_if_authorized=deployment,qualified_deployed_patch_episodes=authorized,
                       conditional_penetration=deployment/population,fraction_with_verified_patch=authorized/population,
                       eligible_trip_flow_needed_at_high=ceil(p["qualified_target_high"]/(access*choose*use)),
                       carton_equivalents_if_8_pct_warranty_6_pct_spares=ceil(authorized*1.14),
                       optional_opt_in_setup_labor_hours=round(authorized*.20*12/60))


def trial_cost():
    for effect,loss,sites in ((.35,.22,9),(.5,.16,6),(.62,.12,5)):
        design=max(70,ceil(2*(1.95996+1.28155)**2/effect**2))
        recruitment=ceil(design/(1-loss))
        independent=4*recruitment
        operations=independent*(2900+720+350)+sites*85000*2
        yield dict(single_endpoint_effect_sd=effect,proposed_site_design_count=sites,evaluable_per_arm_floor=design,
                   planned_per_arm_with_loss=recruitment,total_original_two_trials=independent,clinical_field_budget=operations,
                   planning_and_preflight_lab_budget=4800000,manufacturing_qc_and_process_budget=6700000,
                   independent_review_and_submission_budget=4200000,total_eastbound_validation_budget=operations+15700000,
                   separate_westbound_budget_if_same_scope=operations+6300000)


def official():
    rows=(("low",.162,.040,.013,.002,.0026,.0017),
          ("central",.388,.190,.097,.036,.051,.036),
          ("high",.783,.601,.500,.352,.410,.370))
    for case,phase,east,deploy,both,control,reach in rows:
        yield dict(case=case,predeparture_phase=phase,clinical_eastbound=east,paid=deploy,
                   both_directions=both,individualized=control,one_percent=reach,
                   ordered_timing_light=.722 if case=="central" else "",
                   ordered_oral=.126 if case=="central" else "")


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    reports=dict(qualification=list(qualification(cases)),adoption=list(adoption(cases)),trial_cost=list(trial_cost()),
                 approved_forecast=list(official()),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
