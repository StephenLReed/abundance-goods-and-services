"""Replay paired loaded surfaces, adoption and ten-year manufacturing cash."""

from csv import DictReader
from datetime import date
from math import ceil
from pathlib import Path
import sys

from acceptance import Challenge, Home, NaturalUse, evaluate, national_reach, natural_repeat

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

RAMP=(.018,.047,.096,.169,.261,.382,.545,.744,1,1.15)


def load(name):
    with (HERE/name).open(newline="") as stream:
        return [{k:v if k in {"case","offer"} else float(v) for k,v in row.items()} for row in DictReader(stream)]


def household(p,class_name,route,operator,i):
    count=int(p[class_name+"_pass" if route=="integrated" else "modular_pass"])
    cold=bool(p[class_name+"_cold"]) and route=="integrated"
    recall=bool(p[class_name+"_recall"]) and route=="integrated"
    tests=tuple(Challenge(k,k<=10,k%2==0,True,True,22,11.8 if k<=count else 9.8,
                          10.9,.175,.182,.39,.043,2.6 if cold else 1.2,cold)
                for k in range(1,21))
    return Home(operator+str(i),operator,class_name,route,date(2036,6,4),date(2036,9,1),
                True,True,True,True,True,tests,recall)


def qualification(cases):
    start=date(2036,6,4)
    visits=tuple(NaturalUse(date(2036,6,d),True) for d in (4,5,12,14,22,23))
    for p in cases:
        by_class={}
        for name in ("bed","sofa"):
            integrated=tuple(household(p,name,"integrated",v,i) for v in ("a","b") for i in range(10))
            modular=tuple(household(p,name,"modular",v,i) for v in ("a","b") for i in range(10))
            main=evaluate(integrated,name,"integrated")
            by_class[name]=dict(main=main,cold=evaluate(integrated,name,"integrated","refrigerated"),
                                recall=evaluate(integrated,name,"integrated","recall"),
                                reaches=national_reach(main,p[name+"_national_lower"],True,natural_repeat(start,visits)),
                                modular=evaluate(modular,name,"modular"))
        bed,sofa=(by_class[k] for k in ("bed","sofa"))
        either=bed["main"] or sofa["main"]
        yield dict(case=p["case"],bed=bed["main"],sofa=sofa["main"],both=bed["main"] and sofa["main"],
                   either=either,refrigeration=bed["cold"] or sofa["cold"],private_recall=bed["recall"] or sofa["recall"],
                   national_1pct=bed["reaches"] or sofa["reaches"],
                   modular_alternative=not either and (bed["modular"] or sofa["modular"]))


def adoption(cases):
    for p in cases:
        expected={n:p[n+"_eligible"]*p[n+"_access"]*p[n+"_take_up"]*p[n+"_repeat"] for n in ("bed","sofa")}
        prior={key:0 for key in expected}
        for year,m in enumerate(RAMP,2028):
            stock={n:round(min(p[n+"_eligible"],population*m)) for n,population in expected.items()}
            new={n:stock[n]-round(.95*prior[n]) for n in expected}
            prior=stock
            overlap=round(min(stock.values())*p["dual_household_overlap_of_smaller"])
            total=sum(stock.values())-overlap
            yield dict(case=p["case"],year=year,bed_active=stock["bed"],sofa_active=stock["sofa"],shared_homes=overlap,
                       unique_active=total,occupied_fraction=total/p["occupied_households"],bed_new_or_replacement=new["bed"],
                       sofa_new_or_replacement=new["sofa"],all_gross_placements=sum(new.values()),
                       proportional_access_required_to_hit_high=p["qualified_distinct_high_goal"]/(sum(expected.values())-
                          min(expected.values())*p["dual_household_overlap_of_smaller"]))


def financial(offers,stock):
    scenarios=(("base","base",.82,1.07,False),("central","central",1,1,False),
               ("depicted_high","high",1,.94,False),("central_slow","central",.64,1.08,False),
               ("central_staffed","central",.82,1.03,True))
    for p in offers:
        offer=p["offer"]
        for label,case,demand,cost,staffed in scenarios:
            cash=npv=-p["capex"]
            peak=-cash
            prior_wc=0
            for row in (r for r in stock if r["case"]==case):
                year=row["year"]
                inputs=row["bed_new_or_replacement"] if "bed" in offer else row["sofa_new_or_replacement"] if "sofa" in offer else .29*row["all_gross_placements"]
                units=round(min(p["us_tam"],inputs*p["us_share"]*demand))
                foreign=round(units*p["export_share"]) if year>=p["export_year"] else 0
                revenue=p["net_price"]*(units+p["export_price"]*foreign)
                term=sum(p[k] for k in ("bom","assembly","delivery","support"))*cost
                if staffed and year>=2033:
                    term*=1+p["robot_late_cost"]
                direct=term*(units+foreign)
                fixed=p["fixed_opex"]*1.025**(year-2028)
                capex=p["capex_per_unit"]*(units+foreign)
                wc=.085*revenue
                flow=revenue-direct-fixed-capex-(wc-prior_wc)
                prior_wc=wc
                cash+=flow
                peak=max(peak,-cash)
                npv+=flow/1.12**(year-2027)
                yield dict(offer=offer,case=label,year=year,us_units=units,foreign_units=foreign,
                           revenue=round(revenue),variable=round(direct),fixed=round(fixed),capex=round(capex),
                           operating_cash=round(flow),peak_funding=round(peak),npv=round(npv))


def physics():
    for watts in (70,120):
        for conductance in (.5,1.5,3):
            cross=6*conductance
            energy=watts*.001*8*365
            yield dict(nominal_electrical_w=watts,assumed_cross_conductance_w_per_k=conductance,
                       heat_from_warm_zone_to_cool_at_6k=cross,
                       portion_of_20w_spare_capacity_per_zone=cross/20,kwh_8_hours_daily=energy,
                       cost_at_18_cents_per_kwh=energy*.18,
                       households_at_one_percent_of_145m=1450000,
                       annual_installs_at_95pct_retention_10_years=ceil(1450000/sum(.95**i for i in range(10))))


def market(offers):
    for p in offers:
        yield dict(offer=p["offer"],us_annual_units=p["us_tam"],global_annual_units=p["us_tam"]+p["export_tam"],
                   us_tam=p["net_price"]*p["us_tam"],
                   global_tam=round(p["net_price"]*(p["us_tam"]+p["export_tam"]*p["export_price"])))


def official():
    rows=(("low",.5984,.2206,.1588,.6601,.3042,.1060,.0774,.0092),
          ("central",.8911,.5289,.4965,.9236,.6331,.3659,.2984,.0645),
          ("high",.9791,.8206,.8100,.9897,.8699,.6823,.6330,.2611))
    for case,bed,sofa,both,either,cold,recall,reach,modular in rows:
        yield dict(source_case=case,bed=bed,sofa=sofa,both=both,either=either,refrigeration=cold,
                   recall=recall,one_percent=reach,ordered_modular=modular)


def main():
    cases,offers=load("cases.csv"),load("offers.csv")
    stock=list(adoption(cases))
    cash=list(financial(offers,stock))
    reports=dict(adoption=stock,qualification=list(qualification(cases)),thermal_power=list(physics()),
                 market=list(market(offers)),approved_forecast=list(official()),annual_cash=cash,
                 commercial_2036=[r for r in cash if r["year"]==2036],commercial_year_10=[r for r in cash if r["year"]==2037])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
