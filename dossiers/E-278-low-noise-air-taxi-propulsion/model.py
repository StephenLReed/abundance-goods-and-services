"""Replay low-noise air mobility operations, energy, finance and matched acoustic gates."""

from csv import DictReader
from itertools import product
from pathlib import Path
import sys

from acceptance import Acoustic, CLASSES, Leg, PHASES, Program

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(next(HERE.parent.glob("E-113-*"))))
from operations import HOVER_KW, CRUISE_KWH_PER_MILE, trip_energy
sys.path.insert(0,str(HERE.parents[1]/"portfolio"))
from contract_model import write_rows


def load(name):
    with (HERE/name).open(newline="") as handle:
        return [{k:v if k in {"case","offer"} else float(v) for k,v in row.items()} for row in DictReader(handle)]


def program(p,crew,powertrain="battery"):
    airborne=crew=="piloted"
    offset={"battery":0,"hybrid":-.45,"fuel_cell":-.25,"conventional":-1.6}[powertrain]
    noise={v:p["noise_"+phase+"_lower"]+offset for v,phase in zip(PHASES,("approach","departure","cruise"))}
    acoustic=tuple(Acoustic(phase,location,(("site-a",15),("site-b",16)),noise[phase]+.4,
                            noise[phase],True,True) for phase,location in product(PHASES,CLASSES))
    authorized=p["case"]=="high" or (p["case"]=="central" and airborne)
    legs=tuple(Leg(str(i),f"tail-{i%2}","A","B" if i%2 else "C",25 if i%2 else 40,
                   True,not airborne,not airborne,True,authorized) for i in range(int(p["paid_probe_total"])))
    return Program(powertrain,True,True,True,4,402,True,bool(p["pack_verified"]),True,True,
                   acoustic,legs,p["fare_verified"]*3800,(p["all_in_cost_limit"]-offset*38)*3800,True)


def proof(cases):
    for p in cases:
        autonomous=program(p,"autonomous")
        staffed=program(p,"piloted")
        crewless=autonomous.routine("pilotless")
        piloted=staffed.routine("allowed")
        other={kind:program(p,"piloted",kind).routine("allowed") for kind in ("hybrid","fuel_cell","conventional")}
        yield dict(case=p["case"],technically_demonstrated=autonomous.technical(),
                   pilotless=crewless,onboard=autonomous.routine("onboard"),piloted=piloted,
                   any_regime=crewless or piloted or any(other.values()),
                   **{"piloted_"+kind:passed for kind,passed in other.items()},ordered_powertrain="battery_pilotless" if crewless else
                   "battery_piloted" if piloted else next((kind for kind,ok in other.items() if ok),"no_qualified_air_route"))


def flight_capacity(cases):
    ramp=(0,.02,.045,.08,.125,.21,.34,.60,1,1.24)
    for p in cases:
        for y,m in enumerate(ramp,2028):
            paid=p["days"]*p["slots"]*p["weather"]*p["tech"]*p["paid_departure"]
            pilotless=round(p["quiet_no_pilot_tails"]*m) if y>=2033 else 0
            piloted=round(p["piloted_tails"]*m) if y>=2030 else 0
            yield dict(case=p["case"],year=y,piloted_quiet_tails=piloted,pilotless_quiet_tails=pilotless,
                       paid_legs_pilotless=round(pilotless*paid),paid_legs_piloted=round(piloted*paid),
                       opportunities_if_90pct_serviceability=round(paid*p["target_no_pilot_tails"]/.90),
                       paid_passenger_journeys_at_four_offered_seats=round(pilotless*paid*4*p["paid_seat_load"]))


def energy(cases):
    for p in cases:
        for route in (10,25,40,60,99.42):
            for wind in (0,30):
                for reserve_time in (30,45):
                    trip=trip_energy(route,wind)
                    reserve=CRUISE_KWH_PER_MILE*(10+140*reserve_time/60)+HOVER_KW/60
                    pack=(trip+reserve)/(p["usable_pack_fraction"]*p["retained_pack_fraction"])
                    yield dict(case=p["case"],miles=route,headwind=wind,reserve_minutes=reserve_time,
                               trip_kwh=trip,required_installed_kwh=pack,
                               required_pack_wh_per_kg=1000*pack/550,
                               vertical_kw_per_installed_kg=HOVER_KW/550,
                               turn_restored_from_grid_at_30min_kw=trip/.91/.5)


