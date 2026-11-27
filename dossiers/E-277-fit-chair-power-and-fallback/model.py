"""Replay chair support, energy sizing, field duty and ten years of sales."""

from csv import DictReader
from datetime import date
from pathlib import Path
import sys

from acceptance import Cycle, Installation, main_cohort

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows

RAMP=(.013,.034,.07,.127,.216,.345,.505,.715,1,1.205)


def load(name):
    with (HERE/name).open(newline="") as handle:
        return [{k:v if k in {"case","offer"} else float(v) for k,v in row.items()} for row in DictReader(handle)]


def home(p,route,provider,index):
    hits=39 if route=="manual" else p[route+"_"+provider+"_cycles"]
    cycle=tuple(Cycle(i,i<=hits,True,True,i<=hits) for i in range(1,41))
    return Installation(provider+str(index),provider,route,date(2036,3,5),date(2036,9,6),True,True,True,
                        12 if route=="manual" else p["high_heat"],11 if route=="manual" else p["high_cool"],
                        .19,4.4,True,cycle,True,True,route=="floor",route=="floor",route=="dock",
                        True,bool(p["safe_floor"]) or route!="floor",True,4 if index==9 else 5,6,True)


def qualification(cases):
    for p in cases:
        results={r:main_cohort(tuple(home(p,r,a,i) for a in ("a","b") for i in range(10)),r)
                 for r in ("floor","dock","manual")}
        yield dict(case=p["case"],floor=results["floor"],dock=results["dock"],
                   floor_or_dock=results["floor"] or results["dock"],manual=results["manual"],
                   representative_1pct=(results["floor"] or results["dock"]) and p["weighted_national_lower"]>=.01,
                   ordered_manual=not(results["floor"] or results["dock"]) and results["manual"])


def adoption(cases):
    for p in cases:
        nominal=p["eligible_chair_households"]*p["service_access"]*p["chooser_given_access"]*p["verified_active"]
        previous=0
        for year,factor in enumerate(RAMP,2028):
            homes=round(min(p["eligible_chair_households"],factor*nominal))
            new=homes-round(.94*previous)
            previous=homes
            yield dict(case=p["case"],year=year,occupied_us=round(p["occupied_us"]),active_power_homes=homes,
                       dock_stock=round(homes*p["dock_share"]),floor_stock=round(homes*p["floor_share"]),
                       gross_installs_and_swaps=new,annual_floor_installs=round(new*p["floor_share"]),
                       annual_dock_installs=round(new*p["dock_share"]),
                       threshold_household_share=homes/p["occupied_us"],
                       channel_access_needed_at_high=p["high_target"]/(p["eligible_chair_households"]
                                                                     *p["chooser_given_access"]*p["verified_active"]))


def energy():
    conditions=(("quiet_contact_and_fan",1.5,14,2,3.6,2,35,4),
                ("high_thermal_duty",2,25,1,45,3,35,4))
    for name,idle,warm,hours_w,cool,hours_c,move,minutes in conditions:
        need=idle*8+warm*hours_w+cool*hours_c+move*minutes/60
        for retained in (.65,.80,.92):
            for efficiency in (.72,.85,.94):
                minimum=need/(retained*.85*.95)
                yield dict(duty=name,raw_8_hour_wh=need,aged_capacity_fraction=retained,charging_efficiency=efficiency,
                           minimum_wh_nominal=minimum,with_20pct_additional_held_reserve_wh_nominal=minimum/.80,
                           recovery_h_at_40w_before_taper=need/(40*efficiency*.95),
                           recovery_h_with_25pct_taper_and_interruption=need/(40*efficiency*.95)*1.25,
                           test_summed_instantaneous_w=idle+warm+cool+move,
                           annual_kwh_narrow_use_with_1w_standby=need/.95/efficiency*245/1000+8.76)


def commerce(offers,stock):
    variants=(("base","base",.82,1.09,False),("central","central",1,1,False),
              ("depicted_high","high",1,.99,False),("central_slow","central",.62,1.11,False),
              ("central_manual_installation","central",.83,1.03,True))
    for offer in offers:
        path=offer["offer"]
        columns={"recharge":"annual_dock_installs","secured":"annual_floor_installs"}
        region=columns.get(path.split("_")[0])
        for label,case,demand,cost,staffed in variants:
            cash=-offer["initial_capex"]
            npv=cash
            peak=-cash
            prior_wc=0
            for p in (r for r in stock if r["case"]==case):
                yr=p["year"]
                category=p[region] if region else max(p["gross_installs_and_swaps"]*.21,250000*RAMP[yr-2028])
                us=round(min(offer["us_tam"],category*offer["market_share"]*demand))
                foreign=round(us*offer["foreign_share"]) if yr>=offer["first_export"] else 0
                rev=offer["net_price"]*(us+offer["foreign_price_discount"]*foreign)
                direct=sum(offer[k] for k in ("component_cost","assembly","field_support","defect_and_return"))*cost
                if staffed and yr>=2033:
                    direct*=1+offer["cost_delay"]
                if case=="high":
                    direct*=offer["cost_scale_high"]
                variable=direct*(us+foreign)
                fixed=offer["fixed_opex"]*1.025**(yr-2028)
                facility=offer["replacement_capex"]*(us+foreign)
                wc=.085*rev
                flow=rev-variable-fixed-facility-(wc-prior_wc)
                prior_wc=wc
                cash+=flow
                peak=max(peak,-cash)
                npv+=flow/1.12**(yr-2027)
                yield dict(offer=path,case=label,year=yr,us_units=us,foreign_units=foreign,revenue=round(rev),
                           variable_cost=round(variable),fixed_opex=round(fixed),capital=round(facility),
                           cash_before_debt=round(flow),peak_funding=round(peak),npv=round(npv))


def market(offers):
    for p in offers:
        yield dict(offer=p["offer"],us_yearly_buyers=round(p["us_tam"]),global_yearly_buyers=round(p["us_tam"]+p["foreign_tam"]),
                   us_annual_tam=round(p["us_tam"]*p["net_price"]),global_annual_tam=round(
                       (p["us_tam"]+p["foreign_tam"]*p["foreign_price_discount"])*p["net_price"]))


def official():
    rows=(("low",.7193,.1199,.2074,.2721,.0255,.0717),
          ("central",.9076,.3966,.5502,.6457,.1696,.2964),
          ("high",.9873,.7877,.8752,.9206,.5375,.5487))
    for case,adaptive,floor,dock,either,reach,manual in rows:
        yield dict(case=case,adaptive=adaptive,floor=floor,dock=dock,union=either,one_percent=reach,ordered_manual=manual)


def main():
    cases,offers=load("cases.csv"),load("offers.csv")
    stock=list(adoption(cases))
    cash=list(commerce(offers,stock))
    reports=dict(qualification=list(qualification(cases)),adoption=stock,energy_and_aging=list(energy()),
                 market=list(market(offers)),approved_forecast=list(official()),annual_cash=cash,
                 commercial_2036=[r for r in cash if r["year"]==2036],commercial_year_10=[r for r in cash if r["year"]==2037])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
