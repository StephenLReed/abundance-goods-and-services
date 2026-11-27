"""Replay vision function, population delivery and treatment service capacity."""

from csv import DictReader
from pathlib import Path
import sys
from math import ceil, prod

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
from dataclasses import replace
from acceptance import ClinicalProgram, Population, Site, evaluate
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


def proof(cases):
    for p in cases:
        all_lens=p["independence_sample"]
        spectacle=min(100000,all_lens+round(100000*p["display_contacts_only_fraction"]))
        group=Population(100000,all_lens,spectacle,p["aid_use_sample"],27000,p["unmet_upper"],True,True,True)
        inclusive_child=replace(group,fully_independent_weight=all_lens-500,spectacle_independent_weight=spectacle,
                                child_and_subgroup_matched=True,lowest_group_independence=(all_lens-9000)/100000)
        clinic=ClinicalProgram(tuple(Site(f"site-{i}",1000,p["site_success_per_1000"]) for i in range(12)),
                               p["clinical_lower"],True,True,True)
        yield dict(case=p["case"],**evaluate(group,inclusive_child,clinic,1000,
                   10*p["preexisting_wearer_match_success"],True))


def adoption(cases):
    ramp=(.03,.075,.155,.255,.375,.51,.665,.835,1,1.12)
    for p in cases:
        adult=p["adults"]
        potential=adult*p["need_or_uses_baseline"]
        conversion=prod(p[k] for k in ("eligibility","function_given_treated","take_up","year_retention"))
        for year,scale in enumerate(ramp,2028):
            converted=round(min(potential,potential*conversion*scale))
            original_without=round(adult-potential)
            later_function_loss=round(adult*p["new_function_loss"]*scale)
            actual=original_without+converted-later_function_loss
            yield dict(case=p["case"],year=year,resident_adults=adult,
                       external_need_or_uses_at_start=round(potential),successful_converted=converted,
                       qualifies_without_external=actual,all_lens_independence=actual/adult,
                       target_gap_in_adults=max(0,round(.90*adult)-actual),
                       annual_or_one_time_fallback_optics_pool=adult-actual)


def minimum_flows(cases):
    for p in cases:
        need=p["adults"]*(p["need_or_uses_baseline"]-.10+p["new_function_loss"])
        for years in (4,6,10):
            for loss in (.00,.03,.07):
                flow=need/sum((1-loss)**year for year in range(years))
                yield dict(case=p["case"],deployment_years=years,ongoing_annual_loss=loss,
                           remaining_scope_conversion_to_90=round(need),required_success_per_year=ceil(flow),
                           annual_service_fte_25_min_including_basic_followup=ceil(flow*25/60/1680),
                           annual_surgical_fte_1_4_eyes_26_min_at_70_pct_utilization=ceil(flow*1.4*26/60/(1680*.7)))


def delivery_budget(stock):
    mix={"base":.15,"central":.26,"high":.71}
    last={}
    for p in stock:
        case=p["case"]
        converted=p["successful_converted"]
        old=last.get(case,0)
        new=max(0,converted-round(.97*old))
        last[case]=converted
        managed=round(converted*mix[case])
        new_managed=round(new*mix[case])
        for service,active,fresh,annual,initial in (
                ("supported_managed",managed,new_managed,167,39),
                ("procedural",converted-managed,new-new_managed,49,1446)):
            yield dict(case=case,year=p["year"],service=service,people_with_durable_outcome=active,
                       modeled_new_and_replacement_success=fresh,ongoing_annual_per_user=annual,
                       one_time_delivery_and_equipment=initial,
                       combined_annual_program_budget=active*annual+fresh*initial)


def official():
    rows=(("low",.00008,.0000015,.00708,.42004,.52996),
          ("central",.00336,.00011,.02429,.69094,.75744),
          ("high",.04317,.00285,.11015,.89345,.75744))
    for case,main,near_universal,spectacle,program,hybrid in rows:
        yield dict(case=case,adult_all_optics=main,age_6_plus=near_universal,
                   spectacle=spectacle,mature_selected_program=program,ordered_hybrid=hybrid)


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    stock=list(adoption(cases))
    reports=dict(qualification=list(proof(cases)),adoption=stock,flow_required=list(minimum_flows(cases)),
                 delivery_resource=list(delivery_budget(stock)),approved_forecast=list(official()),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
