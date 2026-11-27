"""Replay qualified home air modes, installations and service costs."""

from csv import DictReader
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import plan_account_sales, simulate, write_rows

TARGET, YEARS, RATE = 2036, 10, .12
RAMP=(.025,.065,.125,.205,.305,.450,.620,.815,1,1.17)
from engineering import air_inventory, hardware_sales, recovery_cost, independent_proof
from acceptance import fixture, qualifying_cohort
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
    home=tuple(fixture(provider,i,i<p[f"humid_{provider}"],i<p[f"dry_{provider}"],i<p[f"retro_{provider}"],9)
               for provider in ("a","b") for i in range(15))
    def for_scope(scope):
        return len(qualifying_cohort(home,scope))
    sep_steam=tuple(fixture(n,i,True,False,False,9,"separate_humid") for n in ("c","d") for i in range(10))
    sep_dry=tuple(fixture(n,i,False,True,False,9,"separate_dry") for n in ("e","f") for i in range(10))
    humid=for_scope("humid")
    standalone=bool(qualifying_cohort(sep_steam,"separate_humid"))
    return dict(case=p["case"],ordinary_humid_pair=bool(humid),counted_humid_homes=humid,
                strict_retrofit=bool(humid and for_scope("retrofit")),
                counted_retrofit_homes=for_scope("retrofit") if humid else 0,
                eligible_retrofit_a=sum(h.qualifies("retrofit") for h in home if h.supplier=="a"),
                eligible_retrofit_b=sum(h.qualifies("retrofit") for h in home if h.supplier=="b"),
                strict_dual=bool(for_scope("dual")),counted_two_air_mode_homes=for_scope("dual"),
                separate_steam=standalone,separate_dry=bool(qualifying_cohort(sep_dry,"separate_dry")),
                ordered_humid=("integrated" if humid else "separate" if standalone else "none"))


def adoption(cases):
    for p in cases:
        for year,scale in enumerate(RAMP,2028):
            yield dict(case=p["case"],calendar_year=year,
                       us_installed_qualified_steam_shower=round(p["steam"]*scale),
                       us_retained_shell_retrofit=round(p["retrofit"]*scale),
                       us_full_shared_shell_dual=round(p["dual"]*scale),
                       us_dedicated_humid=round(p["standalone_steam"]*scale),
                       us_dedicated_dry=round(p["standalone_dry"]*scale))


def forecast():
    rows=(("cautious",96.03965,63.54160,12.23105,5.18397,32.81801,91.03965,65.94215,65.65,63.36,72.52),
          ("central",99.23102,89.61688,35.07089,15.28257,9.77002,97.07755,90.16971,91.32168,89.28,93.624),
          ("wide",99.9,97.24915,61.30443,34.23870,2.67202,98.96170,97.32587,97.92198,96.903,98.4015))
    fields=("supported_offerings","same_enclosure_steam","strict_retrofit","strict_dual","ordered_separate_steam",
            "dedicated_dry","integrated_among_pair","early_e037","complement","early_with_access")
    for name,*values in rows:
        yield dict(case=name,**dict(zip(fields,(round(v/100,7) for v in values))))


def hardware_market(inputs):
    for p in inputs:
        if p["case"]=="central":
            yield dict(offer=p["offer"],us_annual_suitable_installations=p["us_suitable_purchase_flow"],
                       global_annual_suitable_installations=p["us_suitable_purchase_flow"]+p["foreign_suitable_purchase_flow"],
                       annual_us_TAM=p["price"]*p["us_suitable_purchase_flow"],
                       annual_global_TAM=round(p["price"]*(p["us_suitable_purchase_flow"]
                                              +p["foreign_price"]*p["foreign_suitable_purchase_flow"])))


def main():
    cases=load("cases.csv")
    offers=load("offers.csv")
    hardware=load("hardware.csv")
    stock=list(adoption(cases))
    cash=list(commercial(offers))
    builds=list(hardware_sales(hardware))
    reports=dict(qualification_2036=[proof(x) for x in cases],adoption=stock,
                 adoption_2036=[x for x in stock if x["calendar_year"]==TARGET],market=list(markets(offers)),
                 hardware_market=list(hardware_market(hardware)),commercial_cash=cash,commercial_2036=[x for x in cash if x["calendar_year"]==TARGET],
                 commercial_year_10=[x for x in cash if x["operating_year"]==YEARS],hardware_cash=builds,
                 hardware_2036=[x for x in builds if x["calendar_year"]==TARGET],
                 hardware_year_10=[x for x in builds if x["calendar_year"]==2037],approved_forecast=list(forecast()),
                 air_inventory=list(air_inventory()),recovery_cost=list(recovery_cost()),independent_proof=list(independent_proof()))
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
