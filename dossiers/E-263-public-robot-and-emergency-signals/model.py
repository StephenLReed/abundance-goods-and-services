"""Replay public signal evidence, installation and oversight funding."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import assurance, coverage, proof_program
from acceptance import fixture, pairs
from dataclasses import replace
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


def proof(p):
    core=tuple(fixture(i,p[f"robot_{i}"],p[f"area_{i}"],p["robot_render"],p[f"area_render_{i}"],
                       p["receiver_free"],bool(p["exact"]),bool(p["wearable"])) for i in (1,2))
    matched=tuple(replace(fixture(i+2,p["matched_robot"],p["matched_area"],30,29,66,False,False),
                          linked_physical_and_digital=False,independent_presentations=True) for i in (1,2))
    integrated=bool(pairs(core))
    separate=bool(pairs(matched,separate=True))
    return dict(case=p["case"],integrated=integrated,app_free=bool(pairs(core,without_receiver=True)),
                exact_mapping=bool(pairs(core,exact=True)),wearable=bool(pairs(core,wearable=True)),
                separate_presentation=separate,ordered_separate=separate and not integrated,
                weaker_core_first_decisions=min(p[f"robot_{i}"]+p[f"area_{i}"] for i in (1,2)),
                original_decisions_per_site=144,robot_timely_minimum=p["robot_render"],
                area_timely_minimum=min(p["area_render_1"],p["area_render_2"]),original_transitions_per_family=30)


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,us_linked_public_sites=round(scale*p["linked_sites"]),
                       us_separate_presentation_sites=round(scale*p["separate_sites"]),
                       us_original_public_receiver_free_qualified=round(scale*p["app_free_sites"]),
                       us_exact_colors_and_distinct_wearable_sites=round(scale*p["exact_sites"]))


def forecast():
    rows=(("restricted",35.29500,56.38477,21.98688,7.98090,4.17895,.66013,.09036,69.07724,18.14713,4.79472,10.35699,9.94195,7.81200,14.68280),
          ("central",58.42560,77.88179,47.33448,26.62202,17.99394,5.18008,1.63524,61.03547,10.89215,1.45036,30.37051,34.42560,25.08000,44.55000),
          ("rapid",82.54096,91.93285,76.98871,58.85246,49.83721,24.51861,14.09176,36.84388,4.05713,.24653,61.49918,68.81326,53.72800,75.91220))
    fields=("robot","area","both","integrated","app_free","exact","wearable","ordered_separate","digital_partial","residual",
            "integrated_among_pair","e037_by_2030","e037_later_or_absent","e037_early_and_authorized")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,7) for v in values))))


def main():
    case_inputs=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(case_inputs))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],
                 qualification_2036=[proof(x) for x in case_inputs],market=list(markets(offers)),commercial_cash=cash,
                 commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=list(forecast()),assurance=list(assurance()),coverage=list(coverage()),
                 assessment_program_funding=list(proof_program()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
