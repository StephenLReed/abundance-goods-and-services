"""Replay travel, access, attribution and separate delivery economics."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import reach, burden, panel_cost, survey_precision
from acceptance import fixture, score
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


def qualification(cases):
    for p in cases:
        years=tuple(fixture(y,p[f"goods_{y}"],p[f"services_{y}"],p["decline_se"],p["machine_share"],p["staff_share"],
                            p["home_goods"],p["home_services"],p["social"],p["completion"],p["excess"])
                    for y in (2035,2036))
        result=score(years)
        for y in years:
            records={item.kind:item for item in y.travel}
            yield dict(case=p["case"],calendar_year=y.year,**result,
                       goods_baseline=records["goods"].baseline_per_100_weeks,
                       goods_after=round(records["goods"].current_per_100_weeks,6),
                       goods_reduction_lower95=round(records["goods"].decline().lower(),6),
                       services_baseline=records["services"].baseline_per_100_weeks,
                       services_after=round(records["services"].current_per_100_weeks,6),
                       services_reduction_lower95=round(records["services"].decline().lower(),6),
                       weakest_completion_lower95=round(min(k.completion_vs_baseline.lower() for k in y.access),6),
                       worst_excess_upper95=round(max(k.excess_affected_per_100_weeks.upper() for k in y.access),6),
                       one_sided_machine_share_lower95=round(records["services"].machine_share.lower(),6),
                       one_sided_staff_share_lower95=round(records["services"].staffed_share.lower(),6),
                       social_tour_share=y.elective_social_share)


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,
                       us_repeat_durable_home_machine_households=round(p["machine_homes"]*scale),
                       us_repeat_coordinated_delivery_households=round(p["delivery_homes"]*scale),
                       us_repeat_staffed_remote_home_service_households=round(p["service_homes"]*scale))


def forecast():
    rows=(("restricted",69.25,30.26,19.13,9.07210,.615,19.13,1.10405,1.16966,.01248,6.11063,16.06609),
          ("central",86.12,58.83090,42.79920,31.38946,22.79430,42.79920,7.97852,8.29241,.32472,19.80074,29.51756),
          ("fast",95.8,85.006,72.118,65.52022,61.324,72.118,33.65049,40.50145,5.24666,20.70879,66.16776))
    names=("needs","goods","services","joint","dependence_low","dependence_high","both_half","machine","near_literal",
           "ordered_staffed","machine_share_of_pair")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(names,(round(v/100,7) for v in values))))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    cash=list(commercial(offers))
    paths=list(adoption(cases))
    reports=dict(adoption=paths,adoption_2036=[x for x in paths if x["calendar_year"]==TARGET],
                 qualification_2035_2036=list(qualification(cases)),market=list(markets(offers)),
                 commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],
                 approved_forecast=list(forecast()),reach=list(reach()),burden=list(burden()),
                 survey_cost=list(panel_cost()),survey_precision=list(survey_precision()))
    for file,rows in reports.items():
        write_rows(HERE/"projections"/(file+".csv"),rows)


if __name__=="__main__":
    main()