def unit_economics(cases):
    for p in cases:
        starts=p["days"]*p["slots"]*p["weather"]*p["tech"]
        sales=starts*p["paid_departure"]*4*p["paid_seat_load"]
        for mode,capital,crew,per_move in (("pilot_onboard_battery",2200000,310000,190),
                    ("shared_remote_battery",2200000,115000,190),("staffed_hybrid",2950000,310000,245),
                    ("staffed_conventional",2650000,310000,350)):
            for reserve in (14,57):
                pack=reserve if "battery" in mode else 0
                energy_fuel=17 if "battery" in mode else 35 if mode=="staffed_hybrid" else 78
                fixed=capital*.08/(1-1.08**-8)+crew+280000+80000
                total=fixed+starts*(per_move+pack+energy_fuel)
                yield dict(case=p["case"],crew_and_energy=mode,paid_legs=round(starts*p["paid_departure"]),
                           all_moving_legs=round(starts),paid_riders=round(sales),battery_reserve_per_move=pack,
                           annual_all_in_plan_cost=round(total),cost_per_paid_rider=total/sales,
                           fare_required_at_cost_up_7pct_and_collections_down_5pct=total*1.07/(sales*.95))


def commercial(offers,stock):
    variants=(("base","base",.8,1.10,False),("central","central",1,1,False),("depicted_high","high",1,.93,False),
              ("slow_sales","central",.62,1.09,False),("central_staffed","central",.85,1.12,True))
    for offer in offers:
        path=offer["offer"]
        for variant,case,sales,expense,staffed in variants:
            running=npv=-offer["initial_contract_and_depot_capex"]
            peak=-running
            previous_wc=0
            for p in (x for x in stock if x["case"]==case):
                year=p["year"]
                pilot=p["piloted_quiet_tails"]
                remote=p["pilotless_quiet_tails"]
                n=(remote if path.startswith("pilotless") else pilot if path.startswith("piloted") else
                   pilot*.18+remote*.07 if path.startswith("hybrid") else (pilot+remote)*1.4)
                domestic=round(n*offer["initial_paying_share"]*sales)
                export=round(domestic*offer["export_multiplier"]) if year>=offer["first_export_year"] else 0
                revenue=offer["lease_equiv_price_per_year"]*(domestic+.8*export)
                direct=(domestic+export)*(offer["direct_support_per_tail"]+offer["reserve_for_equipment_per_tail"])*expense
                if staffed and year>=2033:
                    direct*=1.10
                fixed=offer["fixed_opex"]*1.025**(year-2028)
                wc=.08*revenue
                flow=revenue-direct-fixed-(wc-previous_wc)
                previous_wc=wc
                running+=flow
                peak=max(peak,-running)
                npv+=flow/1.12**(year-2027)
                yield dict(offer=path,case=variant,year=year,us_tail_years=domestic,non_us_tail_years=export,
                           revenue=round(revenue),direct=round(direct),fixed=round(fixed),cash=round(flow),
                           peak=round(peak),npv=round(npv))


def official():
    values=(("low",.6478,.3849,.0168,.0056,.0020,.0038,.0012,.00062,.2113,.0418,.0526,.6151),
            ("central",.8096,.5846,.0712,.0368,.0147,.0255,.0076,.0036,.4005,.0569,.0904,.4154),
            ("high",.9239,.7945,.2470,.1738,.0759,.1232,.0353,.0153,.5264,.0569,.1151,.2055))
    for c,technical,either,parent,main,onboard,battery,hybrid,conventional,staffed,sh,sc,none_range in values:
        yield dict(case=c,technical=technical,piloted_allowed=either,parent_no_pilot=parent,main=main,onboard=onboard,
                   battery=battery,hybrid=hybrid,conventional=conventional,piloted_battery=staffed,piloted_hybrid=sh,
                   piloted_conventional=sc,scenario_range_reference_no_route=none_range)


def main():
    cases,offers=load("cases.csv"),load("offers.csv")
    stock=list(flight_capacity(cases))
    cash=list(commercial(offers,stock))
    reports=dict(qualification=list(proof(cases)),adoption=stock,energy=list(energy(cases)),operator_economics=list(unit_economics(cases)),
                 market=[dict(offer=r["offer"],us_deployed_tam=r["eligible_us_tails"],global_deployed_tam=r["eligible_global_tails"],
                              us_tam=r["eligible_us_tails"]*r["lease_equiv_price_per_year"],
                              global_tam=(.8*r["eligible_global_tails"]+.2*r["eligible_us_tails"])*r["lease_equiv_price_per_year"])
                         for r in offers],
                 approved_forecast=list(official()),annual_cash=cash,commercial_2036=[r for r in cash if r["year"]==2036],
                 commercial_year_10=[r for r in cash if r["year"]==2037])
    for name,rows in reports.items():
        write_rows(HERE/"projections"/(name+".csv"),rows)


if __name__=="__main__":
    main()
